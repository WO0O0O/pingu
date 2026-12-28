"""Synthetic fixtures only. Never add real transcripts."""
import json
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import study  # noqa: E402
import track  # noqa: E402
from test_idle_check import cut, turn  # noqa: E402

REAL_LOG = mock.patch("sleep_check.events", return_value=[])      # never read this computer's power log


def setUpModule():
    REAL_LOG.start()


def tearDownModule():
    REAL_LOG.stop()


def objs(*items):
    return [(json.loads(json.dumps(o)), False) for o in items]


class RangeTests(unittest.TestCase):
    def test_range_comes_from_sessions_not_breaks(self):
        rows = [{"session": s, "x": s == "a"} for s in "ab" for _ in range(100)]
        self.assertEqual(study.session_range(rows, lambda r: r["x"], 500), [0.0, 1.0])
        self.assertEqual(study.session_range([dict(r, x=True) for r in rows], lambda r: r["x"], 100), [1.0, 1.0])
        self.assertIsNone(study.session_range([], bool))


class WarmTests(unittest.TestCase):
    def brk(self, hours):
        t = {"model": "claude-opus-5-6", "in": 0, "read": 0, "w5": 0, "w1": 100000, "speed": None, "geo": None}
        return {"turn": t, "tokens": 100000, "gap": hours * 3600, "usd": 0.8}

    def test_by_hand(self):
        # A ping: 100,000 x 0.20 + 50 x 20 + 100 x 8 = 0.0218 USD. The return reads 100,000 from cache: 0.02.
        self.assertAlmostEqual(study.warm_cost(self.brk(1.5), 24), 0.0218 + 0.02)
        self.assertAlmostEqual(study.warm_cost(self.brk(2.5), 24), 2 * 0.0218 + 0.02)

    def test_giving_up_pays_for_the_pings_and_the_reload(self):
        self.assertAlmostEqual(study.warm_cost(self.brk(10), 2), 2 * 0.0218 + 0.8)
        self.assertAlmostEqual(study.warm_cost(self.brk(10), 0), 0.8)


class CutOffTests(unittest.TestCase):
    def test_until(self):
        got = list(study.ca.before(objs(turn(0), turn(120), turn(300)), "2026-11-01T02:00:00.000Z"))
        self.assertEqual(len(got), 1)

    def test_figures_have_no_names(self):
        f = study.figures(objs(turn(0), turn(120), cut(200, precomputed=True), turn(300, w1=20000)))
        self.assertEqual((f["idle"]["count"], f["idle"]["n"]), (1, 2))
        self.assertNotIn('"s"', json.dumps(f))


class TrackTests(unittest.TestCase):
    def test_adds_each_break_once_and_keeps_deleted_ones(self):
        with tempfile.TemporaryDirectory() as d:
            log = pathlib.Path(d) / "x" / "breaks.jsonl"
            col = study.ca.collect(objs(turn(0), turn(120)))
            self.assertEqual(track.add(track.rows(col), log)[1], 1)
            self.assertEqual(track.add(track.rows(col), log)[1], 0)
            kept, n = track.add([], log)
            self.assertEqual((len(kept), n), (1, 0))
            with log.open("a") as fh:
                fh.write('{"id": "half')
            kept, n = track.add([dict(kept[0], id="new")], log)
            self.assertEqual((len(kept), n), (2, 1))
            self.assertEqual(len(log.read_text().splitlines()), 2)
            with self.assertRaises(SystemExit):
                track.main(["--root", d, "--log", str(log)])
            kept = kept[:1]
            self.assertEqual(set(kept[0]), {"id", "day", "version", "result", "context_10k", "hours", "slept"})
            self.assertIn("2026-11       1       0        0     0       1", track.table(kept))


if __name__ == "__main__":
    unittest.main()
