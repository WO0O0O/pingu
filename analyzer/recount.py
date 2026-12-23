"""Independent recount of token totals, used as the cross-check when ccusage is not installed.

Deliberately different from compaction_analyzer.py: it dedupes by requestId (falling back to
message id), reads raw usage fields only, and does no pricing. Prints aggregate token totals only.

Usage: python3 -I recount.py ~/.claude/projects
"""
import json
import os
import sys


def main(root):
    seen = {}
    lines = 0
    for d, _, fs in os.walk(root):
        for f in fs:
            if not f.endswith(".jsonl"):
                continue
            with open(os.path.join(d, f), encoding="utf-8", errors="replace") as fh:
                for ln in fh:
                    lines += 1
                    if '"usage"' not in ln:
                        continue
                    try:
                        o = json.loads(ln)
                    except ValueError:
                        continue
                    m = o.get("message") if isinstance(o, dict) else None
                    if not isinstance(m, dict) or not isinstance(m.get("usage"), dict):
                        continue
                    if m.get("model") == "<synthetic>":
                        continue
                    key = o.get("requestId") or m.get("id")
                    u = m["usage"]
                    row = [u.get("input_tokens") or 0, u.get("output_tokens") or 0,
                           u.get("cache_read_input_tokens") or 0, u.get("cache_creation_input_tokens") or 0]
                    if key is None:
                        key = "anon-%d" % len(seen)
                    prev = seen.get(key)
                    if prev is None:
                        seen[key] = row
                    else:
                        prev[1] = max(prev[1], row[1])
    tot = [0, 0, 0, 0]
    for r in seen.values():
        for i in range(4):
            tot[i] += r[i]
    print("lines", lines, "unique_requests", len(seen))
    print("input", tot[0], "output", tot[1], "cache_read", tot[2], "cache_creation", tot[3])


if __name__ == "__main__":
    main(sys.argv[1])
