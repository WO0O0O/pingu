"""Tests for the pause kit. They use fake_claude.py, so they cost nothing."""
import contextlib
import hashlib
import io
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import pause_bench as pb  # noqa: E402


def row(arm, cost, fixed=True, recall=5, n=1):
    return {"task": "retry", "arm": arm, "repeat": n, "status": "ok", "break_usd": cost, "fixed": fixed,
            "recall": recall, "spent_usd": cost, "build_usd": 1.0, "transcript_usd": 1.0 + cost}


class KitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        fake = self.root / "claude"
        fake.write_text("#!/bin/sh\nexec '%s' '%s' \"$@\"\n" % (sys.executable, HERE / "fake_claude.py"))
        fake.chmod(0o755)

    def go(self, *args, mode=""):
        out = io.StringIO()
        env = {"FAKE_PROJECTS": str(self.root / "projects"), "FAKE_MODE": mode}
        with mock.patch.dict(os.environ, env), contextlib.redirect_stdout(out):
            pb.main(["--claude-bin", str(self.root / "claude"), "--projects-root", str(self.root / "projects"),
                     "--out", str(self.root / "runs"), "--pause", "0", *args])
        return out.getvalue(), pb.load(self.root / "runs" / "results.jsonl")

    def calls(self):
        p = self.root / "projects" / "calls.txt"
        return p.read_text().splitlines() if p.exists() else []

    def test_default_makes_no_calls(self):
        text, rows = self.go()
        self.assertIn("Nothing was run", text)
        self.assertEqual((rows, self.calls()), ([], []))

    def test_approved_needs_a_budget(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            self.go("--approved")
        self.assertEqual(self.calls(), [])

    def test_full_pilot_end_to_end(self):
        text, rows = self.go("--approved", "--max-total-usd", "50")
        self.assertEqual([r["status"] for r in rows], ["ok"] * 12)
        self.assertTrue(all(r["fixed"] for r in rows))
        for r in rows:
            # Every fake call costs 0.10: two after the break, plus one before it unless resuming.
            self.assertAlmostEqual(r["break_usd"], 0.2 if r["arm"] == "resume" else 0.3)
            self.assertAlmostEqual(r["build_usd"], 0.3)
            self.assertAlmostEqual(r["spent_usd"], r["build_usd"] + r["break_usd"])
            self.assertEqual(r["recall"], 4 if r["task"] == "discount" else 0)
        self.assertEqual(text.count("+50% cost, resume wins"), 2)
        self.assertTrue(all("--safe-mode" in c and "--tools" in c for c in self.calls()))

    def test_finished_runs_are_skipped(self):
        self.go("--approved", "--max-total-usd", "50", "--limit", "2")
        _, rows = self.go("--approved", "--max-total-usd", "50", "--limit", "1")
        self.assertEqual(len({(r["task"], r["arm"], r["repeat"]) for r in rows}), 3)

    def test_budget_stops_and_carries_over(self):
        text, rows = self.go("--approved", "--max-total-usd", "0.25")
        self.assertIn("budget reached", text)
        self.assertEqual(len(rows), 1)
        self.assertAlmostEqual(rows[0]["spent_usd"], 0.3)
        before = len(self.calls())
        self.go("--approved", "--max-total-usd", "0.25")
        self.assertEqual(len(self.calls()), before)

    def test_two_failures_stop_the_batch(self):
        text, rows = self.go("--approved", "--max-total-usd", "50", mode="fail")
        self.assertIn("two failures in a row", text)
        self.assertEqual([r["status"] for r in rows], ["failed", "failed"])

    def test_missing_compaction_marker_fails_the_run(self):
        _, rows = self.go("--approved", "--max-total-usd", "50", mode="nocompact")
        self.assertEqual({r["reason"] for r in rows if r["arm"] == "compact"}, {"no compaction marker"})

    def test_hidden_compaction_cost_fails_the_run(self):
        for mode in ("hiddencost", "nosize"):
            _, rows = self.go("--approved", "--max-total-usd", "50", mode=mode)
            self.assertEqual({r["reason"] for r in rows if r["arm"] == "compact"},
                             {"compaction cost looks unreported"})

    def test_unreadable_reply_is_charged_the_full_cap(self):
        _, rows = self.go("--approved", "--max-total-usd", "3", mode="garbled")
        self.assertEqual([r["spent_usd"] for r in rows], [2.0, 2.0])
        text, _ = self.go("--approved", "--max-total-usd", "3")
        self.assertIn("budget reached", text)
        self.assertEqual(len(self.calls()), 2)

    def test_interrupted_call_is_still_on_record(self):
        with mock.patch.object(pb.subprocess, "run", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.go("--approved", "--max-total-usd", "50")
        self.assertEqual(pb.load(self.root / "runs" / "spend.jsonl"), [2.0])

    def test_per_call_totals_are_rejected(self):
        _, rows = self.go("--approved", "--max-total-usd", "50", mode="percall")
        self.assertIn("not a running total", rows[0]["reason"])

    def test_nan_budget_is_rejected(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            self.go("--approved", "--max-total-usd", "nan")
        self.assertEqual(self.calls(), [])

    def test_results_from_another_model_are_not_mixed_in(self):
        self.go("--approved", "--max-total-usd", "50", "--limit", "1")
        text, _ = self.go("--report", "--model", "claude-opus-5-6")
        self.assertIn("finished and scored: 0", text)

    def test_files_suite_end_to_end(self):
        text, rows = self.go("--suite", "files", "--approved", "--max-total-usd", "50")
        self.assertEqual([(r["status"], r["fixed"], r["recall"]) for r in rows], [("ok", True, 5)] * 12)
        self.assertEqual({r["task"] for r in rows}, {"few", "all"})
        self.assertEqual({(r["task"], r["reread"], r["carried"]) for r in rows}, {("few", 3, 0), ("all", 12, 0)})
        self.assertIn("needs 3 of the 12 old files", text)
        # Fake calls all cost 0.10, so a third call makes both alternatives 50% dearer.
        self.assertEqual(text.count("+50% cost, resume wins"), 4)

    def test_note_that_holds_the_answers_is_not_a_win_or_loss(self):
        text, rows = self.go("--suite", "files", "--approved", "--max-total-usd", "50", mode="leaky")
        self.assertEqual({(r["arm"], r["carried"]) for r in rows if r["task"] == "all"},
                         {("resume", 0), ("compact", 12), ("handover", 12)})
        self.assertEqual(text.count("+50% cost, not a fair test"), 4)

    def test_missing_summary_fails_the_files_suite(self):
        _, rows = self.go("--suite", "files", "--approved", "--max-total-usd", "50", mode="nosummary")
        self.assertEqual({r.get("reason") for r in rows if r["arm"] == "compact"}, {"no compaction summary to check"})

    def test_broken_session_line_is_skipped(self):
        _, rows = self.go("--suite", "files", "--approved", "--max-total-usd", "50", mode="badline")
        self.assertEqual([r["status"] for r in rows], ["ok"] * 12)


class ExtraRunTests(unittest.TestCase):
    def test_extra_runs_come_after_the_planned_order(self):
        self.assertEqual(pb.run_list("files", 2)[:12], pb.run_list("files"))
        self.assertEqual(pb.run_list("files", 2, ("few", "handover")),
                         [r for r in pb.run_list("files") if r[:2] == ("few", "handover")]
                         + [("few", "handover", 3), ("few", "handover", 4)])

    def test_extra_runs_do_not_make_a_pilot_valid(self):
        rows = [row(arm, 1.0, n=n) for arm in pb.ARMS for n in (1, 2, 3, 4)]
        self.assertIn("6 of 12 planned, and 6 extra", pb.report(rows)[0])
        self.assertIn("NOT VALID", pb.report(rows)[-1])


class FilesTaskTests(unittest.TestCase):
    def test_no_verdicts_when_one_arm_is_missing_anywhere(self):
        rows = [dict(row(arm, 1.0), task=t, reread=0, carried=0) for t in ("few", "all") for arm in pb.ARMS for _ in (1, 2)
                if (t, arm) != ("all", "compact")]
        text = "\n".join(pb.report(rows, "files"))
        self.assertEqual(len(rows), 10)
        self.assertIn("NOT VALID", text)
        self.assertNotIn("vs resume", text)

    def test_carried_values_in_seconds_or_milliseconds(self):
        b = pb.retry_budgets()
        task = pb.TASKS["few"]
        self.assertEqual(pb.carried("a %d, b %d000, c 1%d" % (b[2], b[7], b[11]), task), 2)

    def test_constant_is_once_in_the_middle_of_each_file(self):
        with tempfile.TemporaryDirectory() as d:
            pb.build_repo(pathlib.Path(d), pb.TASKS["all"])
            for i, want in pb.retry_budgets().items():
                text = (pathlib.Path(d) / ("service_%02d.py" % i)).read_text()
                self.assertEqual(text.count("RETRY_BUDGET_SECONDS = %d\n" % want), 1)
                self.assertEqual(text.count("_SECONDS = "), 12)
                self.assertTrue(0.1 < text.index("RETRY_BUDGET") / len(text) < 0.9)

    def test_cap_matters_in_both_tasks(self):
        b = pb.retry_budgets()
        for services in ([2, 7, 11], range(1, 13)):
            self.assertTrue(any(b[i] > 750 for i in services) and any(b[i] < 750 for i in services))

    def test_light_suite_files_are_unchanged(self):
        with tempfile.TemporaryDirectory() as d:
            pb.build_repo(pathlib.Path(d), pb.TASKS["retry"])
            data = b"".join(p.read_bytes() for p in sorted(pathlib.Path(d).glob("service_*.py")))
        self.assertEqual(hashlib.sha256(data).hexdigest()[:16], "4c34723dfcaa4717")


class ScoringTests(unittest.TestCase):
    def test_shipped_code_starts_broken(self):
        for task in pb.TASKS.values():
            with tempfile.TemporaryDirectory() as d:
                pb.build_repo(pathlib.Path(d), task)
                self.assertFalse(pb.score_fix(pathlib.Path(d), task))

    def test_facts_are_not_in_the_files(self):
        for task in pb.TASKS.values():
            with tempfile.TemporaryDirectory() as d:
                pb.build_repo(pathlib.Path(d), task)
                text = "".join(p.read_text() for p in pathlib.Path(d).iterdir()).lower()
                for v in (v for v in task["ask"].values() if not v.isdigit()):
                    self.assertNotIn(v, text)

    def test_unreadable_recall_scores_zero(self):
        self.assertEqual(pb.score_recall("sorry", {"a": "1"}), 0)
        self.assertEqual(pb.score_recall("{broken}", {"a": "1"}), 0)

    def rows(self, cost, fixed=True, recall=5):
        return ([row("resume", 1.0) for _ in range(4)] + [row("compact", 1.0) for _ in range(4)]
                + [row("handover", cost, fixed, recall) for _ in range(4)])

    def test_decision_rule(self):
        self.assertIn("handover vs resume: -20% cost, beats resume", pb.report(self.rows(0.80)))
        self.assertIn("handover vs resume: -19% cost, no clear win", pb.report(self.rows(0.81)))
        self.assertIn("handover vs resume: -50% cost, no clear win", pb.report(self.rows(0.5, fixed=False)))
        self.assertIn("handover vs resume: -50% cost, no clear win", pb.report(self.rows(0.5, recall=3)))

    def test_recall_ignores_units_and_case(self):
        want = {"cap": "35", "way": "down", "code": "e-4417"}
        self.assertEqual(pb.score_recall('{"cap": "35%", "way": "Rounds down", "code": "E-4417"}', want), 3)
        self.assertEqual(pb.score_recall('{"cap": "350", "way": "up", "code": "E-441"}', want), 0)

    def test_cost_mismatch_is_flagged(self):
        rows = self.rows(0.5)
        self.assertNotIn("WARNING", "".join(pb.report(rows)))
        rows[0]["transcript_usd"] = 1.0
        self.assertIn("in 1 runs", "".join(pb.report(rows)))

    def test_too_few_runs_is_not_valid(self):
        self.assertIn("NOT VALID", pb.report(self.rows(0.5)[:9])[-1])

    def test_decision_numbers_are_pinned(self):
        self.assertEqual((pb.MIN_VALID, pb.WIN, pb.RECALL_SLACK, len(pb.run_list())), (10, 0.20, 1.0, 12))


if __name__ == "__main__":
    unittest.main()
