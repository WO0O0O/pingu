"""Synthetic fixtures only. Never add real transcripts."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import idle_check as ic  # noqa: E402

N = 0


def at(minute, day="2026-11-01"):
    return "%sT%02d:%02d:00.000Z" % (day, minute // 60, minute % 60)


def turn(minute, read=0, w1=250000, w5=0, **kw):
    global N
    N += 1
    o = {"type": "assistant", "sessionId": "s", "timestamp": at(minute, kw.pop("day", "2026-11-01")), "version": "2.1.320",
         "entrypoint": "cli", "message": {"id": "i%d" % N, "model": "claude-opus-5-6", "usage": {
             "input_tokens": 0, "output_tokens": 0, "cache_read_input_tokens": read, "cache_creation_input_tokens": w1 + w5,
             "cache_creation": {"ephemeral_5m_input_tokens": w5, "ephemeral_1h_input_tokens": w1}}}}
    o.update(kw)
    return o


def cut(minute, trigger="auto", **meta):
    global N
    N += 1
    return {"type": "system", "subtype": "compact_boundary", "sessionId": "s", "uuid": "u%d" % N, "timestamp": at(minute),
            "compactMetadata": dict({"trigger": trigger}, **meta)}


def results(*objs):
    return [r["result"] for r in ic.pauses(ic.ca.collect((o, False) for o in objs))]


class PauseTests(unittest.TestCase):
    def test_missed_and_its_cost(self):
        r, = ic.pauses(ic.ca.collect((o, False) for o in [turn(0), turn(120)]))
        self.assertEqual(r["result"], "missed")
        self.assertAlmostEqual(r["usd"], 2.0)      # 250,000 tokens at 8.00 USD per million

    def test_prepared_in_advance_is_caught_even_when_written_on_return(self):
        self.assertEqual(results(turn(0), cut(299, precomputed=True), turn(300, w1=20000)), ["caught"])

    def test_written_while_idle_is_caught(self):
        self.assertEqual(results(turn(0), cut(54), turn(300, w1=20000)), ["caught"])

    def test_late_and_by_hand(self):
        self.assertEqual(results(turn(0), cut(299), turn(300, w1=20000)), ["late"])
        self.assertEqual(results(turn(0), cut(299, "manual"), turn(300, w1=20000)), ["by_hand"])

    def test_compacting_before_you_leave_does_not_count(self):
        self.assertEqual(results(turn(0), cut(5, "manual"), turn(300, w1=20000)), [])

    def test_apps_count_only_once_they_had_the_feature(self):
        for app in ("claude-vscode", "claude-desktop"):
            self.assertEqual(results(turn(0, entrypoint=app, version="2.1.313"), turn(120, entrypoint=app)), [])
            self.assertEqual(results(turn(0, entrypoint=app, version="2.1.314"), turn(120, entrypoint=app)), ["missed"])
        self.assertEqual(results(turn(0, version="2.1.290"), turn(120)), ["missed"])

    def test_pauses_that_do_not_qualify(self):
        for first in (turn(0, w1=199999), turn(0, entrypoint="sdk-cli"), turn(0, version="2.1.289"),
                      turn(0, day="2026-10-13"), turn(0, w1=0, w5=250000)):
            self.assertEqual(results(first, turn(120)), [])
        self.assertEqual(results(turn(0), turn(60)), [])
        self.assertEqual(results(turn(0), turn(61)), ["missed"])

    def test_a_script_that_resumes_the_session_is_not_a_break(self):
        self.assertEqual(results(turn(0), turn(120, entrypoint="sdk-cli")), [])

    def test_time_when_claude_was_still_working_is_not_a_break(self):
        def tool(minute):
            return {"type": "user", "sessionId": "s", "timestamp": at(minute), "message": {"content": [
                {"type": "tool_result", "tool_use_id": "x", "content": "ok"}]}}
        self.assertEqual(results(turn(0), tool(119), turn(120)), [])
        self.assertEqual(results(turn(0), turn(100, w1=0, w5=9000, isSidechain=True), turn(120)), [])
        self.assertEqual(results(turn(0), tool(5), turn(120)), ["missed"])
        self.assertEqual(results(turn(0), cut(54), tool(100), turn(200, w1=20000)), [])   # compacted before the last work

    def test_boundaries_of_the_rules(self):
        self.assertEqual((ic.START, ic.MIN_VERSION, ic.MIN_VERSION_APPS, ic.MIN_CONTEXT, ic.IDLE_WINDOW),
                         ("2026-10-14", (2, 1, 290), (2, 1, 314), 200000, (2700.0, 3900.0)))

    def test_summary(self):
        rows = list(ic.pauses(ic.ca.collect((o, False) for o in [turn(0), turn(120), cut(200, precomputed=True), turn(300, w1=20000)])))
        s = ic.summarise(rows, 4.0)
        self.assertEqual((s["pauses"], s["results"]["caught"], s["results"]["missed"], s["caught_share"]), (2, 1, 1, 0.5))
        self.assertAlmostEqual(s["missed_reload_share_of_total"], 0.5)
        self.assertEqual(ic.summarise([], 1.0)["pauses"], 0)


if __name__ == "__main__":
    unittest.main()
