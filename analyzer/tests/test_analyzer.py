"""Unit tests on synthetic fixtures. No real transcripts are used or needed.

Run from the analyzer folder:  python3 -I -m unittest discover -s tests -v
"""
import json
import os
import re
import sys
import tempfile
import unittest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, ".."))
import compaction_analyzer as ca  # noqa: E402


def asst(mid, ts, model="claude-sonnet-5-5", inp=0, out=0, read=0, w5=0, w1=0, sess="S", side=False,
         agent=None, speed=None):
    usage = {"input_tokens": inp, "output_tokens": out, "cache_read_input_tokens": read,
             "cache_creation_input_tokens": w5 + w1,
             "cache_creation": {"ephemeral_5m_input_tokens": w5, "ephemeral_1h_input_tokens": w1}}
    if speed:
        usage["speed"] = speed
    o = {"type": "assistant", "sessionId": sess, "timestamp": ts, "isSidechain": side,
         "message": {"id": mid, "model": model, "usage": usage}}
    if agent:
        o["agentId"] = agent
    return o


def boundary(ts, trigger="auto", pre=100000, post=5000, sess="S", uuid=None, dur_ms=10000, side=False, agent=None):
    o = {"type": "system", "subtype": "compact_boundary", "sessionId": sess, "timestamp": ts,
         "isSidechain": side,
         "compactMetadata": {"trigger": trigger, "preTokens": pre, "postTokens": post, "durationMs": dur_ms}}
    if uuid:
        o["uuid"] = uuid
    if agent:
        o["agentId"] = agent
    return o


def summary_entry(ts, chars, sess="S"):
    return {"type": "user", "isCompactSummary": True, "sessionId": sess, "timestamp": ts,
            "isSidechain": False, "message": {"content": [{"type": "text", "text": "x" * chars}]}}


def tool_result(ts, chars, tid="t1", sess="S"):
    return {"type": "user", "sessionId": sess, "timestamp": ts, "isSidechain": False,
            "message": {"content": [{"type": "tool_result", "tool_use_id": tid, "content": "x" * chars}]}}


def run(objs):
    col = ca.collect((o, False) for o in objs)
    return col, ca.analyse(col)


def compaction_session(sess="S", comp_w=20000, base_w=1000, w1_baseline=False, summary_chars=8000, n_base=12):
    """n_base baseline turns (one per minute), a boundary at minute 20, then two turns."""
    objs = []
    for k in range(n_base):
        kw = {"w1": base_w} if w1_baseline else {"w5": base_w}
        objs.append(asst("%s-p%d" % (sess, k), "2026-01-01T00:%02d:00Z" % k, read=50000, sess=sess, **kw))
    objs.append(boundary("2026-01-01T00:20:00Z", sess=sess))
    if summary_chars:
        objs.append(summary_entry("2026-01-01T00:20:01Z", summary_chars, sess=sess))
    objs.append(asst("%s-after" % sess, "2026-01-01T00:21:00Z", w5=comp_w, sess=sess))
    objs.append(asst("%s-later" % sess, "2026-01-01T00:22:00Z", read=comp_w, w5=base_w, sess=sess))
    return objs


class PriceTests(unittest.TestCase):
    def test_sonnet_55_1m_each(self):
        t = {"model": "claude-sonnet-5-5", "in": 1000000, "out": 1000000, "read": 1000000,
             "w5": 1000000, "w1": 1000000, "speed": None, "geo": None}
        self.assertAlmostEqual(ca.price_turn(t), 18.6, places=6)   # 2 + 10 + 0.10 + 2.5 + 4

    def test_fable_52_cache_read_is_0_20_per_mtok(self):
        t = {"model": "claude-fable-5-2", "in": 0, "out": 0, "read": 1000000, "w5": 0, "w1": 0,
             "speed": None, "geo": None}
        self.assertAlmostEqual(ca.price_turn(t), 0.20, places=6)    # 0.025x of 8.00, not 0.1x

    def test_opus_55_all_parts(self):
        t = {"model": "claude-opus-5-5", "in": 1000000, "out": 1000000, "read": 1000000,
             "w5": 1000000, "w1": 1000000, "speed": None, "geo": None}
        self.assertAlmostEqual(ca.price_turn(t), 4 + 20 + 0.20 + 5 + 8, places=6)

    def test_fast_mode_doubles_opus(self):
        t = {"model": "claude-opus-5-5", "in": 1000000, "out": 0, "read": 0, "w5": 0, "w1": 0,
             "speed": "fast", "geo": None}
        self.assertAlmostEqual(ca.price_turn(t), 8.0, places=6)

    def test_haiku55_tiered_by_prompt_length(self):
        low = {"model": "claude-haiku-5-5", "in": 1000, "out": 0, "read": 0, "w5": 0, "w1": 0,
               "speed": None, "geo": None}
        high = dict(low)
        high["in"] = 200000
        self.assertAlmostEqual(ca.price_turn(low), 1000 * 0.10 / 1e6, places=9)
        self.assertAlmostEqual(ca.price_turn(high), 200000 * 0.50 / 1e6, places=9)

    def test_haiku45_dated_id_matches(self):
        self.assertEqual(ca.price_key("claude-haiku-4-5-20251001"), "claude-haiku-4-5")

    def test_unknown_model_not_guessed(self):
        t = {"model": "claude-mystery-9", "in": 5, "out": 5, "read": 0, "w5": 0, "w1": 0,
             "speed": None, "geo": None}
        self.assertIsNone(ca.price_turn(t))


class SummaryCallTests(unittest.TestCase):
    def test_exact_high_estimate_sonnet_55(self):
        ref = {"model": "claude-sonnet-5-5", "speed": None, "geo": None}
        sc = ca.summary_call_usd(ref, 100000, 2000)
        self.assertAlmostEqual(sc["cold"], 100000 * 2.5 / 1e6 + 2000 * 10 / 1e6, places=9)      # 0.27
        self.assertAlmostEqual(sc["cold_1h"], 100000 * 4.0 / 1e6 + 2000 * 10 / 1e6, places=9)   # 0.42
        self.assertAlmostEqual(sc["warm"], 100000 * 0.10 / 1e6 + 2000 * 10 / 1e6, places=9)     # 0.03
        self.assertAlmostEqual(sc["cold_plain"], 100000 * 2.0 / 1e6 + 2000 * 10 / 1e6, places=9)  # 0.22

    def test_unknown_model_returns_none(self):
        self.assertIsNone(ca.summary_call_usd({"model": "claude-x-1", "speed": None, "geo": None}, 1000, 10))


class DedupeTests(unittest.TestCase):
    def test_streamed_duplicates_counted_once_output_is_max(self):
        objs = [asst("m1", "2026-01-01T00:00:01Z", inp=10, out=5, read=100, w1=50),
                asst("m1", "2026-01-01T00:00:02Z", inp=10, out=40, read=100, w1=50),
                asst("m1", "2026-01-01T00:00:03Z", inp=10, out=40, read=100, w1=50)]
        col, ana = run(objs)
        self.assertEqual(len(col["turns"]), 1)
        self.assertEqual(col["dups"], 2)
        self.assertEqual(col["turns"]["m1"]["out"], 40)
        self.assertEqual(ana["total_tokens"]["read"], 100)
        self.assertEqual(col["conflicts"], 0)

    def test_conflicting_input_fields_are_flagged(self):
        col, _ = run([asst("m1", "2026-01-01T00:00:01Z", inp=10, read=100),
                      asst("m1", "2026-01-01T00:00:02Z", inp=11, read=100)])
        self.assertEqual(col["conflicts"], 1)

    def test_synthetic_model_skipped(self):
        col, _ = run([asst("m1", "2026-01-01T00:00:01Z", model="<synthetic>")])
        self.assertEqual(len(col["turns"]), 0)
        self.assertEqual(col["nonusage"], 1)

    def test_boundary_deduped_by_uuid(self):
        col, _ = run([boundary("2026-01-01T00:00:01Z", uuid="u1"), boundary("2026-01-01T00:00:01Z", uuid="u1"),
                      boundary("2026-01-01T00:00:09Z", uuid="u2")])
        self.assertEqual(len(col["bounds"]), 2)
        self.assertEqual(col["bound_dups"], 1)

    def test_boundary_without_uuid_is_kept(self):
        col, _ = run([boundary("2026-01-01T00:00:01Z"), boundary("2026-01-01T00:00:02Z")])
        self.assertEqual(len(col["bounds"]), 2)


class CacheSplitTests(unittest.TestCase):
    def test_5m_and_1h_priced_differently(self):
        _, ana = run([asst("a", "2026-01-01T00:00:01Z", w5=1000000), asst("b", "2026-01-01T00:00:02Z", w1=1000000)])
        self.assertAlmostEqual(ana["sessions"][0]["cost"], 2.5 + 4.0, places=6)

    def test_unsplit_remainder_goes_to_5m_and_is_reported(self):
        o = asst("a", "2026-01-01T00:00:01Z")
        o["message"]["usage"]["cache_creation_input_tokens"] = 1000
        o["message"]["usage"]["cache_creation"] = {}
        _, ana = run([o])
        self.assertEqual(ana["split_gap_tokens"], 1000)


class UnknownModelTests(unittest.TestCase):
    def test_unknown_reported_and_excluded_from_cost(self):
        _, ana = run([asst("a", "2026-01-01T00:00:01Z", model="claude-mystery-9", inp=100, out=10),
                      asst("b", "2026-01-01T00:00:02Z", inp=1000000)])
        self.assertEqual(dict(ana["unknown_models"]), {"claude-mystery-9": 1})
        self.assertAlmostEqual(ana["sessions"][0]["cost"], 2.0, places=6)


class SanitiseTests(unittest.TestCase):
    def test_model_and_trigger_allow_list(self):
        self.assertEqual(ca.safe_model("claude-sonnet-5-5"), "claude-sonnet-5-5")
        self.assertEqual(ca.safe_model("/Users/someone/project"), "other")
        self.assertEqual(ca.safe_model(None), "other")
        self.assertEqual(ca.safe_trigger("auto"), "auto")
        self.assertEqual(ca.safe_trigger("my-secret-project"), "other")

    def test_odd_model_name_never_reaches_output_keys(self):
        _, ana = run([asst("a", "2026-01-01T00:00:01Z", model="private/project-name", inp=5)])
        self.assertNotIn("private/project-name", ana["per_model"])
        self.assertNotIn("private/project-name", ana["unknown_models"])

    def test_version_allow_list(self):
        o = asst("a", "2026-01-01T00:00:01Z", inp=5)
        o["version"] = "2.1.345"
        o2 = asst("b", "2026-01-01T00:00:02Z", inp=5)
        o2["version"] = "secret-branch"
        _, ana = run([o, o2])
        self.assertEqual(ana["versions"], {"2.1.345"})

    def test_module_has_no_network_imports(self):
        with open(os.path.join(HERE, "..", "compaction_analyzer.py"), encoding="utf-8") as fh:
            src = fh.read()
        self.assertIsNone(re.search(r"^\s*(import|from)\s+(socket|urllib|http|requests|ssl|ftplib|smtplib)", src, re.M))


class SidechainTests(unittest.TestCase):
    def test_sidechain_counts_in_cost_not_in_main_turns(self):
        _, ana = run([asst("a", "2026-01-01T00:00:01Z", inp=1000000),
                      asst("s", "2026-01-01T00:00:02Z", inp=1000000, side=True, agent="ag1")])
        s = ana["sessions"][0]
        self.assertEqual((s["main_turns"], s["all_turns"]), (1, 2))
        self.assertAlmostEqual(s["cost"], 4.0, places=6)
        self.assertAlmostEqual(s["side_cost"], 2.0, places=6)


class CompactionTests(unittest.TestCase):
    def test_rewrite_and_summary_exact_values_cold(self):
        _, ana = run(compaction_session())
        c = ana["sessions"][0]["comp"]
        wp = 2.5 / 1e6
        self.assertAlmostEqual(c["rewrite_mid"], 20000 * wp, places=9)             # 0.05
        self.assertAlmostEqual(c["rewrite_low"], (20000 - 1000) * wp, places=9)
        self.assertAlmostEqual(c["cold"], 0.27, places=9)                          # 100k write + 2000 out
        self.assertAlmostEqual(c["warm"], 0.03, places=9)
        ev = ana["sessions"][0]["events"][0]
        self.assertTrue(ev["matched"] and ev["summary_from_entry"])
        self.assertEqual(ev["state"], "cold")                                     # gap 530 s, TTL 5m
        self.assertAlmostEqual(c["est"], c["cold"], places=9)

    def test_event_is_warm_when_conversation_uses_1h_ttl(self):
        _, ana = run(compaction_session(w1_baseline=True))
        ev = ana["sessions"][0]["events"][0]
        self.assertEqual(ev["state"], "warm")                                     # gap 530 s < 3600 s
        self.assertAlmostEqual(ana["sessions"][0]["comp"]["est"], ana["sessions"][0]["comp"]["warm"], places=9)

    def test_summary_falls_back_to_post_tokens_without_entry(self):
        _, ana = run(compaction_session(summary_chars=0))
        c = ana["sessions"][0]["comp"]
        self.assertAlmostEqual(c["cold"], 100000 * 2.5 / 1e6 + 5000 * 10 / 1e6, places=9)
        self.assertFalse(ana["sessions"][0]["events"][0]["summary_from_entry"])

    def test_summary_paired_in_order_when_counts_equal_even_if_far_in_time(self):
        objs = compaction_session(summary_chars=0)
        objs.append(summary_entry("2026-01-01T09:00:00Z", 8000))     # hours away, but one boundary, one summary
        _, ana = run(objs)
        self.assertTrue(ana["sessions"][0]["events"][0]["summary_from_entry"])

    def test_summary_nearest_within_5s_when_counts_differ(self):
        objs = compaction_session(summary_chars=0)
        objs.append(boundary("2026-01-01T00:25:00Z"))
        objs.append(summary_entry("2026-01-01T00:20:03Z", 8000))     # near boundary 1; boundary 2 has none
        _, ana = run(objs)
        ev = ana["sessions"][0]["events"]
        self.assertTrue(ev[0]["summary_from_entry"])
        self.assertFalse(ev[1].get("summary_from_entry", False))

    def test_boundary_with_no_following_turn_is_unmatched(self):
        _, ana = run([asst("a", "2026-01-01T00:00:00Z", inp=10), boundary("2026-01-01T00:05:00Z")])
        self.assertFalse(ana["sessions"][0]["events"][0]["matched"])

    def test_cost_split_tags_first_post_compaction_write(self):
        _, ana = run(compaction_session())
        parts = ana["sessions"][0]["parts"]
        self.assertAlmostEqual(parts["write_after_compaction"], 20000 * 2.5 / 1e6, places=9)

    def test_tool_result_chars_counted_only_after_last_boundary(self):
        _, ana = run([tool_result("2026-01-01T00:00:01Z", 4000, "t1"), boundary("2026-01-01T00:00:05Z"),
                      tool_result("2026-01-01T00:00:06Z", 800, "t2"), asst("a", "2026-01-01T00:00:07Z", read=1000)])
        self.assertEqual(ana["sessions"][0]["tr_chars"], 800)

    def test_tool_result_dedupe_by_tool_use_id(self):
        _, ana = run([tool_result("2026-01-01T00:00:01Z", 400, "t1"), tool_result("2026-01-01T00:00:02Z", 400, "t1"),
                      asst("a", "2026-01-01T00:00:07Z", read=1000)])
        self.assertEqual(ana["sessions"][0]["tr_chars"], 400)


class SummariseTests(unittest.TestCase):
    def _col(self):
        objs = compaction_session(sess="LONG", n_base=60)          # 60 + 2 main turns: long
        # short session: 3 turns and a compaction. Must not count.
        objs += [asst("sh%d" % k, "2026-02-01T00:0%d:00Z" % k, read=50000, w5=1000, sess="SHORT") for k in range(3)]
        objs += [boundary("2026-02-01T00:10:00Z", sess="SHORT"),
                 asst("sh-after", "2026-02-01T00:11:00Z", w5=90000, sess="SHORT")]
        return objs

    def test_long_session_filter(self):
        col, ana = run(self._col())
        res = ca.summarise(col, ana)
        self.assertEqual(res["sessions_total"], 2)
        self.assertEqual(res["sessions_long"], 1)
        self.assertEqual(res["n1_compaction_cost_share"]["events_matched"], 1)   # short session's event excluded
        self.assertEqual(res["compact_boundaries"], 2)                           # but still in the raw count

    def test_rule_defined_share_exact(self):
        col, ana = run(self._col())
        res = ca.summarise(col, ana)
        s = [x for x in ana["sessions"] if x["main_turns"] >= 50][0]
        num = s["comp"]["rewrite_mid"] + s["comp"]["cold"]
        self.assertAlmostEqual(res["n1_compaction_cost_share"]["cases"]["cold_all"],
                               num / (s["cost"] + s["comp"]["cold"]), places=12)
        # summary call is added to numerator and denominator, so warm < cold
        c = res["n1_compaction_cost_share"]["cases"]
        self.assertLess(c["warm_all"], c["cold_all"])

    def test_main_scope_excludes_sidechain_boundaries_and_cost(self):
        objs = compaction_session(sess="LONG", n_base=60)
        objs += [asst("sd1", "2026-01-01T00:05:00Z", inp=1000000, side=True, agent="ag", sess="LONG"),
                 asst("sd0", "2026-01-01T00:01:00Z", inp=10, side=True, agent="ag", sess="LONG"),
                 boundary("2026-01-01T00:30:00Z", sess="LONG", side=True, agent="ag"),
                 asst("sd2", "2026-01-01T00:31:00Z", w5=50000, side=True, agent="ag", sess="LONG")]
        col, ana = run(objs)
        s = ana["sessions"][0]
        self.assertEqual(len(s["events"]), 2)
        self.assertGreater(s["comp"]["rewrite_mid"], s["comp_main"]["rewrite_mid"])   # side event only in "all"
        self.assertGreater(s["side_cost"], 0)

    def test_case_shares_pinned_literals(self):
        # Sonnet 5.5, USD per MTok: 5m write 2.5, cache read 0.10, output 10.
        # Main: 60 turns (read 50k, w5 1k) = 60 * (0.005 + 0.0025)           = 0.45
        #   after (w5 20k) = 0.05; later (read 20k, w5 1k) = 0.002 + 0.0025  = 0.0045
        #   main cost                                                        = 0.5045
        # Subagent: w5 4k = 0.01, after w5 8k = 0.02 -> side cost 0.03; total = 0.5345
        # Main event: pre 100k, 8000 chars / 4 = 2000 out; gap 1131 s > 5m -> cold
        #   cold 0.25 + 0.02 = 0.27, warm 0.01 + 0.02 = 0.03; rewrite 0.05
        # Side event: pre 40k, no entry so out = post 1000; gap 50 s -> warm
        #   cold 0.10 + 0.01 = 0.11, warm 0.004 + 0.01 = 0.014; rewrite 0.02
        # share = (rewrite + summary) / (session cost + summary)
        #   all:  cold summary 0.38, warm 0.044, est 0.27 + 0.014 = 0.284; rewrite 0.07
        #   main: cold summary 0.27, warm 0.03, est = cold; rewrite 0.05
        objs = [asst("p%d" % k, "2026-01-01T00:00:%02dZ" % k, read=50000, w5=1000) for k in range(60)]
        objs += [boundary("2026-01-01T00:20:00Z"), summary_entry("2026-01-01T00:20:01Z", 8000),
                 asst("after", "2026-01-01T00:21:00Z", w5=20000),
                 asst("later", "2026-01-01T00:22:00Z", read=20000, w5=1000),
                 asst("sd0", "2026-01-01T00:30:00Z", w5=4000, side=True, agent="ag"),
                 boundary("2026-01-01T00:31:00Z", pre=40000, post=1000, side=True, agent="ag"),
                 asst("sd1", "2026-01-01T00:32:00Z", w5=8000, side=True, agent="ag")]
        col, ana = run(objs)
        c = ca.summarise(col, ana)["n1_compaction_cost_share"]["cases"]
        expected = {"cold_all": 0.45 / 0.9145, "warm_all": 0.114 / 0.5785, "est_all": 0.354 / 0.8185,
                    "cold_main": 0.32 / 0.7745, "warm_main": 0.08 / 0.5345, "est_main": 0.32 / 0.7745}
        self.assertEqual(set(c), set(expected))
        for k, v in expected.items():
            self.assertAlmostEqual(c[k], v, places=9, msg=k)

    def test_versions_reported(self):
        objs = compaction_session(sess="LONG", n_base=60)
        objs[0]["version"] = "2.1.345"
        col, ana = run(objs)
        self.assertEqual(ca.summarise(col, ana)["claude_code_versions_seen"], ["2.1.345"])


class IterObjsTests(unittest.TestCase):
    def test_subagent_files_flagged_and_bad_lines_counted(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "proj", "sess", "subagents"))
            with open(os.path.join(d, "proj", "main.jsonl"), "w") as fh:
                fh.write(json.dumps(asst("a", "2026-01-01T00:00:01Z", inp=1)) + "\nnot json\n")
            with open(os.path.join(d, "proj", "sess", "subagents", "agent-x.jsonl"), "w") as fh:
                fh.write(json.dumps(asst("b", "2026-01-01T00:00:02Z", inp=1)) + "\n")
            with open(os.path.join(d, "proj", "notes.txt"), "w") as fh:
                fh.write("ignored")
            rows = list(ca.iter_objs(d))
            self.assertEqual(ca.iter_objs.bad, 1)
            flags = {o["message"]["id"]: sub for o, sub in rows}
            self.assertEqual(flags, {"a": False, "b": True})
            col = ca.collect(iter(rows))
            self.assertFalse(col["turns"]["a"]["side"])
            self.assertTrue(col["turns"]["b"]["side"])


def _res(cases, n2=None, n3=0.05, longn=25):
    n2 = n2 or {"4_chars_per_token": {"median": 0.1, "pooled": 0.1},
                "3_chars_per_token": {"median": 0.1, "pooled": 0.1}}
    return {"sessions_long": longn, "n1_compaction_cost_share": {"cases": cases},
            "n2_tool_result_share_end_context": n2, "n3_long_with_auto_compaction": n3}


class JudgeTests(unittest.TestCase):
    def test_pass(self):
        v, _ = ca.judge(_res({"cold_all": 0.12, "warm_all": 0.11}, n3=0.5))
        self.assertEqual(v, "PASS")

    def test_stop_when_all_cases_under_5pct(self):
        self.assertEqual(ca.judge(_res({"cold_all": 0.04, "warm_all": 0.01}, n3=0.9))[0], "STOP")

    def test_unresolved_when_cold_and_warm_fall_in_different_bands(self):
        v, _ = ca.judge(_res({"cold_all": 0.06, "warm_all": 0.02}))
        self.assertEqual(v, "UNRESOLVED")

    def test_middle_band_when_cases_agree_in_middle(self):
        self.assertEqual(ca.judge(_res({"cold_all": 0.07, "warm_all": 0.06}))[0], "MIDDLE BAND")

    def test_non_rule_cases_cannot_change_band(self):
        rule = {"cold_all": 0.04, "warm_all": 0.01}
        extra = dict(rule, est_all=0.2, cold_main=0.2, warm_main=0.2, est_main=0.2)
        for longn in (14, 25):
            self.assertEqual(ca.judge(_res(extra, longn=longn))[0], ca.judge(_res(rule, longn=longn))[0])
        _, lines = ca.judge(_res(extra))
        self.assertIn("n1=stop", lines[-1])

    def test_small_sample_label_when_band_settled(self):
        v, _ = ca.judge(_res({"cold_all": 0.04, "warm_all": 0.01}, longn=14))
        self.assertTrue(v.startswith("STOP: insufficient sample"))
        self.assertIn("cost share settled under the rule: stop", v)

    def test_small_sample_label_when_band_unresolved(self):
        v, _ = ca.judge(_res({"cold_all": 0.06, "warm_all": 0.02}, longn=14))
        self.assertIn("cost share inconclusive", v)

    def test_n2_unresolved_when_variants_differ(self):
        n2 = {"4_chars_per_token": {"median": 0.10, "pooled": 0.20}, "3_chars_per_token": {"median": 0.15, "pooled": 0.22}}
        _, lines = ca.judge(_res({"cold_all": 0.12, "warm_all": 0.11}, n2=n2, n3=0.05))
        self.assertTrue(any("n2=unresolved" in l for l in lines))
        # pass on n1 with n2 unresolved and n3 not pass cannot be called PASS
        self.assertEqual(ca.judge(_res({"cold_all": 0.12, "warm_all": 0.11}, n2=n2, n3=0.05))[0], "UNRESOLVED")

    def test_thresholds_unchanged(self):
        self.assertEqual((ca.T1_PASS, ca.T1_STOP, ca.T2_PASS, ca.T2_STOP, ca.T3_PASS, ca.T3_STOP,
                          ca.LONG_TURNS, ca.MIN_SESSIONS), (0.10, 0.05, 0.30, 0.15, 0.30, 0.10, 50, 20))


if __name__ == "__main__":
    unittest.main()
