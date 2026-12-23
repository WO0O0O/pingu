#!/usr/bin/env python3
"""Stand-in for the Claude CLI. No network. Behaviour is set by FAKE_* environment variables."""
import json
import os
import pathlib
import re
import sys
import time
import uuid

arg = sys.argv
prompt = arg[arg.index("-p") + 1]
new = "--session-id" in arg
sid = arg[arg.index("--session-id" if new else "--resume") + 1]
root = pathlib.Path(os.environ["FAKE_PROJECTS"]) / "p"
root.mkdir(parents=True, exist_ok=True)
log = root / (sid + ".jsonl")
if new == log.exists():
    sys.exit("session mismatch")
with (root.parent / "calls.txt").open("a") as fh:
    fh.write(" ".join(a for a in arg[3:] if a.startswith("--")) + "\n")
mode = os.environ.get("FAKE_MODE", "")
if mode == "fail":
    print(json.dumps({"is_error": True, "total_cost_usd": 0.01, "session_id": sid}))
    sys.exit(1)

if mode == "garbled":
    sys.exit("not json")
if mode == "percall" and not new:
    print(json.dumps({"result": "", "session_id": sid, "total_cost_usd": 0.05}))
    sys.exit(0)


def values():
    text = "".join(p.read_text() for p in pathlib.Path().glob("service_*.py"))
    return re.findall(r"RETRY_BUDGET_SECONDS = (\d+)", text)


state = root / (sid + ".cost")
total = (float(state.read_text()) if state.exists() else 0.0) + 0.10    # running total, like the real CLI
state.write_text(str(total))
rows, result, blocks = [], "ok", []
now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 2))
if prompt.startswith("/compact"):
    if mode != "nocompact":
        rows.append({"type": "system", "subtype": "compact_boundary", "sessionId": sid, "uuid": str(uuid.uuid4()),
                     "timestamp": now, "compactMetadata": {
                         "trigger": "manual", "preTokens": {"hiddencost": 10**7, "nosize": None}.get(mode, 10**5)}})
    if mode != "nosummary":
        rows.append({"type": "user", "isCompactSummary": True, "sessionId": sid, "timestamp": now,
                     "message": {"content": "summary " + (" ".join(values()) if mode == "leaky" else "")}})
elif "Write HANDOVER.md" in prompt:
    pathlib.Path("HANDOVER.md").write_text("rules " + (" ".join(values()) if mode == "leaky" else ""))
elif "Fix apply_discount" in prompt:
    pathlib.Path("billing.py").write_text(
        "def apply_discount(t, p):\n    if p > 35:\n        raise ValueError('E-4417')\n    return t * (100 - p) // 100\n")
elif "Fix next_delay" in prompt:
    pathlib.Path("retry.py").write_text(
        "def next_delay(n):\n    if n > 6:\n        raise RuntimeError('E-2093')\n    return min(7 * 2 ** (n - 1), 90)\n")
elif "Fill in BUDGETS" in prompt:
    found = {n: int(re.search(r"RETRY_BUDGET_SECONDS = (\d+)", pathlib.Path("service_%s.py" % n).read_text()).group(1))
             for n in re.findall(r"service_(\d\d)", prompt)}
    blocks = [{"type": "tool_use", "name": "Read", "input": {"file_path": "/x/service_%s.py" % n}} for n in found]
    pathlib.Path("budgets.py").write_text("BUDGETS = %r\n" % {"SVC-" + n: min(v * 1000, 750000) for n, v in found.items()})
elif "JSON object" in prompt and "duration_unit" in prompt:
    result = json.dumps({"duration_unit_full_word": "Milliseconds", "largest_stored_duration": "750,000", "reviewer": "Tanaka",
                         "staging_port": 9071, "home_region": "ap-west-2"})
elif "JSON object" in prompt:
    result = "```json\n" + json.dumps({"discount_cap_percent": 35, "error_code": "E-4417", "reviewer": "Marlow",
                                       "rounding_direction": "Down", "staging_port": "9"}) + "\n```"
rows.append({"type": "assistant", "sessionId": sid, "timestamp": now,
             "message": {"id": str(uuid.uuid4()), "content": blocks, "model": "claude-sonnet-5-5",
                         "usage": {"input_tokens": 0, "output_tokens": 0, "cache_read_input_tokens": 0,
                                   "cache_creation_input_tokens": 1000}}})
with log.open("a") as fh:
    fh.writelines(json.dumps(r) + "\n" for r in rows)
if mode == "badline":
    with log.open("a") as fh:
        fh.write("{half a line\n")
print(json.dumps({"result": result, "session_id": sid, "total_cost_usd": total}))
