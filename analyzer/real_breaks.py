"""After a real break, how many of the old files does Claude need again?

Definitions and decision numbers are fixed in docs/real-breaks-plan.md. Read-only, standard library
only, no network. File names are compared in memory. Only counts, shares and dollars are printed.

Usage:
    python3 analyzer/real_breaks.py --root ~/.claude/projects
"""
import argparse
import json
import os
import re
import statistics
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cause_split as cs  # noqa: E402
import compaction_analyzer as ca  # noqa: E402

DEFAULT, DEPENDS, FEW, MIN_BREAKS, MIN_TOKENS = 0.50, 0.25, 0.25, 20, 20000   # fixed before data
NOTE_TOKENS = 1000
FILE_TOOLS = ("Read", "Edit", "Write", "MultiEdit", "NotebookEdit")


def activity(objs):
    """Main-conversation activity per session: [(seconds, opened path or None, text, tool id)] and Read sizes."""
    acts, sizes, seen = defaultdict(list), {}, set()
    for o, sub in objs:
        if sub or o.get("isSidechain") or not isinstance(o.get("message"), dict):
            continue
        content, when = o["message"].get("content"), ca._secs(o.get("timestamp"))
        if not isinstance(content, list) or when is None:
            continue
        if o.get("type") == "user":
            sizes.update((tid, n) for tid, n in ca.tool_result_chars(o) if tid)
            continue
        if o.get("type") != "assistant":
            continue
        for b in content:
            if not isinstance(b, dict):
                continue
            if b.get("type") == "text":
                key = (o["message"].get("id"), b.get("text"))
                if key not in seen:
                    seen.add(key)
                    acts[o.get("sessionId")].append((when, None, b.get("text") or "", None))
            elif b.get("type") == "tool_use" and b.get("id") not in seen:
                seen.add(b.get("id"))
                args = b.get("input") if isinstance(b.get("input"), dict) else {}
                path = args.get("file_path") or args.get("notebook_path") if b.get("name") in FILE_TOOLS else None
                acts[o.get("sessionId")].append((when, path, json.dumps(args), b.get("id")))
    return acts, sizes


def named(path, text):
    return re.search(r"(?<![\w.-])" + re.escape(os.path.basename(path)) + r"(?![\w-])", text) is not None


def find_breaks(col):
    """Yield one dict per break, with its place in the session."""
    chains, bounds = defaultdict(list), defaultdict(list)
    for t in col["turns"].values():
        if not t["side"]:
            chains[t["session"]].append(t)
    for b in col["bounds"]:
        if not b["side"]:
            bounds[b["session"]].append(b["ts"])
    for sid, turns in chains.items():
        turns.sort(key=lambda t: t["ts"])
        cuts = sorted(ca._secs(x) for x in bounds[sid] if ca._secs(x) is not None)
        found = [(t, n, usd, gap) for cause, n, usd, _, t, gap in cs.split_chain(turns, bounds[sid])
                 if cause == "recached_expired" and n >= MIN_TOKENS]
        for i, (t, n, usd, gap) in enumerate(found):
            at = ca._secs(t["ts"])
            after = [c for c in cuts if c >= at] + ([ca._secs(found[i + 1][0]["ts"])] if i + 1 < len(found) else [])
            yield {"session": sid, "at": at, "start": max([c for c in cuts if c < at], default=0.0),
                   "end": min(after, default=float("inf")), "turn": t, "tokens": n, "usd": usd, "gap": gap}


def note_estimate(b, start_tokens, file_tokens):
    """Estimated USD of leaving a note instead: warm read, note output, new session, files again."""
    t = b["turn"]
    key, r = ca.rates_for(t["model"], t["in"] + cs.cached(t))
    return (cs.cached(t) * r[3] + NOTE_TOKENS * r[4]) * ca._mult(key, t["speed"], t["geo"]) / 1e6 + (start_tokens + file_tokens) * ca.write_price(t)


def study(col, acts, sizes):
    firsts = {}
    for t in col["turns"].values():
        if not t["side"] and (t["session"] not in firsts or t["ts"] < firsts[t["session"]]["ts"]):
            firsts[t["session"]] = t
    start_tokens = statistics.median([cs.cached(t) for t in firsts.values()] or [0])
    rows = []
    for b in find_breaks(col):
        old, narrow, texts, size = set(), set(), [], {}
        for when, path, text, tid in acts.get(b["session"], []):
            if path and b["start"] <= when < b["at"]:
                old.add(path)
                size[path] = max(size.get(path, 0), sizes.get(tid, 0))
            elif b["at"] <= when < b["end"]:
                texts.append(text)
                if path:
                    narrow.add(path)
        joined = "\n".join(texts)
        wide = {p for p in old if named(p, joined)}
        rows.append({"session": b["session"], "old": len(old), "narrow": len(narrow & old), "wide": len(wide), "steps": len(texts),
                     "gap_h": b["gap"] / 3600, "tokens": b["tokens"], "usd": b["usd"],
                     "note_usd": note_estimate(b, start_tokens, sum(size.get(p, 0) for p in wide) / 4)})
    return rows


def share(r, key):
    return r[key] / r["old"] if r["old"] else 0.0


def checks(rows):
    """Added after the first look, to try to break the result. They decide nothing."""
    by = defaultdict(list)
    for r in rows:
        by[r["session"]].append(share(r, "wide") <= FEW)
    busiest = max(by, key=lambda s: len(by[s]))

    def part(keep):
        s = [share(r, "wide") <= FEW for r in rows if keep(r)]
        return {"breaks": len(s), "up_to_quarter": statistics.mean(s) if s else None}
    return {"sessions_with_breaks": len(by), "breaks_in_busiest_session": len(by[busiest]),
            "without_busiest_session": part(lambda r: r["session"] != busiest),
            "every_session_counts_once": statistics.mean(statistics.mean(v) for v in by.values()),
            "at_least_10_steps_after": part(lambda r: r["steps"] >= 10),
            "at_least_50_steps_after": part(lambda r: r["steps"] >= 50),
            "at_least_4_old_files": part(lambda r: r["old"] >= 4),
            "at_least_4_old_files_and_10_steps": part(lambda r: r["old"] >= 4 and r["steps"] >= 10)}


def summarise(rows, total_usd):
    n = len(rows)
    out = {"breaks": n}
    if n:
        for key in ("narrow", "wide"):
            s = [share(r, key) for r in rows]
            out[key] = {"none": sum(x == 0 for x in s) / n, "up_to_quarter": sum(x <= FEW for x in s) / n,
                        "three_quarters_or_more": sum(x >= 0.75 for x in s) / n, "median_share": statistics.median(s)}
        out["breaks_with_no_old_files"] = sum(r["old"] == 0 for r in rows)
        out["median"] = {k: statistics.median(r[k] for r in rows) for k in ("old", "wide", "steps", "gap_h", "tokens", "usd")}
        few = [r for r in rows if share(r, "wide") <= FEW]
        out["estimate"] = {
            "reload_share_of_total": sum(r["usd"] for r in rows) / total_usd,
            "note_when_few_saves_share_of_reload": sum(r["usd"] - r["note_usd"] for r in few) / sum(r["usd"] for r in rows),
            "note_when_few_saves_share_of_total": sum(r["usd"] - r["note_usd"] for r in few) / total_usd,
            "note_every_time_saves_share_of_reload": sum(r["usd"] - r["note_usd"] for r in rows) / sum(r["usd"] for r in rows),
            "breaks_where_note_is_cheaper": sum(r["note_usd"] < r["usd"] for r in rows) / n}
        out["checks"] = checks(rows)
    out["verdict"] = verdict(n, out["wide"]["up_to_quarter"] if n else 0)
    return out


def verdict(n, few_share):
    if n < MIN_BREAKS:
        return "too few breaks to say"
    if few_share >= DEFAULT:
        return "the note is the right default"
    return "it depends" if few_share >= DEPENDS else "resuming is the right default"


def run(root):
    col = ca.collect(ca.iter_objs(root))
    acts, sizes = activity(ca.iter_objs(root))
    return summarise(study(col, acts, sizes), sum(ca.price_turn(t) or 0 for t in col["turns"].values()))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=os.path.expanduser("~/.claude/projects"))
    print(json.dumps(run(ap.parse_args(argv).root), indent=2))


if __name__ == "__main__":
    main()
