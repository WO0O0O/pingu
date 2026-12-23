#!/usr/bin/env python3
"""See where your Claude Code usage went. Read-only, no network, nothing to install.

    python3 pingu.py            # summary
    python3 pingu.py --json     # every number
"""
import argparse
import json
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent / "analyzer"))
import cause_split  # noqa: E402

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


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=os.path.expanduser("~/.claude/projects"), help="Claude Code projects folder")
    ap.add_argument("--json", action="store_true", help="print every number, including dollar amounts")
    a = ap.parse_args(argv)
    r = cause_split.split(cause_split.ca.collect(cause_split.ca.iter_objs(a.root)))
    print(json.dumps(r, indent=2, sort_keys=True) if a.json else summary(r))


if __name__ == "__main__":
    main()
