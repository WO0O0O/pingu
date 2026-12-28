"""Keep a log of long breaks, because Claude Code deletes old session files.

    python3 analyzer/track.py            # add new breaks to the log, then show the catch rate by month

Session files unused for 30 days are deleted by default, and the history goes with them. This writes one
line per break to analyzer/local-results/breaks.jsonl, which git ignores. A line holds the day, the Claude
Code version, the result, the context size rounded to 10,000 tokens, the hours away
and whether the Mac slept in the first 54 minutes, if known. No names, paths or
text, and the session is a one-way code. Needs macOS or Linux. Same rules as docs/idle-check-plan.md. No network.
"""
import argparse
import fcntl
import hashlib
import json
import os
import pathlib
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import compaction_analyzer as ca  # noqa: E402
import idle_check as ic  # noqa: E402

LOG = pathlib.Path(__file__).resolve().parent / "local-results" / "breaks.jsonl"


def rows(col):
    for p in ic.with_sleep(ic.pauses(col)):
        code = hashlib.sha256(("%s %d" % (p["session"], p["back"])).encode()).hexdigest()[:16]
        yield {"id": code, "day": p["day"], "version": p["version"], "result": p["result"],
               "context_10k": round(p["context"] / 10000), "hours": round((p["back"] - p["left"]) / 3600, 1), "slept": p["slept"]}


def add(new, log):
    new = list(new)
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(str(log) + ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        old = []
        for x in log.read_text(encoding="utf-8", errors="replace").splitlines() if log.is_file() else []:
            try:
                old.append(json.loads(x))
            except ValueError:
                pass      # half-written line
        seen = {r["id"] for r in old}
        fresh = [r for r in new if r["id"] not in seen]
        known = {r["id"]: r["slept"] for r in new if r.get("slept") is not None}      # the Mac forgets after about a week
        filled = [r for r in old if r.get("slept") is None and r["id"] in known]
        for r in filled:
            r["slept"] = known[r["id"]]
        if fresh or filled:
            tmp = log.with_suffix(".tmp")
            with tmp.open("w", encoding="utf-8") as fh:
                fh.writelines(json.dumps(r, sort_keys=True) + "\n" for r in old + fresh)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, log)
    return old + fresh, len(fresh)


def table(all_rows):
    months = defaultdict(Counter)
    for r in all_rows:
        months[r["day"][:7]][r["result"]] += 1
    out = ["month     breaks  caught  by hand  late  missed"]
    out += ["%s  %6d  %6d  %7d  %4d  %6d" % (m, sum(c.values()), c["caught"], c["by_hand"], c["late"], c["missed"])
            for m, c in sorted(months.items())]
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=os.path.expanduser("~/.claude/projects"))
    ap.add_argument("--log", type=pathlib.Path, default=LOG)
    a = ap.parse_args(argv)
    found = list(rows(ca.collect(ca.iter_objs(a.root))))
    everything, n = add(found, a.log)
    print("%d new, %d in the log\n%s" % (n, len(everything), table(everything)))
    if not found:
        sys.exit("No long breaks found. Has the session file format changed?")


if __name__ == "__main__":
    main()
