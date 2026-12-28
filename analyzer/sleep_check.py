"""Did the Mac sleep before idle compaction could run? macOS only, read-only, no network.

Claude Code compacts an idle session after about 54 minutes, and the computer has to stay awake until then.
macOS keeps a power log for about a week. We read only when the Mac slept and woke. Rule: docs/idle-check-plan.md.
"""
import bisect
import re
import subprocess
import sys
from datetime import datetime

IDLE_S = 54 * 60.0
PMSET = "/usr/bin/pmset"
LINE = re.compile(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d [+-]\d{4})\s+(Sleep|Wake|DarkWake)\s+\t")


def parse(lines):
    """[(seconds, is the Mac fully awake from here?)] in time order. DarkWake is not fully awake."""
    out = []
    for line in lines:
        m = LINE.match(line)
        if m:
            out.append((datetime.strptime(m[1], "%Y-%m-%d %H:%M:%S %z").timestamp(), m[2] == "Wake"))
    return sorted(out)


def events():
    """The Mac's sleep history, or [] on another system or if the log cannot be read."""
    if sys.platform != "darwin":
        return []
    try:
        p = subprocess.run([PMSET, "-g", "log"], capture_output=True, text=True, errors="replace", timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return []
    return parse(p.stdout.splitlines())


def slept(ev, left):
    """True if the Mac slept in the 54 minutes after `left`, False if it stayed awake, None if the log does not say."""
    i = bisect.bisect_right(ev, (left, True))
    if not i:
        return None
    return not ev[i - 1][1] or any(not awake for t, awake in ev[i:bisect.bisect_right(ev, (left + IDLE_S, True))])


def tally(rows):
    """{result: {slept, awake, unknown}} for the breaks that idle compaction caught or missed."""
    out = {k: {"slept": 0, "awake": 0, "unknown": 0} for k in ("caught", "missed")}
    for r in rows:
        if r["result"] in out:
            out[r["result"]][{True: "slept", False: "awake", None: "unknown"}[r["slept"]]] += 1
    return out
