"""Cross-check of cause_split.py. It shares no code with it, but it does make the same assumptions
about conversations and cache lifetime, so it checks the code and not the method.

Counts a turn as a pause rebuild when its gap exceeds the cache lifetime and it reads under 10% of
the previous prompt from cache (the test Requesty published on 2026-12-01). Tokens only, no prices.

Usage: python3 recount_expired.py ~/.claude/projects
"""
import json
import pathlib
import sys
from datetime import datetime

seen, chains = set(), {}
for path in pathlib.Path(sys.argv[1]).rglob("*.jsonl"):
    if "pause-bench-" in str(path):
        continue
    for line in path.open(encoding="utf-8", errors="replace"):
        if '"usage"' not in line:
            continue
        try:
            o = json.loads(line)
        except ValueError:
            continue
        m = o.get("message") if isinstance(o, dict) else None
        u = m.get("usage") if isinstance(m, dict) and o.get("type") == "assistant" else None
        if not isinstance(u, dict) or m.get("model") == "<synthetic>" or m.get("id") in seen:
            continue
        seen.add(m.get("id"))
        w = u.get("cache_creation_input_tokens") or 0
        w1 = (u.get("cache_creation") or {}).get("ephemeral_1h_input_tokens") or 0
        if not isinstance(o.get("timestamp"), str):
            continue
        when = datetime.fromisoformat(o["timestamp"].replace("Z", "+00:00"))
        chains.setdefault((o.get("sessionId"), o.get("agentId")), []).append(
            (when, u.get("cache_read_input_tokens") or 0, w, w1, m.get("model")))

turns = rebuilds = tokens = writes = 0
for rows in chains.values():
    rows.sort(key=lambda r: r[0])
    life = 300
    for i, (when, read, w, w1, model) in enumerate(rows):
        turns, writes = turns + 1, writes + w
        if i:
            p = rows[i - 1]
            size = p[1] + p[2]
            if (when - p[0]).total_seconds() > life and size and read < 0.1 * size and model == p[4]:
                rebuilds, tokens = rebuilds + 1, tokens + min(size, read + w) - read
        if w:
            life = 3600 if w1 * 2 >= w else 300
print("turns %d, cache-write tokens %d, pause rebuilds %d, tokens rebuilt %d" % (turns, writes, rebuilds, tokens))
