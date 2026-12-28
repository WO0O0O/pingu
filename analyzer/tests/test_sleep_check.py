"""Made-up power log lines only."""
import json
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(HERE, "..", ".."))
import pingu  # noqa: E402
import sleep_check as sc  # noqa: E402
import track  # noqa: E402

LOG = """Time stamp                Domain          \tMessage
2026-11-01 10:00:00 +0000 Wake                \tWake from Deep Idle : due to lid
2026-11-01 10:00:01 +0000 Wake Requests       \t[process=dasd request=SleepService]
2026-11-01 13:10:00 +0100 Sleep               \tEntering Sleep state due to 'Idle Sleep' Using Batt (Charge:90%)
2026-11-01 12:20:00 +0000 DarkWake            \tDarkWake from Deep Idle
2026-11-01 14:00:00 +0000 Wake                \tWake from Deep Idle : due to lid
2026-11-01 14:00:05 +0000 Notification        \tDisplay is turned on
""".splitlines()
EV = sc.parse(LOG)


def at(hour, minute=0):
    return sc.datetime.fromisoformat("2026-11-01T%02d:%02d:00+00:00" % (hour, minute)).timestamp()


class SleepTests(unittest.TestCase):
    def test_only_sleep_and_wake_lines_count_and_time_zones_are_read(self):
        self.assertEqual(EV, [(at(10), True), (at(12, 10), False), (at(12, 20), False), (at(14), True)])

    def test_rule(self):
        for left, want in ((at(9), None), (at(10, 30), False), (at(11, 15), False), (at(11, 16), True), (at(12), True), (at(13), True), (at(14, 1), False)):
            self.assertEqual(sc.slept(EV, left), want, left)
        self.assertIsNone(sc.slept([], at(12)))

    def test_no_log_on_other_systems_or_on_failure(self):
        with mock.patch.object(sc.sys, "platform", "linux"), mock.patch.object(sc.subprocess, "run") as run:
            self.assertEqual(sc.events(), [])
            run.assert_not_called()
        with mock.patch.object(sc.sys, "platform", "darwin"), mock.patch.object(sc.subprocess, "run", side_effect=OSError):
            self.assertEqual(sc.events(), [])

    @unittest.skipUnless(sys.platform == "darwin", "macOS only")
    def test_the_command_is_where_we_look_for_it(self):
        self.assertTrue(os.access(sc.PMSET, os.X_OK))

    def test_tally_leaves_out_breaks_compacted_by_hand(self):
        rows = [{"result": r, "slept": s} for r, s in (("missed", True), ("missed", None), ("caught", False), ("by_hand", True), ("late", False))]
        self.assertEqual(sc.tally(rows), {"caught": {"slept": 0, "awake": 1, "unknown": 0}, "missed": {"slept": 1, "awake": 0, "unknown": 1}})


class SummaryTests(unittest.TestCase):
    def show(self, slept, awake, unknown):
        n = slept + awake + unknown
        return pingu.idle_summary({"pauses": n, "results": {"caught": 0, "by_hand": 0, "late": 0, "missed": n},
                                   "sleep": {"caught": {}, "missed": {"slept": slept, "awake": awake, "unknown": unknown}}})

    def test_reasons_are_shown_only_when_known(self):
        text = self.show(7, 5, 8)
        for part in ("Mac slept too soon", " 7", "Mac stayed awake", " 5", "Not known", " 8"):
            self.assertIn(part, text)
        self.assertNotIn("Mac", self.show(0, 0, 8))
        self.assertNotIn("Not known", self.show(1, 0, 0))


class TrackTests(unittest.TestCase):
    def test_sleep_is_added_to_an_old_line_but_never_removed(self):
        with tempfile.TemporaryDirectory() as d:
            log = pathlib.Path(d) / "b.jsonl"
            log.write_text(json.dumps({"id": "a", "day": "2026-11-01"}) + "\n" + json.dumps({"id": "b", "slept": True}) + "\n")
            rows, n = track.add([{"id": "a", "slept": False}, {"id": "b", "slept": None}, {"id": "c", "slept": None}], log)
            self.assertEqual(n, 1)
            self.assertEqual([r.get("slept") for r in rows], [False, True, None])
            self.assertEqual([json.loads(x) for x in log.read_text().splitlines()], rows)
            self.assertEqual(rows[0]["day"], "2026-11-01")


if __name__ == "__main__":
    unittest.main()
