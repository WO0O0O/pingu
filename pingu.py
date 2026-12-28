#!/usr/bin/env python3
"""See where your Claude Code usage went. Read-only, no network, nothing to install.

    python3 pingu.py            # summary
    python3 pingu.py --breaks   # what you needed after each break
    python3 pingu.py --idle     # did Claude Code's own fix catch your breaks?
    python3 pingu.py --json     # every number, with any view
"""
import argparse
import json
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent / "analyzer"))
import cause_split  # noqa: E402
import idle_check  # noqa: E402
import real_breaks  # noqa: E402

BAR = 24


def shares(r):
    """[(label, share, is it context you paid to load again?)] from cause_split.split() output."""
    s, total = r["share_of_total"], r["total_logged_usd"]

    def expired(scope):
        return r["write_usd_by_scope"].get(scope, {}).get("recached_expired", 0) / total
    return [
        ("Reading cached context", s["cache_read"], False),
        ("Claude's output", s["output"], False),
        ("Caching new content", s.get("write_new_content", 0), False),
        ("Again: after a pause", expired("main"), True),
        ("Again: gaps inside subagents", expired("subagents"), True),
        ("Again: switched model", s.get("write_recached_model_switch", 0), True),
        ("Again: other", s.get("write_recached_other", 0), True),
        ("Starting up, compaction, input", s["fresh_input"] + s.get("write_start", 0)
         + s.get("write_after_compaction", 0), False),
    ]


def summary(r):
    if not r["total_logged_usd"]:
        return "No Claude Code usage with a known price was found. Try --root with your projects folder."
    rows = shares(r)
    top = max(v for _, v, _ in rows)
    out = ["", "  pingu: where your Claude Code usage went",
           "  %d session%s, weighted by list price" % (r["sessions"], "" if r["sessions"] == 1 else "s"), ""]
    for label, v, again in rows:
        out.append("  %-31s %-*s %5.1f%%" % (label, BAR, ("▓" if again else "░") * round(BAR * v / top), 100 * v))
    out += ["", "  ▓ Context loaded again after it was already cached: %.1f%%" % (100 * r["recached_share"]), ""]
    if r["unpriced_turns"]:
        out += ["  Note: %d responses used a model with no price here and are left out." % r["unpriced_turns"], ""]
    return "\n".join(out)


def breaks_summary(r):
    n = r["breaks"]
    if not n:
        return "No breaks found that were long enough to lose the cache."
    w = r["wide"]
    rows = [("None of them", w["none"]), ("A quarter or fewer", w["up_to_quarter"] - w["none"]),
            ("Some", 1 - w["up_to_quarter"] - w["three_quarters_or_more"]),
            ("Three quarters or more", w["three_quarters_or_more"])]
    out = ["", "  pingu: how many of the old files you needed after a break",
           "  %d break%s long enough to lose the cache" % (n, "" if n == 1 else "s"), ""]
    out += ["  %-24s %-*s %3.0f%%" % (label, BAR, "▓" * round(BAR * v), 100 * v) for label, v in rows]
    advice = {"the note is the right default": "Your default before a break: /compact, or a handover note and a new session.",
              "it depends": "No clear default for you. Ask what you will need next.",
              "resuming is the right default": "Your default after a break: just resume.",
              "too few breaks to say": "Too few breaks to pick a default (needs %d)." % real_breaks.MIN_BREAKS}
    return "\n".join(out + ["", "  " + advice[r["verdict"]], ""])


def idle_summary(r):
    n, k = r["pauses"], r["results"]
    if not n:
        return "\n".join(["", "  No long breaks to check. This looks at breaks of over an hour, since 14 October 2026,",
                          "  from sessions with 200,000 tokens or more on the 1-hour cache.", ""])
    rows = [("Caught in time", k["caught"]), ("You compacted by hand", k["by_hand"]),
            ("Compacted too late", k["late"]), ("Missed: no compaction", k["missed"])]
    out = ["", "  pingu: did Claude Code's idle compaction catch your breaks?",
           "  %d long break%s from big sessions" % (n, "" if n == 1 else "s"), ""]
    out += ["  %-28s %-*s %3d" % (label, BAR, ("░" if i == 0 else "▓") * round(BAR * v / n), v)
            for i, (label, v) in enumerate(rows)]
    why = r.get("sleep", {}).get("missed", {})
    if why.get("slept") or why.get("awake"):
        out += ["    %-26s %-*s %3d" % (label, BAR, "", why[k]) for label, k in
                (("Mac slept too soon", "slept"), ("Mac stayed awake", "awake"), ("Not known", "unknown")) if why[k]]
    return "\n".join(out + ["", "  It caught %d of %d. For the rest, run /compact or leave a handover note before you go." % (k["caught"], n), ""])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=os.path.expanduser("~/.claude/projects"), help="Claude Code projects folder")
    ap.add_argument("--json", action="store_true", help="print every number, including dollar amounts")
    ap.add_argument("--breaks", action="store_true", help="show how many old files you needed after each break")
    ap.add_argument("--idle", action="store_true", help="count how often idle compaction caught a long break")
    a = ap.parse_args(argv)
    if a.idle:
        r, show = idle_check.run(a.root), idle_summary
    elif a.breaks:
        r, show = real_breaks.run(a.root), breaks_summary
    else:
        r, show = cause_split.split(cause_split.ca.collect(cause_split.ca.iter_objs(a.root))), summary
    print(json.dumps(r, indent=2, sort_keys=True) if a.json else show(r))


if __name__ == "__main__":
    main()
