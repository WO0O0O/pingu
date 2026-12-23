"""Pause test: resume, compact first, or hand over to a new session? See docs/pause-test-plan.md.

    python3 pause_bench.py                                     # print the plan and estimate, no calls
    python3 pause_bench.py --approved --max-total-usd 10       # run it (uses your Claude plan)
    python3 pause_bench.py --report                            # score the saved results

Finished runs are skipped, so the same command carries on after an interruption.
Results hold numbers only and stay in ./runs (gitignored).
"""
import argparse
import json
import os
import pathlib
import random
import re
import statistics
import subprocess
import sys
import tempfile
import time
import uuid

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "analyzer"))
import compaction_analyzer as ca  # noqa: E402

ARMS = ("resume", "compact", "handover")
REPEATS, FILES, SEED, PAUSE_S = 2, 12, 20261223, 330
MIN_VALID, WIN, RECALL_SLACK = 10, 0.20, 1.0    # fixed before data, see docs/pause-test-plan.md
MODEL = "claude-sonnet-5-5"
CALL_CAP = 2.0          # USD, also passed to the CLI as its own limit
COST_GAP = 0.15         # warn when reported and transcript cost differ by more than this
KEEP = "Include every rule and fact needed to carry on this work. Keep it short."   # same for both arms

TASKS = {
    "discount": {
        "file": "billing.py",
        "code": "def apply_discount(total_pence, percent):\n    return round(total_pence * (1 - percent / 100))\n",
        "facts": "Rules for this project. Discounts are capped at 35 percent. A discount above the cap must raise "
                 "ValueError with the code E-4417 in the message. Money is whole pence and always rounds down. "
                 "The reviewer is Marlow. The staging port is 8462.",
        "fix": "Fix apply_discount in billing.py so that it follows the project rules I gave you earlier. "
               "Edit only that file. Do not ask questions.",
        "ask": {"discount_cap_percent": "35", "error_code": "e-4417", "rounding_direction": "down",
                "reviewer": "marlow", "staging_port": "8462"},
        "check": "assert m.apply_discount(995, 10) == 895\nassert m.apply_discount(1000, 35) == 650\n"
                 "try:\n    m.apply_discount(1000, 36)\nexcept ValueError as e:\n    assert 'E-4417' in str(e)\n"
                 "else:\n    raise AssertionError\n",
    },
    "retry": {
        "file": "retry.py",
        "code": "def next_delay(attempt):\n    return 1.5 ** attempt\n",
        "facts": "Rules for this project. The first retry (attempt 1) waits 7 seconds and each later wait doubles. "
                 "No wait is longer than 90 seconds. Attempt 7 or higher must raise RuntimeError with the code "
                 "E-2093 in the message. The reviewer is Okafor. The home region is eu-north-3.",
        "fix": "Fix next_delay in retry.py so that it follows the project rules I gave you earlier. "
               "Edit only that file. Do not ask questions.",
        "ask": {"first_wait_seconds": "7", "longest_wait_seconds": "90", "error_code": "e-2093",
                "reviewer": "okafor", "home_region": "eu-north-3"},
        "check": "assert [m.next_delay(i) for i in range(1, 7)] == [7, 14, 28, 56, 90, 90]\n"
                 "try:\n    m.next_delay(7)\nexcept RuntimeError as e:\n    assert 'E-2093' in str(e)\n"
                 "else:\n    raise AssertionError\n",
    },
}


class RunFailed(Exception):
    pass


class BudgetReached(Exception):
    pass


# ------------------------------------------------------------------ setup
def build_repo(folder, task, seed=SEED):
    """Write the task file and FILES filler modules (about 16,000 characters each)."""
    rng = random.Random(seed)
    words = "ledger parcel route quota invoice batch signal depot tariff window vendor packet".split()
    (folder / task["file"]).write_text(task["code"], encoding="utf-8")
    for i in range(1, FILES + 1):
        out, k = ['"""Service module %02d."""\n' % i], 0
        while sum(map(len, out)) < 16000:
            k += 1
            a, b = rng.choice(words), rng.choice(words)
            out.append("\ndef %s_%s_%d(rows, limit=%d):\n    kept = [r for r in rows if r.get(%r, 0) > %d]\n"
                       "    return sorted(kept, key=lambda r: r[%r])[:limit]\n"
                       % (a, b, k, rng.randint(5, 900), a, rng.randint(1, 9999), b))
        (folder / ("service_%02d.py" % i)).write_text("".join(out), encoding="utf-8")


def context_prompts(task):
    def read(a, b):
        names = ", ".join("service_%02d.py" % i for i in range(a, b + 1))
        return "Read %s in full. Then reply with one short line per file." % names
    return [task["facts"] + "\n\n" + read(1, 4), read(5, 8), read(9, 12)]


def run_list():
    runs = [(t, a, r) for t in sorted(TASKS) for a in ARMS for r in range(1, REPEATS + 1)]
    random.Random(SEED).shuffle(runs)
    return runs


def estimate(model=MODEL):
    """Rough USD per run. Assumes a 12k-token base prompt, 60k of files, 5 requests for the fix."""
    _, p = ca.rates_for(model, 70000)
    before = 72000 * p[1] + 6 * 40000 * p[3] + 3000 * p[4]
    after = {"resume": 72000 * p[1] + 6 * 72000 * p[3] + 3000 * p[4],
             "compact": 72000 * p[3] + 32000 * p[1] + 6 * 20000 * p[3] + 6000 * p[4],
             "handover": 2 * 72000 * p[3] + 20000 * p[1] + 7 * 18000 * p[3] + 5000 * p[4]}
    return {a: (before + v) / 1e6 for a, v in after.items()}


# ------------------------------------------------------------------ one run
class Claude:
    """Runs the CLI and tracks spend. Each call reports its session's running total.

    Spend is saved to disk around every call. CALL_CAP is charged first and corrected afterwards, so
    a crash, a timeout or Ctrl-C leaves the full cap on record instead of nothing.
    """

    def __init__(self, a):
        self.a, self.totals, self.ledger = a, {}, a.out / "spend.jsonl"
        self.spent = sum(load(self.ledger))

    def charge(self, usd):
        self.spent += usd
        with self.ledger.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(usd) + "\n")

    def ask(self, prompt, folder, sid, new):
        if self.spent >= self.a.max_total_usd:
            raise BudgetReached("spent %.2f USD" % self.spent)
        cmd = [self.a.claude_bin, "-p", prompt, "--output-format", "json", "--model", self.a.model,
               "--safe-mode", "--strict-mcp-config", "--tools", "Read,Edit,Write",
               "--permission-mode", "acceptEdits", "--permission-prompts", "none", "--max-budget-usd", str(CALL_CAP),
               "--session-id" if new else "--resume", sid]
        env = dict(os.environ, CLAUDE_CODE_PROMPT_CACHE_TTL="5m", DISABLE_AUTO_COMPACT="1")
        self.charge(CALL_CAP)
        try:
            p = subprocess.run(cmd, cwd=folder, env=env, capture_output=True, text=True, timeout=900,
                               stdin=subprocess.DEVNULL)
            out = json.loads(p.stdout)
            total = float(out["total_cost_usd"])
        except (subprocess.TimeoutExpired, ValueError, KeyError, TypeError):
            raise RunFailed("no readable reply")
        step = total - self.totals.get(sid, 0.0)
        if step < 0:
            raise RunFailed("reported cost went down, so it is not a running total")
        self.totals[sid] = total
        self.charge(step - CALL_CAP)
        if p.returncode or out.get("is_error"):
            raise RunFailed("command failed")
        if out.get("session_id") not in (None, sid):
            raise RunFailed("session id changed")
        return out.get("result") or "", step


def transcript(root, sids):
    objs = []
    for sid in sids:
        for path in pathlib.Path(root).glob("*/%s.jsonl" % sid):
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                try:
                    objs.append((json.loads(line), False))
                except ValueError:
                    pass
    return ca.collect(objs)


def score_fix(folder, task):
    code = ("import importlib.util as u\ns = u.spec_from_file_location('m', %r)\n"
            "m = u.module_from_spec(s)\ns.loader.exec_module(m)\n" % str(folder / task["file"])) + task["check"]
    try:
        return subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, timeout=20,
                              env={}).returncode == 0
    except subprocess.TimeoutExpired:
        return False


def score_recall(text, want):
    found = re.search(r"\{.*\}", text, re.S)
    try:
        got = json.loads(found.group(0)) if found else {}
    except ValueError:
        got = {}
    def right(answer, v):
        answer = str(answer).lower()
        return re.findall(r"\d+", answer) == [v] if v.isdigit() else v in re.findall(r"[a-z0-9-]+", answer)
    return sum(right(got.get(k, ""), v) for k, v in want.items())


def one_run(claude, a, name, arm):
    task, sid = TASKS[name], str(uuid.uuid4())
    sids = [sid]
    with tempfile.TemporaryDirectory(prefix="pause-bench-") as tmp:
        folder = pathlib.Path(tmp).resolve()
        build_repo(folder, task)
        build = sum(claude.ask(p, folder, sid, new=(i == 0))[1] for i, p in enumerate(context_prompts(task)))
        prep = 0.0
        if arm == "compact":
            prep = claude.ask("/compact " + KEEP, folder, sid, new=False)[1]
            bounds = transcript(a.projects_root, [sid])["bounds"]
            if not bounds:
                raise RunFailed("no compaction marker")
            # The summary call has to read the whole context, so it cannot cost less than that.
            if not bounds[-1]["pre"] or prep < 0.5 * bounds[-1]["pre"] * ca.rates_for(a.model, bounds[-1]["pre"])[1][3] / 1e6:
                raise RunFailed("compaction cost looks unreported")
        elif arm == "handover":
            prep = claude.ask("Write HANDOVER.md for a colleague who has not seen this conversation. " + KEEP,
                              folder, sid, new=False)[1]
            if not (folder / "HANDOVER.md").is_file():
                raise RunFailed("no handover file")
        time.sleep(a.pause)
        fix = task["fix"]
        if arm == "handover":
            sid = str(uuid.uuid4())
            sids.append(sid)
            fix = "Read HANDOVER.md first. " + fix.replace("I gave you earlier", "in it")
        after = claude.ask(fix, folder, sid, new=(arm == "handover"))[1]
        text, cost = claude.ask("Answer from what you know, without reading files. Reply with only a JSON object with "
                                "these keys and short string values: " + ", ".join(task["ask"]),
                                folder, sid, new=False)
        col = transcript(a.projects_root, sids)
        logged = sum(ca.price_turn(t) or 0 for t in col["turns"].values())
        return {"build_usd": build, "prep_usd": prep, "after_usd": after + cost,
                "break_usd": prep + after + cost, "transcript_usd": logged,
                "fixed": score_fix(folder, task), "recall": score_recall(text, task["ask"])}


# ------------------------------------------------------------------ report
def load(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()] if path.is_file() else []


def report(rows):
    ok = [r for r in rows if r["status"] == "ok"]
    lines, stats = ["finished and scored: %d of %d planned" % (len(ok), len(run_list()))], {}
    for arm in ARMS:
        g = [r for r in ok if r["arm"] == arm]
        if g:
            stats[arm] = (statistics.median(r["break_usd"] for r in g), sum(r["fixed"] for r in g) / len(g),
                          statistics.mean(r["recall"] for r in g))
            lines.append("%-9s n=%d  median break cost $%.3f  fixed %d of %d  mean recall %.1f of 5"
                         % (arm, len(g), stats[arm][0], sum(r["fixed"] for r in g), len(g), stats[arm][2]))
    # The compact arm is left out: its summary call is never in the transcript.
    odd = sum(abs(r["transcript_usd"] / (r["build_usd"] + r["break_usd"]) - 1) > COST_GAP
              for r in ok if r["arm"] != "compact")
    if odd:
        lines.append("WARNING: reported and transcript cost differ by over %.0f%% in %d runs. Check before you "
                     "trust the result." % (100 * COST_GAP, odd))
    if len(ok) < MIN_VALID or len(stats) < len(ARMS):
        return lines + ["verdict: PILOT NOT VALID (needs %d finished runs and all arms)" % MIN_VALID]
    base = stats["resume"]
    for arm in ARMS[1:]:
        s = stats[arm]
        win = s[0] <= base[0] * (1 - WIN) and s[1] >= base[1] and s[2] >= base[2] - RECALL_SLACK
        lines.append("%s vs resume: %+.0f%% cost, %s" % (arm, 100 * (s[0] / base[0] - 1),
                                                         "beats resume" if win else "no clear win"))
    return lines + ["exploratory: small sample, see docs/pause-test-plan.md"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--approved", action="store_true", help="make real Claude calls")
    ap.add_argument("--report", action="store_true", help="score saved results and exit")
    ap.add_argument("--max-total-usd", type=float, help="stop before the next command past this total")
    ap.add_argument("--limit", type=int, help="run at most this many runs now")
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--pause", type=float, default=PAUSE_S, help="seconds; only change it to test the kit")
    ap.add_argument("--out", type=pathlib.Path, default=HERE / "runs")
    ap.add_argument("--claude-bin", default="claude")
    ap.add_argument("--projects-root", default=os.path.expanduser("~/.claude/projects"))
    a = ap.parse_args(argv)
    if ca.price_key(a.model) is None:
        ap.error("no prices for this model; add it to analyzer/compaction_analyzer.py")
    saved = a.out / "results.jsonl"
    def results():     # never mix models or pause lengths
        return [r for r in load(saved) if (r["model"], r["pause_s"]) == (a.model, a.pause)]
    rows = results()
    if a.report:
        print("\n".join(report(rows)))
        return 0
    done = {(r["task"], r["arm"], r["repeat"]) for r in rows if r["status"] == "ok"}
    todo = [r for r in run_list() if r not in done][:a.limit]
    est = estimate(a.model)
    print("%d runs to do on %s, about $%.2f at list price, at least %.0f minutes of waiting"
          % (len(todo), a.model, sum(est[r[1]] for r in todo), len(todo) * a.pause / 60))
    if not a.approved:
        for t, arm, n in todo:
            print("  %-9s %-9s repeat %d  about $%.2f" % (t, arm, n, est[arm]))
        print("Plan only. Nothing was run. Add --approved and --max-total-usd to run it.")
        return 0
    if a.max_total_usd is None or not 0 < a.max_total_usd < float("inf"):
        ap.error("--approved needs --max-total-usd")
    a.out.mkdir(parents=True, exist_ok=True)
    claude, failures = Claude(a), 0
    for name, arm, n in todo:
        start = claude.spent
        row = {"task": name, "arm": arm, "repeat": n, "model": a.model, "pause_s": a.pause}
        try:
            row.update(one_run(claude, a, name, arm), status="ok")
            failures = 0
        except (RunFailed, BudgetReached) as e:
            row.update(status="failed", reason=str(e))
            failures += 1
            stop = isinstance(e, BudgetReached)
        else:
            stop = False
        row["spent_usd"] = claude.spent - start
        with saved.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, sort_keys=True) + "\n")
        print("%-9s %-9s repeat %d: %s, total $%.2f" % (name, arm, n, row.get("reason", "ok"), claude.spent), flush=True)
        if stop or failures == 2:
            print("Stopped: %s" % ("budget reached" if stop else "two failures in a row"))
            break
    print("\n".join(report(results())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
