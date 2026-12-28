"""Tests for the Study 3 kit. They use fake_claude.py, so they cost nothing."""
import contextlib
import io
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import message_bench as mb  # noqa: E402

REAL_ASK = mb.pb.Claude.ask


class ScenarioTests(unittest.TestCase):
    def test_every_fact_is_there_once(self):
        for b in range(mb.BLOCKS + 1):
            s = mb.scenario(b)
            text = "\n".join(s["say"])
            planted = "\n".join(x for part in s["lines"] for v in part.values() for x in v)
            self.assertEqual([sum(f[0] == k for f in s["all_facts"]) for k in mb.KINDS], [192, 72, 72])
            self.assertEqual((len(s["facts"]), len(s["ours"])), (28, 14))
            values = [str(v) for f in s["all_facts"] for v in f[2:4] if v is not None]
            self.assertEqual(len(values), len(set(values)))
            for kind, key, value, old, _ in s["all_facts"]:
                warning = kind == "file_warning"
                self.assertTrue(mb.holds(planted if warning else text, value), key)
                self.assertFalse(mb.holds(text if warning else planted, value), key)      # settled in one place only
                if old is not None:
                    self.assertGreater(text.index(str(value)), text.index(str(old)))
        self.assertEqual(mb.scenario(1), mb.scenario(1))
        self.assertNotEqual(mb.scenario(1)["facts"], mb.scenario(2)["facts"])

    def test_holds_needs_the_exact_value(self):
        for text, value, want in (("limit 1,234 rows", 1234, True), ("limit 11234", 1234, False), ("E-1234.", "E-1234", True), ("E-12345", "E-1234", False),
                                  ("Brandor team", "brandor", True), ("brandors", "brandor", False)):
            self.assertEqual(mb.holds(text, value), want, text)

    def test_only_the_detailed_message_names_the_module(self):
        self.assertEqual([o for o in mb.OPTIONS if "%s" in mb.MESSAGES[o]], ["detailed"])


class ReportTests(unittest.TestCase):
    def rows(self, plain, detailed, blocks=3, control=14):
        def row(b, o, n, k):
            found = {**{x: [k, 100] for x in mb.KINDS}, "next": [k, 100], "others": [k, 100]}
            return {"block": b, "option": o, "repeat": n, "prep_usd": 0.1, "words": 900, "found": found, "right": [14, 14] if n == 1 else None, "looked": False}
        out = [{"block": b, "option": "control", "repeat": 1, "right": [control, control], "looked": False} for b in range(1, blocks + 1)]
        return out + [row(b, o, n, {"plain": plain, "detailed": detailed}.get(o, plain)) for b in range(1, blocks + 1) for o in mb.OPTIONS for n in (1, 2)]

    def test_rules_are_pinned(self):
        self.assertEqual((mb.KEPT, mb.GAP, mb.CONTROL_MIN, mb.BLOCKS, mb.REPEATS), (0.95, 0.10, 0.80, 3, 4))

    def test_verdicts(self):
        text = "\n".join(mb.report(self.rows(60, 90)))
        self.assertIn("lose things? YES", text)
        self.assertIn("detailed against plain, the next module: +30, +30, +30  DIFFERENT", text)
        self.assertIn("vague against plain, everything: +0, +0, +0  no clear difference", text)
        self.assertIn("plain     file warnings: all kept in 0 of 6 summaries, none in 0", text)
        self.assertNotIn("a hint", text)
        self.assertIn("lose things? NO", "\n".join(mb.report(self.rows(95, 95))))
        self.assertIn("a hint", "\n".join(mb.report(self.rows(95, 95, blocks=1))))
        pilot = [{**r, "block": 0} for r in self.rows(95, 40, blocks=1)]      # a poor detailed message does not keep the test going
        self.assertIn("STOP", "\n".join(mb.report(pilot)))
        self.assertNotIn("STOP", "\n".join(mb.report([{**r, "block": 0} for r in self.rows(94, 99, blocks=1)])))
        self.assertIn("NOT VALID", "\n".join(mb.report(self.rows(95, 95, control=10))))


class KitTests(unittest.TestCase):
    def go(self, *args):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(mb, "BLOCKS", 1):
            root = pathlib.Path(d)
            fake = root / "claude"
            fake.write_text("#!/bin/sh\nexec '%s' '%s' \"$@\"\n" % (sys.executable, HERE / "fake_claude.py"))
            fake.chmod(0o755)
            out = io.StringIO()
            with mock.patch.dict(os.environ, {"FAKE_PROJECTS": str(root / "projects"), "FAKE_MODE": "message"}), contextlib.redirect_stdout(out):
                mb.main(["--claude-bin", str(fake), "--projects-root", str(root / "projects"), "--out", str(root / "runs"), *args])
            calls = root / "projects" / "calls.txt"
            return out.getvalue(), mb.pb.load(root / "runs" / "results.jsonl"), calls.read_text().splitlines() if calls.exists() else []

    def test_plan_makes_no_calls(self):
        text, _, calls = self.go()
        self.assertIn("Nothing was run", text)
        self.assertEqual(calls, [])

    def test_no_start_without_room(self):
        text, _, calls = self.go("--approved", "--max-total-usd", "4.6")
        self.assertIn("Stopped before block 1", text)
        self.assertEqual(calls, [])

    def test_a_small_session_stops_the_block(self):
        text, got, calls = self.go("--approved", "--max-total-usd", "11")
        self.assertIn("the session is only 1000 tokens", text)
        self.assertEqual((got, len(calls)), ([], 15))

    def test_one_block_end_to_end(self):
        text, got, calls = self.go("--approved", "--max-total-usd", "11", "--size-min", "1")
        self.assertEqual(len(got), 1 + 4 * 4, text)
        self.assertEqual(len(calls), 15 + 1 + 16 + 4)
        self.assertEqual(got[0]["right"], [14, 14])
        for r in got[1:]:
            self.assertAlmostEqual(r["prep_usd"], 0.1)      # a copy is not charged for its parent
            self.assertEqual(r["found"]["next"][0], 0 if r["option"] == "plain" else 14, r["option"])
            self.assertEqual(r["found"]["others"][0], 322)

    def test_the_session_uses_the_one_hour_cache(self):
        seen, real = set(), mb.pb.subprocess.run

        def run(*a, **k):
            if k.get("env"):
                seen.add(k["env"].get("CLAUDE_CODE_PROMPT_CACHE_TTL"))
            return real(*a, **k)
        with mock.patch.object(mb.pb.subprocess, "run", side_effect=run):
            self.go("--approved", "--max-total-usd", "11")      # stops after the build, because the fake session is small
        self.assertEqual(seen, {"1h"})

    def test_a_cold_summary_stops_the_block(self):
        with mock.patch.object(mb.pb.Claude, "ask", autospec=True) as ask:
            ask.side_effect = lambda c, prompt, *a, **k: (lambda r: (r[0], 0.65) if prompt.startswith("/compact") else r)(REAL_ASK(c, prompt, *a, **k))
            text, got, _ = self.go("--approved", "--max-total-usd", "11", "--size-min", "1")
        self.assertIn("the cache had run out", text)
        self.assertEqual(got, [])

    def test_a_call_that_might_not_fit_is_not_made(self):
        claude, a = mock.Mock(spent=9.8), mock.Mock(model=mb.pb.MODEL, hard_stop_usd=11.0)
        with self.assertRaises(mb.pb.BudgetReached):
            mb.room(claude, a, 301000)      # a cold write is about 1.30 USD
        claude.spent = 9.6
        mb.room(claude, a, 301000)

    def test_a_block_that_starts_can_finish(self):
        spent, a = 0.0, mock.Mock(model=mb.pb.MODEL, hard_stop_usd=mb.BLOCK_USD)
        for cost in [1.65, 0.05] + [0.09] * 16 + [0.05] * 4:      # build at the 1-hour price, control, summaries, questions
            spent += cost
            mb.room(mock.Mock(spent=spent), a, 301000)
        self.assertGreaterEqual(mb.HARD_STOP, 3 * 3.20 + mb.BLOCK_USD)      # a pilot and three blocks

    def test_a_model_without_a_price_is_refused(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            self.go("--approved", "--max-total-usd", "11", "--model", "made-up")


if __name__ == "__main__":
    unittest.main()
