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
import finish_block as fb  # noqa: E402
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


def verdict(got):
    """The winner on the judged facts."""
    line = next(x for x in lb.report(got) if x.startswith("verdict on judged facts: "))
    return line.split(": ", 1)[1].split(" (")[0]


class ScenarioTests(unittest.TestCase):
    def test_twenty_facts_five_of_each_and_all_are_said(self):
        for b in range(1, 6):
            s = lb.scenario(b)
            text = "\n".join(s["say"])
            self.assertEqual([sum(f[0] == k for f in s["facts"]) for k in lb.KINDS], [5, 5, 5, 5])
            planted = "\n".join(x for v in s["lines"].values() for x in v)
            for kind, key, right, old in s["facts"]:
                self.assertIn(str(right), planted if kind.startswith("file") else text, key)
                if kind.startswith("file"):
                    self.assertNotRegex(text, r"\b%s (rows|seconds|days)\b" % right)
                self.assertNotEqual(right, old)
                if old is not None:      # the change comes later than the first version
                    self.assertGreater(text.rindex(str(right)), text.index(str(old)))
            self.assertEqual(len(s["all_facts"]), 96 + 24 + 480)
            values = [str(v) for f in s["all_facts"] if "worker_count" not in f[1] for v in f[2:] if v is not None]
            self.assertEqual(len(values), len(set(values)))      # no value answers two questions
            before = "\n".join(s["say"][:3])
            self.assertNotIn("Next up", text)
            self.assertIn(s["module"], before)

    def test_files_still_run_with_the_planted_lines(self):
        with tempfile.TemporaryDirectory() as d:
            d, s = pathlib.Path(d), lb.scenario(3)
            lb.pb.build_repo(d, {"file": "x", "code": ""})
            lb.plant(d, s["lines"], 1)
            for k, extra in s["lines"].items():
                text = (d / ("service_%02d.py" % k)).read_text()
                compile(text, "x", "exec")
                self.assertTrue(all("\n" + x + "\n" in text for x in extra))

    def test_blocks_differ_and_repeat(self):
        self.assertEqual(lb.scenario(1), lb.scenario(1))
        self.assertNotEqual(lb.scenario(1)["facts"], lb.scenario(2)["facts"])

    def test_scoring(self):
        facts = lb.scenario(1)["facts"]
        right = {k: v for _, k, v, _ in facts}
        self.assertEqual(sum(lb.score_facts("x " + json.dumps(right), facts).values()), 20)
        t = ("reversed", "t", 330, 210)
        for answer, want in ((330, 1), ("330s", 1), ("1330", 0), ("330 (was 210)", 0), ("330s (was 210s)", 0), ("210", 0)):
            self.assertEqual(lb.score_facts(json.dumps({"t": answer}), [t])["reversed"], want, answer)
        self.assertEqual(sum(lb.score_facts("no json", facts).values()), 0)
        self.assertEqual(sum(lb.score_facts(json.dumps(dict.fromkeys(right, "unknown")), facts).values()), 0)


class VerdictTests(unittest.TestCase):
    def test_rules_are_pinned(self):
        self.assertEqual((lb.MIN_BLOCKS, lb.RESUME_MIN, lb.EASY, lb.FACT_SLACK, lb.TEST_SLACK, lb.TIE), (4, .8, .95, .1, 1, .1))

    def test_cheapest_that_keeps_the_work_wins(self):
        cost = {"note-short": 0.05, "note-full": 0.08, "warm": 0.10, "resume": 0.35}
        self.assertEqual(verdict(rows({"note-short": 12}, cost)), "note-full")
        self.assertEqual(verdict(rows({"note-short": 16}, cost)), "note-short")      # exactly 10 points

    def test_tie_goes_to_more_facts(self):
        self.assertEqual(verdict(rows({"note-short": 17, "note-full": 18}, {"note-short": 0.050, "note-full": 0.054})), "note-full")

    def test_warm_pays_for_four_hours(self):
        self.assertAlmostEqual(lb.cost_of(rows({}, {"warm": 0.10})[-1]), 0.14)

    def test_not_valid_and_too_easy(self):
        self.assertEqual(verdict(rows({"resume": 15}, {})), "NOT VALID")
        self.assertEqual(verdict(rows({}, {}, blocks=3)), "NOT VALID")
        self.assertIn("TOO EASY", verdict(rows(dict.fromkeys(lb.OPTIONS, 19), {})))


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
        self.assertEqual(len(calls), 8 + 4 + 2 + 12)

    def test_no_block_starts_without_room_under_the_hard_stop(self):
        text, got, calls = self.go("--approved", "--max-total-usd", "50", ledger=7.7)
        self.assertIn("only $1.30 left", text)
        self.assertEqual((got, calls), ([], []))

    def test_pilot_is_kept_apart(self):
        text, got, _ = self.go("--pilot", "--approved", "--max-total-usd", "50", mode="leave")
        self.assertEqual(got, [])
        self.assertIn("block 0", text)

    def test_questions_come_before_the_task(self):
        asked, real = [], lb.pb.Claude.ask

        def ask(self, prompt, *a, **k):
            asked.append("Q" if lb.QUESTION in prompt else "T" if "Create config.py" in prompt else "")
            return real(self, prompt, *a, **k)
        with mock.patch.object(lb.pb.Claude, "ask", ask):
            self.go("--approved", "--max-total-usd", "50", "--limit", "1")
        self.assertEqual("".join(asked), "QT" * 6)

    def test_only_reading_contents_counts_as_opening_a_file(self):
        def looked(name, **given):
            with tempfile.TemporaryDirectory() as d:
                (pathlib.Path(d) / "p").mkdir()
                (pathlib.Path(d) / "p" / "s.jsonl").write_text("\n".join(map(json.dumps, (
                    {"type": "user", "message": {"content": lb.QUESTION}},
                    {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": name, "input": given}]}}))))
                return lb.opened_files(d, "s")
        self.assertFalse(looked("Glob", pattern="**/HANDOVER.md"))
        self.assertFalse(looked("Read", file_path="/x/HANDOVER.md"))
        self.assertFalse(looked("Grep", pattern="limit", path="/x/HANDOVER.md"))
        self.assertTrue(looked("Read", file_path="/x/service_01.py"))
        self.assertTrue(looked("Grep", pattern="limit"))

    def test_a_block_with_a_warm_cache_is_thrown_away(self):
        text, got, _ = self.go("--approved", "--max-total-usd", "50", "--limit", "1", mode="stillhot")
        self.assertEqual(got, [])
        self.assertIn("read from cache", text)

    def finish(self, stop_at):
        """Cut block 2 off at option number `stop_at` after `warm`, then finish it."""
        with tempfile.TemporaryDirectory() as d:
            root, real, asked = pathlib.Path(d), lb.pb.Claude.ask, []
            fake = root / "claude"
            fake.write_text("#!/bin/sh\nexec '%s' '%s' \"$@\"\n" % (sys.executable, HERE / "fake_claude.py"))
            fake.chmod(0o755)
            old = root / "pause-bench-old" / "work"
            common = ["--claude-bin", str(fake), "--projects-root", str(root / "projects"), "--out", str(root / "runs"), "--pause", "0"]
            (root / "runs").mkdir()
            saved = root / "runs" / "results.jsonl"
            saved.write_text(json.dumps({"block": 1, "model": lb.pb.MODEL, "pause_s": 0}) + "\n")

            def cut_off(self, prompt, folder, sid, new, fork=None):
                asked.append(lb.QUESTION in prompt)
                if sum(asked) == stop_at + 1 and asked[-1]:
                    self.charge(lb.pb.CALL_CAP)
                    self.charge(-lb.pb.CALL_CAP)
                    raise lb.pb.RunFailed("command failed")
                return real(self, prompt, folder, sid, new, fork=fork)
            quiet = contextlib.redirect_stdout(io.StringIO())
            with mock.patch.dict(os.environ, {"FAKE_PROJECTS": str(root / "projects"), "FAKE_MODE": "leave", "FAKE_BLOCK": "2"}), quiet, \
                    mock.patch.object(fb, "base_folder", lambda r, b: (next(pathlib.Path(r).glob("*/%s.jsonl" % b)), old)):
                with mock.patch.object(lb.pb.Claude, "ask", cut_off), mock.patch.object(lb, "report", lambda r: []):
                    lb.main([*common, "--approved", "--max-total-usd", "9", "--limit", "1"])
                self.assertEqual(fb.main([*common, "--block", "2"]), 0)
                self.assertEqual(len(lb.pb.load(saved)), 1)       # a preview saves nothing
                args = [*common, "--block", "2", "--approved"]
                self.assertEqual(fb.main(args), 0)
                self.assertEqual(fb.main(args), 1)       # a finished block is never run again
            got = lb.pb.load(saved)[1:]
            self.assertEqual(sorted(r["option"] for r in got), sorted(lb.OPTIONS))
            self.assertEqual([r["order"] for r in got], list(range(6)))
            for r in got:
                self.assertTrue(r["passed"] and sum(r["facts"].values()) == 20 and not r["looked"], r)
                self.assertAlmostEqual(r["break_usd"], 0.2 if r["option"] in ("resume", "warm") else 0.3, msg=r["option"])
            self.assertFalse(old.parent.exists())
            return [r["option"] for r in got]

    def test_a_block_can_be_finished_after_any_option(self):
        order = [lb.OPTIONS[i] for i in range(5)]
        lb.random.Random(lb.SEED + 102).shuffle(order)
        for stop_at in (1, 3, 5):
            self.assertEqual(self.finish(stop_at), ["warm"] + order)

    def test_a_ledger_that_does_not_match_stops_it(self):
        with tempfile.TemporaryDirectory() as d:
            a = mock.Mock(out=pathlib.Path(d))
            raw = [{"option": "warm", "pings": [0.1, 0.1], "after_usd": 0.2, "prep_usd": 0.0}]
            steps = [2.0, -1.9] * 16 + [2.0, -2.0]
            (a.out / "spend.jsonl").write_text("\n".join(map(str, steps)))
            self.assertAlmostEqual(fb.costs(a, raw)[0], 0.8)
            for bad in (steps + [2.0, -1.9], steps[:-1], steps[2:]):
                (a.out / "spend.jsonl").write_text("\n".join(map(str, bad)))
                self.assertRaises(lb.pb.RunFailed, fb.costs, a, raw)


if __name__ == "__main__":
    unittest.main()
