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
fork = arg[arg.index("--resume") + 1] if "--fork-session" in arg else None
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
if fork:      # a copy starts from its parent's lines and running total
    log.write_text((root / (fork + ".jsonl")).read_text())
    state.write_text((root / (fork + ".cost")).read_text())
total = (float(state.read_text()) if state.exists() else 0.0) + 0.10    # running total, like the real CLI
state.write_text(str(total))
rows, result, blocks = [], "ok", []
now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 2))
read = 950 if mode == "stillhot" or log.exists() and "kept warm" in log.read_text() else 0
if "leave" in mode or mode == "stillhot":
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
    import leave_bench as lb
    s = lb.scenario(int(os.environ.get("FAKE_BLOCK", "1")))
summary = " ".join(values()) if mode == "leaky" else ""
if mode == "message":
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
    import message_bench as mb
    s = mb.scenario(1)
    # The fake keeps everything, except that a plain /compact forgets the module the work goes on with.
    summary = " ".join(str(f[2]) for f in s["all_facts"] if prompt != "/compact" or f[4] != s["module"])
if prompt == "Reply with OK only.":
    rows.append({"type": "note", "text": "kept warm"})
if prompt.startswith("/compact"):
    if mode != "nocompact":
        rows.append({"type": "system", "subtype": "compact_boundary", "sessionId": sid, "uuid": str(uuid.uuid4()),
                     "timestamp": now, "compactMetadata": {
                         "trigger": "manual", "preTokens": {"hiddencost": 10**7, "nosize": None}.get(mode, 10**5)}})
    if mode != "nosummary":
        rows.append({"type": "user", "isCompactSummary": True, "sessionId": sid, "timestamp": now,
                     "message": {"content": "summary " + summary}})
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
elif "Create config.py" in prompt:
    names = "BATCH_ROWS RETRIES KEEP_DAYS TIMEOUT_S QUEUE WORKERS SAFE_ROWS".split()
    values_ = eval(s["check"].split(" == ", 1)[1].split("\n")[0])
    code = next(v for _, k, v, _ in s["all_facts"] if k == s["module"] + "_over_limit_error_code")
    pathlib.Path("config.py").write_text("".join("%s = %r\n" % x for x in zip(names, values_)) +
        "def check_batch(rows):\n    if len(rows) > BATCH_ROWS:\n        raise ValueError(%r)\n    return len(rows)\n" % code)
elif "Use \"unknown\" if you do not know" in prompt:
    result = json.dumps({f[1]: f[2] for f in s["facts"]})
elif "JSON object" in prompt and "duration_unit" in prompt:
    result = json.dumps({"duration_unit_full_word": "Milliseconds", "largest_stored_duration": "750,000", "reviewer": "Tanaka",
                         "staging_port": 9071, "home_region": "ap-west-2"})
elif "JSON object" in prompt:
    result = "```json\n" + json.dumps({"discount_cap_percent": 35, "error_code": "E-4417", "reviewer": "Marlow",
                                       "rounding_direction": "Down", "staging_port": "9"}) + "\n```"
if "leave" in mode:      # the finish step reads prompts and notes back from the session file
    rows.insert(0, {"type": "user", "message": {"content": prompt}})
    if "Write HANDOVER.md" in prompt:
        blocks = [{"type": "tool_use", "name": "Write", "input": {"file_path": "/x/HANDOVER.md", "content": pathlib.Path("HANDOVER.md").read_text()}}]
if "leave" in mode and not blocks:
    blocks = [{"type": "text", "text": result}]
rows.append({"type": "assistant", "sessionId": sid, "timestamp": now,
             "message": {"id": str(uuid.uuid4()), "content": blocks, "model": "claude-sonnet-5-5",
                         "usage": {"input_tokens": 0, "output_tokens": 0, "cache_read_input_tokens": read,
                                   "cache_creation_input_tokens": 1000 - read}}})
if "leave" in mode:      # the real one also keeps a request log that repeats the message
    rows.append({"type": "api-request-blob", "message": {"role": "assistant", "content": blocks}})
with log.open("a") as fh:
    fh.writelines(json.dumps(r) + "\n" for r in rows)
if mode == "badline":
    with log.open("a") as fh:
        fh.write("{half a line\n")
print(json.dumps({"result": result, "session_id": sid, "total_cost_usd": total}))
