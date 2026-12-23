"""Test 0b: split cache-write cost into new content and re-cached context, by cause.

Definitions and decision numbers are fixed in docs/test-0b-plan.md. Read-only, standard library
only, no network. Prints and stores aggregates only.

Usage:
    python3 cause_split.py --root ~/.claude/projects --out ./local-results
"""
import argparse
import json
import os
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import compaction_analyzer as ca  # noqa: E402

HEADLINE, DROP = 0.15, 0.05   # fixed before data, see docs/test-0b-plan.md
RECACHE_CAUSES = ("recached_expired", "recached_model_switch", "recached_other")


def cached(t):
    return t["read"] + t["w5"] + t["w1"]


def recached_tokens(prev, cur):
    """Tokens that were cached by the previous turn and had to be written again."""
    writes = cur["w5"] + cur["w1"]
    return min(max(min(cached(prev), cached(cur)) - cur["read"], 0), writes)


def split_chain(turns, boundary_ts):
    """Yield (cause, tokens, usd, usd_if_read, turn, gap_seconds) per cache write in one time-ordered chain."""
    bounds = sorted(boundary_ts)
    prev, ttl, k = None, ca.TTL_5M, 0
    for t in turns:
        after_compaction = False
        while k < len(bounds) and bounds[k] < t["ts"]:
            after_compaction, k = True, k + 1
        writes = t["w5"] + t["w1"]
        wp = ca.write_price(t)
        if writes and wp is not None:
            key, r = ca.rates_for(t["model"], t["in"] + cached(t))
            rp = r[3] * ca._mult(key, t["speed"], t["geo"]) / 1e6
            if after_compaction:
                yield "after_compaction", writes, writes * wp, writes * rp, t, None
            elif prev is None:
                yield "start", writes, writes * wp, writes * rp, t, None
            else:
                again = recached_tokens(prev, t)
                a, b = ca._secs(prev["ts"]), ca._secs(t["ts"])
                gap = None if a is None or b is None else b - a
                if again:
                    if t["model"] != prev["model"]:
                        cause = "recached_model_switch"
                    elif gap is not None and gap > ttl:
                        cause = "recached_expired"
                    else:
                        cause = "recached_other"
                    yield cause, again, again * wp, again * rp, t, gap
                if writes - again:
                    yield "new_content", writes - again, (writes - again) * wp, (writes - again) * rp, t, gap
        if writes:
            ttl = ca.TTL_1H if t["w1"] >= t["w5"] else ca.TTL_5M
        prev = t


def gap_bucket(gap):
    for limit, name in ((1800, "5-30 min"), (3600, "30-60 min"), (4 * 3600, "1-4 h"), (12 * 3600, "4-12 h")):
        if gap <= limit:
            return name
    return "over 12 h"


def one_hour_factor(t):
    """How much more a 1-hour cache write costs than a 5-minute one for this turn's model."""
    _, r = ca.rates_for(t["model"], t["in"] + cached(t))
    return r[2] / r[1]


def split(col):
    """Aggregate cache-write cost by cause over every session in collect() output."""
    chains, bounds = defaultdict(list), defaultdict(list)
    for t in col["turns"].values():
        chains[(t["session"], t["agent"] if t["side"] else None, t["side"])].append(t)
    for b in col["bounds"]:
        bounds[(b["session"], b["agent"] if b["side"] else None, b["side"])].append(b["ts"])

    usd, tokens, events, premium = Counter(), Counter(), Counter(), Counter()
    scope = defaultdict(Counter)
    sess_total, sess_again, parts = Counter(), Counter(), Counter()
    by_gap, sub_now, sub_1h = defaultdict(Counter), 0.0, 0.0
    unpriced = 0
    for key, turns in chains.items():
        turns.sort(key=lambda x: x["ts"])
        for t in turns:
            c = ca.price_turn(t)
            if c is None:
                unpriced += 1
            else:
                sess_total[key[0]] += c
                for part, v in ca.price_parts(t).items():
                    parts[part] += v
        for cause, n, cost, if_read, t, gap in split_chain(turns, bounds.get(key, [])):
            usd[cause] += cost
            tokens[cause] += n
            events[cause] += 1
            scope["subagents" if key[2] else "main"][cause] += cost
            if cause in RECACHE_CAUSES:
                premium[cause] += cost - if_read
                sess_again[key[0]] += cost
            if cause == "recached_expired":
                by_gap["subagents" if key[2] else "main"][gap_bucket(gap)] += cost
            if key[2] and t["w5"] and not t["w1"]:
                sub_now += cost
                saved = cause == "recached_expired" and gap <= ca.TTL_1H
                sub_1h += if_read if saved else cost * one_hour_factor(t)

    total = sum(sess_total.values())
    again = sum(usd[c] for c in RECACHE_CAUSES)
    out = {
        "sessions": len(sess_total), "unpriced_turns": unpriced, "total_logged_usd": total,
        "share_of_total": dict(
            {"cache_read": ca._ratio(parts["read"], total), "output": ca._ratio(parts["out"], total),
             "fresh_input": ca._ratio(parts["in"], total)},
            **{"write_" + c: ca._ratio(v, total) for c, v in usd.items()}),
        "write_usd_by_cause": dict(usd), "write_tokens_by_cause": dict(tokens),
        "events_by_cause": dict(events),
        "write_usd_by_scope": {k: dict(v) for k, v in scope.items()},
        "avoidable_premium_usd": dict(premium),
        "recached_share": ca._ratio(again, total),
        "avoidable_premium_share": ca._ratio(sum(premium.values()), total),
        # exploratory, added after the first run; not part of the pre-set decision
        "expired_write_usd_by_gap": {k: dict(v) for k, v in by_gap.items()},
        "subagent_5m_write_usd_now": sub_now,
        "subagent_write_usd_if_1h_cache": sub_1h,
        "expired_premium_share": ca._ratio(premium["recached_expired"], total),
    }
    if len(sess_total) > 1:
        big = max(sess_total, key=sess_total.get)
        out["recached_share_without_largest_session"] = ca._ratio(again - sess_again[big], total - sess_total[big])
    out["band"] = band(out["recached_share"])
    out["band_without_largest_session"] = band(out.get("recached_share_without_largest_session"))
    return out


def band(share):
    if share is None:
        return "no data"
    return "headline" if share >= HEADLINE else ("drop" if share < DROP else "middle")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=os.path.expanduser("~/.claude/projects"))
    ap.add_argument("--out", required=True, help="local, gitignored folder")
    a = ap.parse_args()
    res = split(ca.collect(ca.iter_objs(a.root)))
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "cause_split.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=2, sort_keys=True)
    print(json.dumps(res, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
