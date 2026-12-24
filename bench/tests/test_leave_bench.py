"""Tests for the Study 2 kit. They use fake_claude.py, so they cost nothing."""
import contextlib
import io
import json
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import leave_bench as lb  # noqa: E402


def rows(facts, cost, passed=5, blocks=5):
    """facts and cost: {option: value}. Facts are the number right out of 20."""
    out = []
    for o in lb.OPTIONS:
        for b in range(1, blocks + 1):
            f = facts.get(o, 18)
            out.append({"block": b, "option": o, "facts": {k: f / 4 for k in lb.KINDS}, "passed": b <= passed, "break_usd": cost.get(o, 0.3),
                        "after_usd": cost.get(o, 0.3), "ping_usd": 0.01 if o == "warm" else None, "first_read": 0})
    return out


class ScenarioTests(unittest.TestCase):
    def test_twenty_facts_five_of_each_and_all_are_said(self):
        for b in range(1, 6):
            s = lb.scenario(b)
            text = "\n".join(s["say"])
            self.assertEqual([sum(f[0] == k for f in s["facts"]) for k in lb.KINDS], [5, 5, 5, 5])
            for _, key, right, old in s["facts"]:
                self.assertIn(str(right), text, key)
                self.assertNotEqual(right, old)
                if old is not None:      # the change comes later than the first version
                    self.assertGreater(text.rindex(str(right)), text.index(str(old)))
            numbers = [str(f[2]) for f in s["facts"] if isinstance(f[2], int)] + [str(f[3]) for f in s["facts"] if isinstance(f[3], int)]
            self.assertEqual(len(numbers), len(set(numbers)))

    def test_blocks_differ_and_repeat(self):
        self.assertEqual(lb.scenario(1), lb.scenario(1))
        self.assertNotEqual(lb.scenario(1)["facts"], lb.scenario(2)["facts"])

    def test_scoring(self):
        facts = lb.scenario(1)["facts"]
        right = {k: v for _, k, v, _ in facts}
        self.assertEqual(sum(lb.score_facts("x " + json.dumps(right), facts).values()), 20)
        both = dict(right, current_timeout_seconds="%s (was %s)" % (facts[10][2], facts[10][3]))
        self.assertEqual(lb.score_facts(json.dumps(both), facts)["reversed"], 4)
        self.assertEqual(lb.score_facts(json.dumps(dict(right, current_timeout_seconds="%ds" % facts[10][2])), facts)["reversed"], 5)
        self.assertEqual(lb.score_facts(json.dumps(dict(right, current_timeout_seconds="%ds (was %ds)" % facts[10][2:])), facts)["reversed"], 4)
        self.assertEqual(sum(lb.score_facts("no json", facts).values()), 0)
        self.assertEqual(sum(lb.score_facts(json.dumps(dict.fromkeys(right, "unknown")), facts).values()), 0)


class VerdictTests(unittest.TestCase):
    def test_rules_are_pinned(self):
        self.assertEqual((lb.MIN_BLOCKS, lb.RESUME_MIN, lb.EASY, lb.FACT_SLACK, lb.TEST_SLACK, lb.TIE), (4, .8, .95, .1, 1, .1))

    def test_cheapest_that_keeps_the_work_wins(self):
        cost = {"note-short": 0.05, "note-full": 0.08, "warm": 0.10, "resume": 0.35}
        self.assertEqual(lb.report(rows({"note-short": 12}, cost))[-1], "verdict: note-full")
        self.assertEqual(lb.report(rows({"note-short": 16}, cost))[-1], "verdict: note-short")      # exactly 10 points

    def test_tie_goes_to_more_facts(self):
        self.assertEqual(lb.report(rows({"note-short": 17, "note-full": 18}, {"note-short": 0.050, "note-full": 0.054}))[-1], "verdict: note-full")

    def test_warm_pays_for_four_hours(self):
        self.assertAlmostEqual(lb.cost_of(rows({}, {"warm": 0.10})[-1]), 0.14)

    def test_not_valid_and_too_easy(self):
        self.assertEqual(lb.report(rows({"resume": 15}, {}))[-1], "verdict: NOT VALID")
        self.assertEqual(lb.report(rows({}, {}, blocks=3))[-1], "verdict: NOT VALID")
        self.assertIn("TOO EASY", lb.report(rows(dict.fromkeys(lb.OPTIONS, 19), {}))[-1])


class KitTests(unittest.TestCase):
    def go(self, *args, mode="leave", ledger=0.0):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            fake = root / "claude"
            fake.write_text("#!/bin/sh\nexec '%s' '%s' \"$@\"\n" % (sys.executable, HERE / "fake_claude.py"))
            fake.chmod(0o755)
            if ledger:
                (root / "runs").mkdir()
                (root / "runs" / "spend.jsonl").write_text("%s\n" % ledger)
            out = io.StringIO()
            with mock.patch.dict(os.environ, {"FAKE_PROJECTS": str(root / "projects"), "FAKE_MODE": mode}), contextlib.redirect_stdout(out):
                lb.main(["--claude-bin", str(fake), "--projects-root", str(root / "projects"), "--out", str(root / "runs"), "--pause", "0", *args])
            calls = root / "projects" / "calls.txt"
            return out.getvalue(), lb.pb.load(root / "runs" / "results.jsonl"), calls.read_text().splitlines() if calls.exists() else []

    def test_plan_makes_no_calls(self):
        text, _, calls = self.go()
        self.assertIn("Nothing was run", text)
        self.assertEqual(calls, [])

    def test_one_block_end_to_end(self):
        text, got, calls = self.go("--approved", "--max-total-usd", "50", "--limit", "1")
        self.assertEqual(sorted(r["option"] for r in got), sorted(lb.OPTIONS), text)
        self.assertEqual(got[0]["option"], "warm")
        self.assertTrue(all(r["passed"] and sum(r["facts"].values()) == 20 for r in got))
        for r in got:       # every fake call costs 0.10, and a copy must not be charged for its parent
            self.assertAlmostEqual(r["break_usd"], 0.2 if r["option"] in ("resume", "warm") else 0.3, msg=r["option"])
        self.assertAlmostEqual(got[0]["ping_usd"], 0.1)
        self.assertEqual(len(calls), 5 + 4 + 2 + 12)

    def test_no_block_starts_without_room_under_the_hard_stop(self):
        text, got, calls = self.go("--approved", "--max-total-usd", "50", ledger=7.5)
        self.assertIn("only $1.50 left", text)
        self.assertEqual((got, calls), ([], []))

    def test_pilot_is_kept_apart(self):
        text, got, _ = self.go("--pilot", "--approved", "--max-total-usd", "50", mode="leave")
        self.assertEqual(got, [])
        self.assertIn("block 0", text)

    def test_a_block_with_a_warm_cache_is_thrown_away(self):
        text, got, _ = self.go("--approved", "--max-total-usd", "50", "--limit", "1", mode="stillhot")
        self.assertEqual(got, [])
        self.assertIn("read from cache", text)


if __name__ == "__main__":
    unittest.main()
