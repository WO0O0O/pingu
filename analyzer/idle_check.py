"""Did Claude Code's idle compaction catch your long breaks?

Definitions are fixed in docs/idle-check-plan.md. Read-only, standard library only, no network.
Only counts, shares and dollars are printed.

Usage:
    python3 analyzer/idle_check.py --root ~/.claude/projects
"""
import argparse
import bisect
import json
import os
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cause_split as cs  # noqa: E402
import compaction_analyzer as ca  # noqa: E402
import sleep_check  # noqa: E402

START = "2026-10-14"
# The first version with idle compaction, from the Claude Code changelog. It reached VS Code and the desktop app later.
MIN_VERSION, MIN_VERSION_APPS = (2, 1, 290), (2, 1, 314)
MIN_CONTEXT, HOUR = 200000, 3600.0
IDLE_WINDOW = (45 * 60.0, 65 * 60.0)
RESULTS = ("caught", "by_hand", "late", "missed")


def version(text):
    return tuple(int(x) for x in text.split(".")) if text and ca._VERSION_OK.match(text) else (0, 0, 0)


def result(cuts, left):
    """cuts: compactions inside the pause. left: the last sign of work before it."""
    auto = [b for b in cuts if b["trigger"] == "auto"]
    if any(b["precomputed"] or IDLE_WINDOW[0] <= ca._secs(b["ts"]) - left <= IDLE_WINDOW[1] for b in auto):
        return "caught"
    if any(b["trigger"] == "manual" for b in cuts):
        return "by_hand"
    return "late" if auto else "missed"


def pauses(col):
    """Yield one dict per pause that counts."""
    chains, bounds = defaultdict(list), defaultdict(list)
    for t in col["turns"].values():
        if not t["side"] and ca._secs(t["ts"]) is not None:
            chains[t["session"]].append(t)
    for b in col["bounds"]:
        if not b["side"] and ca._secs(b["ts"]) is not None:
            bounds[b["session"]].append(b)
    busy = defaultdict(list)      # subagent responses and tool results: Claude was still working
    for t in col["turns"].values():
        if t["side"]:
            busy[t["session"]].append(ca._secs(t["ts"]))
    for (sid, _), (ts, _) in col["tool_results"].items():
        busy[sid].append(ca._secs(ts))
    for sid, turns in chains.items():
        done = sorted(x for x in busy[sid] if x is not None)
        turns.sort(key=lambda t: t["ts"])
        ttl = ca.TTL_5M
        for prev, cur in zip(turns, turns[1:]):
            if prev["w5"] + prev["w1"]:
                ttl = ca.TTL_1H if prev["w1"] >= prev["w5"] else ca.TTL_5M
            left, back = ca._secs(prev["ts"]), ca._secs(cur["ts"])
            k = bisect.bisect_left(done, back)
            left = max(left, done[k - 1]) if k else left
            if (back - left <= HOUR or prev["ts"] < START or version(prev["version"]) < (MIN_VERSION if prev["entry"] == "cli" else MIN_VERSION_APPS)
                    or prev["in"] + cs.cached(prev) < MIN_CONTEXT or ttl != ca.TTL_1H
                    or any((t["entry"] or "").startswith("sdk") for t in (prev, cur))):
                continue
            cuts = [b for b in bounds[sid] if ca._secs(prev["ts"]) <= ca._secs(b["ts"]) <= back]
            if any(ca._secs(b["ts"]) < left or (b["trigger"] == "manual" and ca._secs(b["ts"]) - left <= HOUR) for b in cuts):
                continue
            again = 0 if cuts else cs.recached_tokens(prev, cur)
            yield {"session": sid, "left": left, "back": back, "result": result(cuts, left),
                   "day": cur["ts"][:10], "version": prev["version"], "context": prev["in"] + cs.cached(prev),
                   "usd": again * (ca.write_price(cur) or 0), "reloaded": again / (prev["in"] + cs.cached(prev))}


def summarise(rows, total_usd):
    n, by = len(rows), Counter(r["result"] for r in rows)
    out = {"pauses": n, "sessions": len({r["session"] for r in rows}), "results": {k: by[k] for k in RESULTS}}
    if n:
        out["caught_share"] = by["caught"] / n
        out["missed_and_reloaded_most"] = sum(r["result"] == "missed" and r["reloaded"] > 0.5 for r in rows)
        out["missed_reload_usd"] = sum(r["usd"] for r in rows)
        out["missed_reload_share_of_total"] = ca._ratio(out["missed_reload_usd"], total_usd)
    return out


def with_sleep(rows):
    """Add `slept` to each break: True, False, or None when the Mac's power log does not say."""
    rows = list(rows)
    log = sleep_check.events() if rows else []
    return [dict(r, slept=sleep_check.slept(log, r["left"])) for r in rows]


def run(root):
    col = ca.collect(ca.iter_objs(root))
    rows = with_sleep(pauses(col))
    out = summarise(rows, sum(ca.price_turn(t) or 0 for t in col["turns"].values()))
    out["sleep"] = sleep_check.tally(rows)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=os.path.expanduser("~/.claude/projects"))
    print(json.dumps(run(ap.parse_args(argv).root), indent=2))


if __name__ == "__main__":
    main()
