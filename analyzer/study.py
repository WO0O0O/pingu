"""Every figure in docs/study.md that comes from real sessions, with ranges. Read-only, no network.

    python3 analyzer/study.py --until 2026-12-24T03:48:00

Breaks in one session are alike, so ranges come from resampling whole sessions, not single breaks.
"""
import argparse
import json
import math
import os
import random
import statistics
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cause_split as cs  # noqa: E402
import compaction_analyzer as ca  # noqa: E402
import idle_check as ic  # noqa: E402
import real_breaks as rb  # noqa: E402

DRAWS, SEED = 10000, 1
PING_H, PING_OUT, PING_NEW = 55 / 60, 50, 100      # a message every 55 minutes: 50 tokens out, 100 newly cached
CAPS_H = (0, 1, 2, 4, 6, 8, 12, 16, 24)


def session_range(rows, test, draws=DRAWS):
    """95% range for a share, from resampling sessions with replacement."""
    groups = defaultdict(list)
    for r in rows:
        groups[r["session"]].append(bool(test(r)))
    if not groups:
        return None
    keys, rng, got = sorted(groups), random.Random(SEED), []
    for _ in range(draws):
        picked = [x for _ in keys for x in groups[rng.choice(keys)]]
        got.append(sum(picked) / len(picked))
    got.sort()
    return [got[int(0.025 * draws)], got[int(0.975 * draws)]]


def share(rows, test):
    return {"n": len(rows), "count": sum(map(test, rows)), "share": sum(map(test, rows)) / len(rows) if rows else None,
            "range_95": session_range(rows, test)}


def warm_cost(b, cap_h):
    """USD of one break if a small message had kept the cache alive for up to cap_h hours. Simulated."""
    t = b["turn"]
    key, r = ca.rates_for(t["model"], t["in"] + cs.cached(t))
    m = ca._mult(key, t["speed"], t["geo"]) / 1e6
    size = cs.cached(t)
    ping = (size * r[3] + PING_OUT * r[4] + PING_NEW * r[2]) * m
    need = max(math.ceil((b["gap"] / 3600 - 1) / PING_H), 0)
    limit = int(cap_h / PING_H)
    return need * ping + size * r[3] * m if need <= limit else limit * ping + b["usd"]


def figures(objs):
    col = ca.collect(objs)
    acts, sizes = rb.activity(objs)
    pauses, breaks = list(ic.pauses(col)), rb.study(col, acts, sizes)
    raw = [b for b in rb.find_breaks(col) if b["turn"]["w1"] >= b["turn"]["w5"]]     # 1-hour cache only
    few = lambda r: rb.share(r, "wide") <= rb.FEW                                    # noqa: E731
    s = [rb.share(r, "wide") for r in breaks]
    reload = sum(b["usd"] for b in raw)
    split = cs.split(col)
    return {
        "idle": dict(share(pauses, lambda r: r["result"] == "caught"), results=ic.summarise(pauses, 1.0)["results"]),
        "few_files": dict(share(breaks, few), no_old_files=sum(r["old"] == 0 for r in breaks),
                          bins=[sum(x == 0 for x in s)] + [sum(lo < x <= lo + 0.25 for x in s) for lo in (0, 0.25, 0.5, 0.75)]),
        "few_files_under_50_steps": share([r for r in breaks if r["steps"] < 50], few),
        "few_files_50_steps_or_more": share([r for r in breaks if r["steps"] >= 50], few),
        "note_estimate_share_of_reload": sum(r["note_usd"] for r in breaks) / sum(r["usd"] for r in breaks) if breaks else None,
        "breaks_on_1_hour_cache": len(raw),
        "median_reload_in_messages": statistics.median(b["usd"] / (warm_cost(dict(b, gap=0), 0) or 1) for b in raw) if raw else None,
        "keep_warm_share_of_reload": {str(h): sum(warm_cost(b, h) for b in raw) / reload for h in CAPS_H} if raw else None,
        "usage": {"sessions": split["sessions"], "share_of_cost": split["share_of_total"], "loaded_again": split["recached_share"]},
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=os.path.expanduser("~/.claude/projects"))
    ap.add_argument("--until", default="9999", help="ignore anything written at or after this UTC time")
    a = ap.parse_args(argv)
    print(json.dumps(figures(list(ca.before(ca.iter_objs(a.root), a.until))), indent=2))


if __name__ == "__main__":
    main()
