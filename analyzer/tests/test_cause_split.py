"""Synthetic fixtures only. Never add real transcripts."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import cause_split as cs  # noqa: E402

OPUS, SONNET = "claude-opus-5-6", "claude-sonnet-5-6"


def turn(minute, read, w1=0, w5=0, model=OPUS, sid="s", agent=None, tid=None):
    ts = "2026-01-01T%02d:%02d:00.000Z" % (minute // 60, minute % 60)
    return {"id": tid or "%s-%s-%s" % (sid, agent, minute), "session": sid, "agent": agent, "ts": ts,
            "model": model, "side": agent is not None, "in": 0, "out": 0, "read": read, "w5": w5,
            "w1": w1, "split_gap": 0, "speed": None, "geo": None, "complete": True, "version": None}


def causes(turns, bounds=()):
    return [(c, n) for c, n, *_ in cs.split_chain(turns, list(bounds))]


class SplitChainTests(unittest.TestCase):
    def test_warm_turn_is_all_new_content(self):
        self.assertEqual(causes([turn(0, 0, w1=1000), turn(1, 1000, w1=200)]),
                         [("start", 1000), ("new_content", 200)])

    def test_expired_one_hour_cache(self):
        self.assertEqual(causes([turn(0, 0, w1=1000), turn(61, 0, w1=1200)]),
                         [("start", 1000), ("recached_expired", 1000), ("new_content", 200)])

    def test_thirty_minute_gap_depends_on_cache_lifetime(self):
        self.assertEqual(causes([turn(0, 0, w1=1000), turn(30, 0, w1=1000)])[1][0], "recached_other")
        self.assertEqual(causes([turn(0, 0, w5=1000), turn(30, 0, w5=1000)])[1][0], "recached_expired")

    def test_partial_read_counts_only_the_missing_part(self):
        self.assertEqual(causes([turn(0, 0, w1=1000), turn(1, 300, w1=900)])[1:],
                         [("recached_other", 700), ("new_content", 200)])

    def test_model_switch_wins_over_expiry(self):
        self.assertEqual(causes([turn(0, 0, w1=1000), turn(90, 0, w1=1000, model=SONNET)])[1],
                         ("recached_model_switch", 1000))

    def test_shrunk_context_is_not_overcounted(self):
        self.assertEqual(causes([turn(0, 0, w1=1000), turn(1, 100, w1=300)])[1:], [("recached_other", 300)])

    def test_turn_after_compaction_is_separate_and_only_first(self):
        got = causes([turn(0, 0, w1=1000), turn(2, 0, w1=400), turn(3, 400, w1=50)], ["2026-01-01T00:01:00.000Z"])
        self.assertEqual(got, [("start", 1000), ("after_compaction", 400), ("new_content", 50)])


class ReaderTests(unittest.TestCase):
    def test_pause_test_sessions_are_ignored(self):
        with tempfile.TemporaryDirectory() as root:
            for name in ("real-project", "-tmp-pause-bench-abc"):
                os.mkdir(os.path.join(root, name))
                with open(os.path.join(root, name, "s.jsonl"), "w") as fh:
                    fh.write('{"type": "%s"}\n' % name)
            self.assertEqual([o["type"] for o, _ in cs.ca.iter_objs(root)], ["real-project"])


class SplitTests(unittest.TestCase):
    def col(self, turns):
        return {"turns": {t["id"]: t for t in turns}, "bounds": []}

    def test_pinned_dollars(self):
        # Opus 5.6: 1h write 8.00, read 0.20 USD per million tokens.
        # start 1M x 8 = 8.00; expired 1M x 8 = 8.00. Total 16.00, re-cached share 0.5.
        # Premium: 8.00 - 0.20 = 7.80, share 7.80 / 16 = 0.4875.
        r = cs.split(self.col([turn(0, 0, w1=10**6), turn(61, 0, w1=10**6)]))
        self.assertAlmostEqual(r["total_logged_usd"], 16.0)
        self.assertAlmostEqual(r["write_usd_by_cause"]["recached_expired"], 8.0)
        self.assertAlmostEqual(r["recached_share"], 0.5)
        self.assertAlmostEqual(r["avoidable_premium_share"], 0.4875)

    def test_subagent_chain_is_not_mixed_with_main(self):
        r = cs.split(self.col([turn(0, 0, w1=1000), turn(1, 0, w5=500, agent="a"), turn(2, 1000, w1=10)]))
        self.assertEqual(r["events_by_cause"], {"start": 2, "new_content": 1})

    def test_split_adds_up_to_all_write_cost(self):
        ts = [turn(0, 0, w1=1000), turn(1, 300, w1=900), turn(90, 0, w1=1500), turn(91, 1500, w1=5)]
        r = cs.split(self.col(ts))
        want = sum(cs.ca.price_parts(t)["w1"] + cs.ca.price_parts(t)["w5"] for t in ts)
        self.assertAlmostEqual(sum(r["write_usd_by_cause"].values()), want)
        self.assertAlmostEqual(sum(r["share_of_total"].values()), 1.0)

    def test_without_largest_session(self):
        r = cs.split(self.col([turn(0, 0, w1=10**6, sid="big"), turn(61, 0, w1=10**6, sid="big"),
                               turn(0, 0, w1=1000, sid="small")]))
        self.assertEqual(r["recached_share_without_largest_session"], 0.0)
        self.assertEqual((r["band"], r["band_without_largest_session"]), ("headline", "drop"))

    def test_subagent_one_hour_what_if(self):
        # 5m write 5.00, 1h write 8.00, read 0.20. Now: 5 + 5 = 10.00.
        # With a 1h cache the 30-minute gap survives: 8.00 + 0.20 = 8.20.
        r = cs.split(self.col([turn(0, 0, w5=10**6, agent="a"), turn(30, 0, w5=10**6, agent="a")]))
        self.assertAlmostEqual(r["subagent_5m_write_usd_now"], 10.0)
        self.assertAlmostEqual(r["subagent_write_usd_if_1h_cache"], 8.2)
        self.assertEqual(list(r["expired_write_usd_by_gap"]["subagents"]), ["5-30 min"])

    def test_decision_numbers_are_pinned(self):
        self.assertEqual((cs.HEADLINE, cs.DROP), (0.15, 0.05))
        self.assertEqual([cs.band(x) for x in (0.15, 0.1499, 0.05, 0.0499)], ["headline", "middle", "middle", "drop"])


if __name__ == "__main__":
    unittest.main()
