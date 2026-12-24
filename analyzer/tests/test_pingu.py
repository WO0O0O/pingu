"""Synthetic fixtures only. Never add real transcripts."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "..")]
import pingu  # noqa: E402
from test_cause_split import cs, turn  # noqa: E402


def result(turns):
    return cs.split({"turns": {t["id"]: t for t in turns}, "bounds": []})


class PinguTests(unittest.TestCase):
    def setUp(self):
        self.r = result([turn(0, 0, w1=10**6), turn(61, 0, w1=10**6), turn(62, 10**6, w1=10**5),
                         turn(0, 0, w5=10**5, agent="a"), turn(9, 0, w5=10**5, agent="a")])

    def test_rows_cover_all_cost(self):
        self.assertAlmostEqual(sum(v for _, v, _ in pingu.shares(self.r)), 1.0)

    def test_again_rows_match_the_headline(self):
        self.assertAlmostEqual(sum(v for _, v, again in pingu.shares(self.r) if again), self.r["recached_share"])

    def test_summary_shows_shares_and_no_dollars(self):
        text = pingu.summary(self.r)
        self.assertIn("already cached: %.1f%%" % (100 * self.r["recached_share"]), text)
        self.assertNotIn("$", text)

    def test_breaks_view(self):
        wide = {"none": 0.35, "up_to_quarter": 0.6, "three_quarters_or_more": 0.1}
        text = pingu.breaks_summary({"breaks": 40, "wide": wide, "verdict": "the note is the right default"})
        self.assertEqual([x.split()[-1] for x in text.splitlines() if x.endswith("%")], ["35%", "25%", "30%", "10%"])
        self.assertIn("a handover note", text)
        self.assertIn("No breaks", pingu.breaks_summary({"breaks": 0}))
        for n, share in ((19, 1), (20, 0.5), (20, 0.3), (20, 0)):      # every verdict has advice
            pingu.breaks_summary({"breaks": n, "wide": wide, "verdict": pingu.real_breaks.verdict(n, share)})

    def test_no_data(self):
        self.assertIn("No Claude Code usage", pingu.summary(result([])))


class IdleViewTests(unittest.TestCase):
    def test_counts_and_empty(self):
        r = {"pauses": 4, "results": {"caught": 1, "by_hand": 0, "late": 0, "missed": 3}}
        text = pingu.idle_summary(r)
        self.assertIn("It caught 1 of 4.", text)
        self.assertRegex(text, r"Missed: no compaction .* 3\n")
        self.assertIn("No long breaks to check", pingu.idle_summary({"pauses": 0, "results": {}}))


if __name__ == "__main__":
    unittest.main()
