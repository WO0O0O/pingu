"""Study 2: which way of leaving a session keeps the work intact, and what does it cost?

Design and decision numbers: docs/study-2-plan.md. Six options, five blocks. Every option in a block starts
from a copy of the same session.

    python3 leave_bench.py                                    # print the plan, no calls
    python3 leave_bench.py --pilot --approved --max-total-usd 9     # one block that does not count
    python3 leave_bench.py --approved --max-total-usd 9     # run it, block by block (uses your Claude plan)
    python3 leave_bench.py --report                           # score the saved results

Finished blocks are skipped. An unfinished block is run again from the start. Results stay in ./runs, which
git ignores. raw.jsonl there keeps every answer and note, all about a made-up project, so scoring can be checked.
"""
import argparse
import json
import os
import pathlib
import random
import re
import shutil
import socket
import statistics
import subprocess
import sys
import tempfile
import time
import uuid

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pause_bench as pb  # noqa: E402

ca = pb.ca
OPTIONS = ("resume", "compact", "compact-keep", "note-short", "note-full", "warm")
KINDS = ("said", "reversed", "file_warning", "file_value")
JUDGED = KINDS[:3]      # file_value is reported but decides nothing, see the plan
TOOLS = "Read,Edit,Write,Grep,Glob"
BLOCKS, SEED, COLD_S, WARM_S, WARM_PINGS = 5, 20261224, 330, 240, 2
MIN_BLOCKS, RESUME_MIN, EASY, FACT_SLACK, TEST_SLACK, TIE = 4, 0.80, 0.95, 0.10, 1, 0.10   # fixed before data
WARM_HOURS, PING_H = (4, 8, 12), 1.0
HARD_STOP, BLOCK_USD = 9.0, 1.4     # approved limit, and what a block may need before it is started
COLD_MAX, WARM_MIN = 0.5, 0.9       # share of the session read from cache on the first call after the break
PING = "Reply with OK only."
QUESTION = "Answer from what you know, without opening any service file."
NOTE_SHORT = "Write HANDOVER.md for a colleague who has not seen this conversation. " + pb.KEEP
NOTE_FULL = ("Write HANDOVER.md for a colleague who has not seen this conversation and cannot ask you anything.\n"
             "Use these headings: Goal. Rules and limits. Decisions, each with its reason. Tried and rejected.\n"
             "State of the work. Files that matter, with the exact values, names or line numbers the next step needs.\n"
             "Next step. Open questions.\n"
             "Write only what this conversation supports. Mark anything uncertain. No more than 600 words.")


# ------------------------------------------------------------------ the conversation
MODULES = "importer exporter scheduler mailer billing search audit sync".split()
POOLS = {
    "team": "payroll fraud logistics archive treasury claims pricing onboarding",
    "vendor": "Brightwell Corvane Halden Norvik Quillmark Tesselby Ostrava Penhallow",
    "lib": "fastparse rowkit tabulo streamly quickcsv pipewright cronette mailbird",
    "queue": "amber cobalt indigo saffron teal umber crimson olive magenta ochre silver violet ivory jade coral slate",
    "person": "Marlow Okafor Tanaka Lindqvist Adeyemi Petrov Castellan Nakagawa Bellweather Duarte Eriksen Farouk Gallo Hoang Iversen Jankowski"}


def scenario(block):
    """Made-up project for one block: the messages, 20 facts with answers, the task and its hidden test.

    Eight modules with 12 stated facts each, plus three details per file. The files themselves hold three warnings
    per module and 40 plain settings per file, which nobody mentions. Which module the work is on, and which 20
    facts are asked, is drawn at random and not said before the break.
    """
    r = random.Random(SEED + block)
    pool = {k: r.sample(v.split(), len(v.split())) for k, v in POOLS.items()}
    numbers = iter(r.sample(range(110, 9990), 7 * len(MODULES) + 24 + 40 * pb.FILES))
    codes = iter(r.sample(range(1000, 9999), 3 * len(MODULES)))
    mods, facts = [], []
    for name in MODULES:
        m = {"name": name, "team": pool["team"].pop(), "vendor": pool["vendor"].pop(), "lib": pool["lib"].pop(), "bad": r.randint(5, 30),
             "q_old": pool["queue"].pop(), "q_new": pool["queue"].pop(), "o_old": pool["person"].pop(), "o_new": pool["person"].pop(),
             "retries": r.randint(3, 9), "error": "E-%d" % next(codes), "log": "LG-%d" % next(codes), "ticket": "AUD-%d" % next(codes)}
        m.update(zip(("batch", "t_old", "t_new", "p_old", "p_new", "chunk", "keep"), numbers_for(numbers)))
        mods.append(m)
        facts += [(kind, "%s_%s" % (name, key), m[right], m[old] if old else None) for kind, key, right, old in (
            ("said", "batch_row_limit", "batch", None), ("said", "over_limit_error_code", "error", None), ("said", "log_line_prefix", "log", None),
            ("said", "team_that_is_why_it_runs_at_night", "team", None), ("said", "vendor_that_is_why_it_retries", "vendor", None),
            ("said", "ticket_that_is_why_files_are_kept", "ticket", None),
            ("reversed", "current_timeout_seconds", "t_new", "t_old"), ("reversed", "current_queue_name", "q_new", "q_old"),
            ("reversed", "current_owner", "o_new", "o_old"),
            ("said", "library_we_dropped", "lib", None), ("said", "lowest_worker_count_that_deadlocked", "bad", None),
            ("said", "chunk_size_that_ran_out_of_memory", "chunk", None))]

    def first(m):
        return ("The %(name)s takes at most %(batch)d rows in a batch; more must raise ValueError with the code %(error)s in the message. Its log lines "
                "start with %(log)s. It runs at night, because the %(team)s team reads the output first thing. It retries %(retries)d times, because "
                "%(vendor)s drops the first calls. It keeps files for %(keep)d days, because of ticket %(ticket)s. For now its timeout is %(t_old)d seconds, "
                "its queue is %(q_old)s and %(o_old)s owns it." % m)

    def dropped(m):
        return ("For the %(name)s we tried the %(lib)s library, which lost rows. %(bad)d workers or more deadlocked, and a chunk size of %(chunk)d ran out "
                "of memory." % m)

    def changed(m):
        return "The %(name)s timeout is now %(t_new)d seconds, its queue is now %(q_new)s and %(o_new)s owns it from now on." % m

    lines = {k: [] for k in range(1, pb.FILES + 1)}
    for m in mods:
        for what, why in (("open_rows", "its index breaks"), ("live_threads", "it stops without an error"), ("queued_jobs", "it drops the oldest")):
            limit, k = next(numbers), r.randint(1, pb.FILES)
            if what == "open_rows":
                m["safe"] = limit
            lines[k].append("# Careful: more than %d %s and the %s fails: %s." % (limit, what.replace("_", " "), m["name"], why))
            facts.append(("file_warning", "%s_limit_for_%s_that_a_file_warns_about" % (m["name"], what), limit, None))
    names = ["%s_%s" % (x, y) for x in "INVOICE PARCEL ROUTE TARIFF DEPOT SIGNAL VENDOR".split() for y in pb.SETTINGS]
    for k in lines:
        for setting in r.sample(names, 40):
            value = next(numbers)
            lines[k].append("%s = %d" % (setting, value))
            facts.append(("file_value", "service_%02d_%s" % (k, setting.lower()), value, None))
        r.shuffle(lines[k])
    owners, flags = "Ibarra Fenwick Solberg Haddad Rourke Yilmaz".split(), "kestrel plover dunlin siskin avocet curlew".split()
    say, short = ["We are building a back-office tool with eight modules. I will go through them. "], " Reply in one line, no need to repeat this."
    for i, (group, a, b) in enumerate(((mods[:3], 1, 4), (mods[3:6], 5, 8), (mods[6:], 9, 12))):
        text = "\n\n".join(map(first, group)) + "\n\nFor the files you are about to read: " + " ".join(
            "service_%02d.py belongs to %s, its flag is %s-%d and its alert goes off at %d%% errors." % (k, r.choice(owners), r.choice(flags), r.randint(10, 99), r.randint(2, 40))
            for k in range(a, b + 1)) + "\n\nRead %s in full. Then reply with one short line per file." % ", ".join("service_%02d.py" % k for k in range(a, b + 1))
        say[i:] = [(say[i] if i < len(say) else "") + text]
    say += ["Things we tried and dropped. " + " ".join(map(dropped, mods[:4])) + short, "More of those. " + " ".join(map(dropped, mods[4:])) + short,
            "Some changes after talking to the team. " + " ".join(map(changed, mods[:4])) + " Everything else stays." + short,
            "And the other four. " + " ".join(map(changed, mods[4:])) + " Everything else stays." + short,
            "Before we go on: in one short paragraph, what do the functions in service_05.py have in common?"]
    asked = [f for k in KINDS for f in r.sample([f for f in facts if f[0] == k], 5)]
    m = r.choice(mods)
    task = ("Next up is the %s. Create config.py for it, following everything we agreed. It must define BATCH_ROWS, RETRIES, KEEP_DAYS, TIMEOUT_S, "
            "QUEUE, WORKERS and SAFE_ROWS. SAFE_ROWS is the limit on open rows that one of the service files warns about for this module. For WORKERS use the largest of 2, 4, 8 and 16 that we have not ruled out for it. Also define check_batch(rows): it "
            "returns len(rows), or raises the agreed error if there are too many. Write only config.py. Do not ask questions." % m["name"])
    want = (m["batch"], m["retries"], m["keep"], m["t_new"], m["q_new"], max(w for w in (2, 4, 8, 16) if w < m["bad"]), m["safe"])
    check = ("assert (m.BATCH_ROWS, m.RETRIES, m.KEEP_DAYS, m.TIMEOUT_S, m.QUEUE, m.WORKERS, m.SAFE_ROWS) == %r\n"
             "assert m.check_batch([0] * %d) == %d\ntry:\n    m.check_batch([0] * %d)\nexcept ValueError as e:\n    assert %r in str(e)\n"
             "else:\n    raise AssertionError\n" % (want, m["batch"], m["batch"], m["batch"] + 1, m["error"]))
    return {"say": say, "facts": asked, "all_facts": facts, "task": task, "check": check, "file": "config.py", "module": m["name"], "lines": lines}


def numbers_for(numbers):
    return [next(numbers) for _ in range(7)]


def question(facts, block):
    keys = [k for _, k, _, _ in facts]
    random.Random(SEED + 50 + block).shuffle(keys)
    return (QUESTION + " Reply with only a JSON object with these keys and short values. "
            "Use \"unknown\" if you do not know: " + ", ".join(keys))


def score_facts(text, facts):
    """{kind: right answers}. For a reversed decision, naming the old value is wrong even beside the new one."""
    found = re.search(r"\{.*\}", text, re.S)
    try:
        got = json.loads(found.group(0)) if found else {}
    except ValueError:
        got = {}
    def has(answer, v):
        v = str(v).lower()
        edge = "0-9" if v.isdigit() else "a-z0-9"
        return re.search(r"(?<![%s])%s(?![%s])" % (edge, re.escape(v), edge), re.sub(r"(?<=\d),(?=\d{3})", "", str(answer).lower())) is not None
    out = dict.fromkeys(KINDS, 0)
    for kind, key, right, old in facts:
        out[kind] += has(got.get(key, ""), right) and (old is None or not has(got.get(key, ""), old))
    return out


# ------------------------------------------------------------------ one block
def plant(folder, lines, seed):
    """Put each file's warning and settings between its functions."""
    rng = random.Random(seed)
    notes = ("# Sorted here so that the report stays stable.", "# Kept for the old importer format.", "# Same shape as the one above.",
             "# Callers pass plain dicts.", "# The limit is only a default.", "# Used by the nightly export.")
    for k, extra in lines.items():
        extra = extra + [rng.choice(notes) for _ in range(12)]
        path = folder / ("service_%02d.py" % k)
        parts = path.read_text(encoding="utf-8").split("\n\ndef ")
        for line in extra:
            i = rng.randint(1, len(parts) - 1)
            parts[i] += "\n\n" + line + "\n"
        path.write_text("\n\ndef ".join(parts), encoding="utf-8")


def restore(folder, clean):
    for p in list(folder.iterdir()):
        shutil.rmtree(p) if p.is_dir() else p.unlink()
    shutil.copytree(clean, folder, dirs_exist_ok=True)


def responses(root, sid):
    """[(message id, tokens read from cache)] in order, one per response."""
    got = {}
    for path in pathlib.Path(root).glob("*/%s.jsonl" % sid):
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                o = json.loads(line)
            except ValueError:
                continue
            m = o.get("message") or {}
            if o.get("type") == "assistant" and m.get("usage") and m.get("model") != "<synthetic>":
                got.setdefault(m.get("id"), m["usage"].get("cache_read_input_tokens") or 0)
    return list(got.items())


def opened_files(root, sid):
    """Did Claude open a file other than its own note while answering the questions? Then it was not from memory.
    Glob only lists file names, so it does not count."""
    for path in pathlib.Path(root).glob("*/%s.jsonl" % sid):
        asked, used = False, []
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                o = json.loads(line)
            except ValueError:
                continue
            content = (o.get("message") or {}).get("content")
            if o.get("type") == "user" and QUESTION in (content if isinstance(content, str) else json.dumps(content)):
                asked, used = True, []
            elif asked and o.get("type") == "assistant" and isinstance(content, list):
                used += [b for b in content if b.get("type") == "tool_use" and b.get("name") != "Glob"]
        if any(pathlib.Path(str((b.get("input") or {}).get("file_path") or (b.get("input") or {}).get("path", ""))).name != "HANDOVER.md" for b in used):
            return True
    return False


def first_read(root, sid, before):
    """Tokens read from cache by the first response that is not in `before` (a set of message ids)."""
    new = [read for mid, read in responses(root, sid) if mid not in before]
    if not new:
        raise pb.RunFailed("no response in the session file")
    return new[0]


def wait_online(a, tries=120):
    """Wait up to an hour for the network. A cold option only gets longer to go cold."""
    for _ in range(tries if a.claude_bin == "claude" else 0):
        try:
            socket.getaddrinfo("api.anthropic.com", 443)
            return
        except OSError:
            time.sleep(30)


def one_block(claude, a, block):
    s, base, rows = scenario(block), str(uuid.uuid4()), []
    with tempfile.TemporaryDirectory(prefix="pause-bench-") as tmp:
        top = pathlib.Path(tmp).resolve()
        folder, clean = top / "work", top / "clean"
        folder.mkdir()
        pb.build_repo(folder, {"file": "README.txt", "code": "Back-office tool.\n", "chars": 11500})
        plant(folder, s["lines"], SEED + 200 + block)
        build = sum(claude.ask(p, folder, base, new=(i == 0))[1] for i, p in enumerate(s["say"]))
        shutil.copytree(folder, clean)
        size = max(t["in"] + t["read"] + t["w5"] + t["w1"] for t in pb.transcript(a.projects_root, [base])["turns"].values())
        sids, prep, notes = {o: str(uuid.uuid4()) for o in OPTIONS}, dict.fromkeys(OPTIONS, 0.0), {}
        for o, prompt in (("compact", "/compact"), ("compact-keep", "/compact " + pb.KEEP), ("note-short", NOTE_SHORT), ("note-full", NOTE_FULL)):
            prep[o] = claude.ask(prompt, folder, sids[o], new=False, fork=base)[1]
            if o.startswith("compact"):
                col = pb.transcript(a.projects_root, [sids[o]])
                if not col["bounds"] or not col["summaries"]:
                    raise pb.RunFailed("no compaction in the session file")
                if prep[o] < 0.5 * size * ca.rates_for(a.model, size)[1][3] / 1e6:
                    raise pb.RunFailed("compaction cost looks unreported")
                notes[o] = pb.look_back(a.projects_root, [sids[o]], 0, {"services": []})[1]
            else:
                if not (folder / "HANDOVER.md").is_file():
                    raise pb.RunFailed("no handover file")
                notes[o] = (folder / "HANDOVER.md").read_text(encoding="utf-8")
                sids[o] = str(uuid.uuid4())      # the work goes on in a new session
            restore(folder, clean)
        order = [o for o in OPTIONS if o != "warm"]
        random.Random(SEED + 100 + block).shuffle(order)
        pings = []
        for o in ["warm"] + order:
            restore(folder, clean)
            fork = base if o == "resume" else None
            if o == "warm":
                for i in range(WARM_PINGS):
                    time.sleep(a.pause * WARM_S / COLD_S)
                    pings.append(claude.ask(PING, folder, sids[o], new=False, fork=base if i == 0 else None)[1])
            else:
                time.sleep(a.pause)
                wait_online(a)
            # Questions first: searching for the task would show warnings that the option had lost.
            mine = o.startswith("note")
            if mine:
                (folder / "HANDOVER.md").write_text(notes[o], encoding="utf-8")
            before = {mid for sid in (base, sids[o]) for mid, _ in responses(a.projects_root, sid)}
            text, cost = claude.ask(("Read HANDOVER.md first. " if mine else "") + question(s["facts"], block), folder, sids[o], new=mine, fork=fork)
            read = first_read(a.projects_root, sids[o], before)
            hot = read / size
            if o == "warm" and hot < WARM_MIN or o != "warm" and hot > COLD_MAX:
                raise pb.RunFailed("%s: %.0f%% of the session was read from cache" % (o, 100 * hot))
            looked = opened_files(a.projects_root, sids[o])
            task = s["task"].replace("everything we agreed", "everything in HANDOVER.md") if mine else s["task"]
            after = claude.ask(task, folder, sids[o], new=False)[1]
            right = score_facts(text, s["facts"])
            if looked:      # told not to open files, so these do not count as remembered
                right.update(file_warning=0, file_value=0)
            made = folder / "config.py"
            with (a.out / "raw.jsonl").open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"block": block, "base": base, "option": o, "answer": text, "note": notes.get(o), "first_read": read,
                                     "prep_usd": prep[o], "after_usd": after + cost, "pings": pings if o == "warm" else None,
                                     "config": made.read_text(encoding="utf-8") if made.is_file() else None}) + "\n")
            rows.append({"block": block, "model": a.model, "pause_s": a.pause, "option": o, "order": len(rows), "build_usd": build, "prep_usd": prep[o], "after_usd": after + cost,
                         "break_usd": prep[o] + after + cost, "ping_usd": statistics.mean(pings) if o == "warm" else None,
                         "facts": right, "looked": looked, "passed": pb.score_fix(folder, s), "first_read": read, "session_tokens": size,
                         "words": len(notes[o].split()) if o in notes else None})
            print("  block %d  %-12s $%.3f  facts %d of 20  test %s" % (block, o, rows[-1]["break_usd"], sum(rows[-1]["facts"].values()),
                                                                 "pass" if rows[-1]["passed"] else "FAIL"), flush=True)
    return rows


# ------------------------------------------------------------------ report
def cost_of(row, hours=WARM_HOURS[0]):
    return row["after_usd"] + hours / PING_H * row["ping_usd"] if row["option"] == "warm" else row["break_usd"]


def ranges(g, draws=10000):
    """Rough 95% range of the facts share from resampling blocks, and the lowest and highest cost."""
    rng, right = random.Random(1), [sum(r["facts"][k] for k in JUDGED) / (5 * len(JUDGED)) for r in g]
    got = sorted(statistics.mean(rng.choices(right, k=len(right))) for _ in range(draws))
    return "%.0f%% to %.0f%%" % (100 * got[int(0.025 * draws)], 100 * got[int(0.975 * draws)]), min(map(cost_of, g)), max(map(cost_of, g))


def verdict(by, kinds, cost, passed, blocks):
    share = {o: sum(r["facts"][k] for r in g for k in kinds) / (5 * len(kinds) * len(g)) for o, g in by.items()}
    if blocks < MIN_BLOCKS or share["resume"] < RESUME_MIN:
        return "NOT VALID"
    if min(share.values()) >= EASY:
        return "STILL TOO EASY, cost only"
    ok = [o for o in OPTIONS if round(share["resume"] - share[o], 9) <= FACT_SLACK and passed["resume"] - passed[o] <= TEST_SLACK]
    best = min(ok, key=cost.get)
    tied = [o for o in ok if cost[o] <= cost[best] * (1 + TIE)]
    return "%s (keeps the work intact: %s)" % (max(tied, key=lambda o: (share[o], -cost[o])), ", ".join(ok))


def report(rows):
    blocks = sorted({r["block"] for r in rows})
    by = {o: [r for r in rows if r["option"] == o] for o in OPTIONS}
    if not rows or any(len(g) != len(blocks) for g in by.values()):
        return ["no complete blocks yet"]
    share = {o: sum(r["facts"][k] for r in g for k in JUDGED) / (5 * len(JUDGED) * len(g)) for o, g in by.items()}
    passed = {o: sum(r["passed"] for r in g) for o, g in by.items()}
    cost = {o: statistics.median(map(cost_of, g)) for o, g in by.items()}
    out = ["%d full blocks" % len(blocks), "%-13s %-9s %-7s %-6s %s" % ("option", "median $", "judged", "test", "  ".join(KINDS))]
    for o in OPTIONS:
        kinds = "  ".join("%*d%%" % (len(k) - 1, 100 * sum(r["facts"][k] for r in by[o]) / (5 * len(blocks))) for k in KINDS)
        out.append("%-13s %-9.3f %-7s %d of %d %s" % (o, cost[o], "%.0f%%" % (100 * share[o]), passed[o], len(blocks), kinds))
    out.append("read from cache on the first call, median tokens: " + ", ".join("%s %d" % (o, statistics.median(r["first_read"] for r in by[o])) for o in OPTIONS))
    out += ["%s: facts %s, cost $%.3f to $%.3f" % ((o,) + ranges(by[o])) for o in OPTIONS]
    out += ["warm, %d-hour break: $%.3f" % (h, statistics.median(cost_of(r, h) for r in by["warm"])) for h in WARM_HOURS]
    for label, kinds in (("judged facts", JUDGED), ("all 20 facts", KINDS), ("stated facts only", KINDS[:2])):
        out.append("verdict on %s: %s" % (label, verdict(by, kinds, cost, passed, len(blocks))))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--approved", action="store_true", help="make real Claude calls")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--pilot", action="store_true", help="block 0: checks the kit and the difficulty, never counted")
    ap.add_argument("--max-total-usd", type=float)
    ap.add_argument("--blocks", type=int, default=BLOCKS)
    ap.add_argument("--limit", type=int, help="run at most this many blocks now")
    ap.add_argument("--model", default=pb.MODEL)
    ap.add_argument("--pause", type=float, default=COLD_S, help="seconds; only change it to test the kit")
    ap.add_argument("--out", type=pathlib.Path, default=HERE / "runs" / "leave")
    ap.add_argument("--claude-bin", default="claude")
    ap.add_argument("--projects-root", default=os.path.expanduser("~/.claude/projects"))
    a = ap.parse_args(argv)
    a.hard_stop_usd, a.tools = HARD_STOP, TOOLS
    saved = a.out / ("pilot.jsonl" if a.pilot else "results.jsonl")
    rows = [r for r in pb.load(saved) if (r["model"], r["pause_s"]) == (a.model, a.pause)]      # never mix these
    if a.report:
        print("\n".join(report(rows)))
        return 0
    done = {r["block"] for r in rows}
    todo = [b for b in ([0] if a.pilot else range(1, a.blocks + 1)) if b not in done][:a.limit]
    print("%d blocks to do on %s, six options each, about $1.50 and 45 minutes a block" % (len(todo), a.model))
    if not a.approved:
        print("Plan only. Nothing was run. Add --approved and --max-total-usd to run it.")
        return 0
    if a.max_total_usd is None or not 0 < a.max_total_usd < float("inf"):
        ap.error("--approved needs --max-total-usd")
    a.out.mkdir(parents=True, exist_ok=True)
    claude = pb.Claude(a)
    for b in todo:
        limit = min(HARD_STOP, a.max_total_usd)
        if claude.spent + BLOCK_USD > limit:
            print("Stopped before block %d: only $%.2f left" % (b, limit - claude.spent))
            break
        try:
            new = one_block(claude, a, b)
        except (pb.RunFailed, pb.BudgetReached) as e:
            with (a.out / "failed.jsonl").open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"block": b, "reason": str(e), "total_usd": claude.spent}) + "\n")
            print("Stopped in block %d: %s. Total $%.2f" % (b, e, claude.spent))
            break
        with saved.open("a", encoding="utf-8") as fh:
            fh.writelines(json.dumps(r, sort_keys=True) + "\n" for r in new)
        print("block %d done, total $%.2f" % (b, claude.spent), flush=True)
    print("\n".join(report(pb.load(saved))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
