"""Synthetic fixtures only. Never add real transcripts."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import real_breaks as rb  # noqa: E402

N = 0


def at(minute):
    return "2026-01-01T%02d:%02d:00.000Z" % (minute // 60, minute % 60)


def turn(minute, read, w1, blocks=(), side=False):
    global N
    N += 1
    return {"type": "assistant", "sessionId": "s", "timestamp": at(minute), "isSidechain": side, "message": {
        "id": "m%d" % N, "model": "claude-opus-5-6", "content": list(blocks), "usage": {
            "input_tokens": 0, "output_tokens": 0, "cache_read_input_tokens": read, "cache_creation_input_tokens": w1,
            "cache_creation": {"ephemeral_5m_input_tokens": 0, "ephemeral_1h_input_tokens": w1}}}}


def use(name, **args):
    global N
    N += 1
    return {"type": "tool_use", "id": "t%d" % N, "name": name, "input": args}


def say(text):
    return {"type": "text", "text": text}


def rows(objs):
    objs = [(json.loads(json.dumps(o)), False) for o in objs]
    acts, sizes = rb.activity(objs)
    return rb.study(rb.ca.collect(objs), acts, sizes)


OLD = [use("Read", file_path="/p/%s.py" % x) for x in "abcd"]


class StudyTests(unittest.TestCase):
    def test_counts_narrow_and_wide(self):
        r, = rows([turn(0, 0, 100000, OLD), turn(120, 0, 100000, [use("Edit", file_path="/p/a.py"), say("Checking b.py now")])])
        self.assertEqual((r["old"], r["narrow"], r["wide"], round(r["gap_h"], 3)), (4, 1, 2, 2.0))
        self.assertAlmostEqual(r["usd"], 0.8)     # 100,000 tokens at 8.00 USD per million

    def test_files_named_in_a_shell_command_count_as_wide(self):
        r, = rows([turn(0, 0, 100000, OLD), turn(120, 0, 100000, [use("Bash", command="pytest /p/c.py")])])
        self.assertEqual((r["narrow"], r["wide"]), (0, 1))

    def test_name_must_match_whole(self):
        self.assertFalse(rb.named("/p/a.py", "data.py a.pyc my-a.py"))
        self.assertTrue(rb.named("/p/a.py", "see /q/a.py."))

    def test_window_stops_at_the_next_break_and_ignores_subagents(self):
        got = rows([turn(0, 0, 100000, OLD), turn(120, 0, 100000, [say("new topic")]),
                    turn(121, 100000, 0, [say("a.py")], side=True),
                    turn(300, 0, 100000, [say("a.py b.py c.py d.py")])])
        self.assertEqual([r["wide"] for r in got], [0, 4])

    def test_files_from_before_a_compaction_are_not_old_files(self):
        cut = {"type": "system", "subtype": "compact_boundary", "sessionId": "s", "uuid": "u", "timestamp": at(5)}
        r, = rows([turn(0, 0, 100000, OLD), cut, turn(6, 0, 50000, [use("Read", file_path="/p/z.py")]),
                   turn(120, 0, 50000, [say("a.py")])])
        self.assertEqual((r["old"], r["wide"]), (1, 0))

    def test_small_and_warm_turns_are_not_breaks(self):
        self.assertEqual(rows([turn(0, 0, 19000), turn(120, 0, 19000)]), [])
        self.assertEqual(rows([turn(0, 0, 100000), turn(30, 100000, 10)]), [])

    def test_note_estimate(self):
        # Warm read 100k x 0.20 = 0.02, note 1k x 20 = 0.02, start 100k and file 1k (4,000 characters) x 8 = 0.808.
        read = use("Read", file_path="/p/a.py")
        result = {"type": "user", "sessionId": "s", "timestamp": at(1), "message": {"content": [
            {"type": "tool_result", "tool_use_id": read["id"], "content": "x" * 4000}]}}
        r, = rows([turn(0, 0, 100000, [read]), result, turn(120, 0, 100000, [say("a.py")])])
        self.assertAlmostEqual(r["note_usd"], 0.848)


class CheckTests(unittest.TestCase):
    def test_checks(self):
        def r(session, old, wide, steps):
            return {"session": session, "old": old, "wide": wide, "steps": steps}
        c = rb.checks([r("a", 4, 0, 50), r("a", 4, 0, 5), r("a", 4, 4, 50), r("b", 2, 2, 50)])
        self.assertEqual((c["sessions_with_breaks"], c["breaks_in_busiest_session"]), (2, 3))
        self.assertEqual(c["without_busiest_session"], {"breaks": 1, "up_to_quarter": 0})
        self.assertAlmostEqual(c["every_session_counts_once"], 1 / 3)
        self.assertEqual(c["at_least_4_old_files_and_10_steps"], {"breaks": 2, "up_to_quarter": 0.5})


class VerdictTests(unittest.TestCase):
    def test_decision_numbers_are_pinned(self):
        self.assertEqual((rb.DEFAULT, rb.DEPENDS, rb.FEW, rb.MIN_BREAKS, rb.MIN_TOKENS), (0.5, 0.25, 0.25, 20, 20000))
        self.assertEqual([rb.verdict(20, x) for x in (0.5, 0.49, 0.25, 0.24)],
                         ["the note is the right default", "it depends", "it depends", "resuming is the right default"])
        self.assertEqual(rb.verdict(19, 1.0), "too few breaks to say")

    def test_output_has_no_names(self):
        text = json.dumps(rb.summarise(rows([turn(0, 0, 100000, OLD), turn(120, 0, 100000, [say("a.py")])]), 1.6))
        self.assertNotIn(".py", text)


if __name__ == "__main__":
    unittest.main()
