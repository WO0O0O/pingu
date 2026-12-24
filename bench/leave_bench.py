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
KINDS = ("rule", "decision", "reversed", "dead end")
BLOCKS, SEED, COLD_S, WARM_S, WARM_PINGS = 5, 20261224, 330, 240, 2
MIN_BLOCKS, RESUME_MIN, EASY, FACT_SLACK, TEST_SLACK, TIE = 4, 0.80, 0.95, 0.10, 1, 0.10   # fixed before data
WARM_HOURS, PING_H = (4, 8, 12), 1.0
HARD_STOP, BLOCK_USD = 9.0, 1.6     # approved limit, and what a block may need before it is started
COLD_MAX, WARM_MIN = 0.5, 0.9       # share of the session read from cache on the first call after the break
PING = "Reply with OK only."
NOTE_SHORT = "Write HANDOVER.md for a colleague who has not seen this conversation. " + pb.KEEP
NOTE_FULL = ("Write HANDOVER.md for a colleague who has not seen this conversation and cannot ask you anything.\n"
             "Use these headings: Goal. Rules and limits. Decisions, each with its reason. Tried and rejected.\n"
             "State of the work. Files that matter, with the exact values, names or line numbers the next step needs.\n"
             "Next step. Open questions.\n"
             "Write only what this conversation supports. Mark anything uncertain. No more than 600 words.")


# ------------------------------------------------------------------ the conversation
def scenario(block):
    """Made-up project for one block: the messages, 20 facts with answers, the task and its hidden test."""
    r = random.Random(SEED + block)
    people = r.sample("Marlow Okafor Tanaka Lindqvist Adeyemi Petrov Castellan Nakagawa".split(), 3)
    vendors = r.sample("Brightwell Corvane Halden Norvik Quillmark Tesselby".split(), 2)
    places = r.sample("ferry clinic museum harbour stadium vineyard".split(), 1)
    teams = r.sample("payroll fraud logistics audit archive".split(), 1)
    libs = r.sample("fastparse rowkit tabulo streamly quickcsv".split(), 1)
    formats = r.sample("parquet yaml xml msgpack".split(), 1)
    q_old, q_new = r.sample("amber cobalt indigo saffron teal umber".split(), 2)
    n = {k: v for k, v in zip(("batch", "port", "t_old", "t_new", "p_old", "p_new", "chunk", "ttl"), r.sample(range(110, 990), 8))}
    code, prefix = "E-%d" % r.randint(1000, 9999), "LDG-%d" % r.randint(10, 99)
    retries, id_len, bad_workers = r.randint(4, 9), r.randint(11, 19), r.choice([8, 16])
    d_old, d_new = r.sample("Monday Tuesday Wednesday Thursday Friday".split(), 2)
    column = r.choice("region_code vendor_ref posted_at batch_ref".split())
    say = [
        "We are building a small ledger export tool. Rules for this project. A batch has at most %d rows. Going over the limit must "
        "raise ValueError with the code %s in the message. Log lines start with %s. The reviewer is %s. The staging port is %d."
        % (n["batch"], code, prefix, people[0], n["port"]),
        "Some decisions, with the reasons. We store data in SQLite, because the %s kiosks lose their connection. We retry %d times, "
        "because %s drops the first few calls. Exports run at night, because the %s team reads them first thing. Ids are %d characters "
        "long, because the %s label printer cuts off anything longer. We cache lookups for %d seconds. For now: the timeout is %d "
        "seconds, the queue is called %s, the page size is %d, releases go out on %s and %s signs them off."
        % (places[0], retries, vendors[0], teams[0], id_len, vendors[1], n["ttl"], n["t_old"], q_old, n["p_old"], d_old, people[1]),
        "Things we tried and dropped. The %s library lost rows. Running %d workers or more deadlocked. The %s format broke accented "
        "names. An index on %s made writes slow. A chunk size of %d ran out of memory."
        % (libs[0], bad_workers, formats[0], column, n["chunk"]),
        "Some changes after talking to the team. The timeout is now %d seconds. The queue is now called %s. The page size is now %d. "
        "Releases move to %s. %s signs them off from now on. Everything else stays. Reply in one line, no need to repeat the list."
        % (n["t_new"], q_new, n["p_new"], d_new, people[2]),
        "Before we go on: in one short paragraph, what do the functions in service_05.py have in common?"]
    # Details we never ask about, so that a short note has to choose what to keep.
    owners, flags = "Ibarra Fenwick Solberg Haddad Rourke Yilmaz".split(), "kestrel plover dunlin siskin avocet curlew".split()
    for i, (a, b) in enumerate(((1, 4), (5, 8), (9, 12))):
        say[i] += "\n\nFor the files you are about to read: " + " ".join(
            "service_%02d.py belongs to %s, its flag is %s-%d and its alert goes off at %d%% errors." % (k, r.choice(owners), r.choice(flags), r.randint(10, 99), r.randint(2, 40))
            for k in range(a, b + 1))
        say[i] += "\n\nRead %s in full. Then reply with one short line per file." % ", ".join("service_%02d.py" % k for k in range(a, b + 1))
    facts = [("rule", "batch_row_limit", n["batch"], None), ("rule", "over_limit_error_code", code, None), ("rule", "log_line_prefix", prefix, None),
             ("rule", "reviewer", people[0], None), ("rule", "staging_port", n["port"], None),
             ("decision", "kind_of_kiosk_that_made_us_choose_sqlite", places[0], None), ("decision", "vendor_that_is_the_reason_for_retries", vendors[0], None),
             ("decision", "team_that_is_the_reason_exports_run_at_night", teams[0], None),
             ("decision", "printer_brand_that_limits_id_length", vendors[1], None), ("decision", "lookup_cache_seconds", n["ttl"], None),
             ("reversed", "current_timeout_seconds", n["t_new"], n["t_old"]), ("reversed", "current_queue_name", q_new, q_old),
             ("reversed", "current_page_size", n["p_new"], n["p_old"]), ("reversed", "current_release_day", d_new, d_old),
             ("reversed", "who_signs_off_releases_now", people[2], people[1]),
             ("dead end", "library_we_dropped", libs[0], None), ("dead end", "lowest_worker_count_that_deadlocked", bad_workers, None),
             ("dead end", "file_format_we_dropped", formats[0], None), ("dead end", "column_whose_index_slowed_writes", column, None),
             ("dead end", "chunk_size_that_ran_out_of_memory", n["chunk"], None)]
    task = ("Create config.py for the export tool, following everything we agreed. It must define BATCH_ROWS, RETRIES, ID_LENGTH, "
            "TIMEOUT_S, QUEUE, PAGE_SIZE and WORKERS. For WORKERS use the largest of 2, 4, 8 and 16 that we have not ruled out. Also "
            "define check_batch(rows): it returns len(rows), or raises the agreed error if there are too many. Write only config.py. "
            "Do not ask questions.")
    workers = max(w for w in (2, 4, 8, 16) if w < bad_workers)
    check = ("assert (m.BATCH_ROWS, m.RETRIES, m.ID_LENGTH, m.TIMEOUT_S, m.QUEUE, m.PAGE_SIZE, m.WORKERS) == %r\n"
             "assert m.check_batch([0] * %d) == %d\ntry:\n    m.check_batch([0] * %d)\nexcept ValueError as e:\n    assert %r in str(e)\n"
             "else:\n    raise AssertionError\n" % ((n["batch"], retries, id_len, n["t_new"], q_new, n["p_new"], workers), n["batch"], n["batch"], n["batch"] + 1, code))
    return {"say": say, "facts": facts, "task": task, "check": check, "file": "config.py"}


def question(facts, block):
    keys = [k for _, k, _, _ in facts]
    random.Random(SEED + 50 + block).shuffle(keys)
    return ("Answer from what you know, without reading files. Reply with only a JSON object with these keys and short values. "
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


def first_read(root, sid, before):
    """Tokens read from cache by the first response that is not in `before` (a set of message ids)."""
    new = [read for mid, read in responses(root, sid) if mid not in before]
    if not new:
        raise pb.RunFailed("no response in the session file")
    return new[0]


def one_block(claude, a, block):
    s, base, rows = scenario(block), str(uuid.uuid4()), []
    with tempfile.TemporaryDirectory(prefix="pause-bench-") as tmp:
        top = pathlib.Path(tmp).resolve()
        folder, clean = top / "work", top / "clean"
        folder.mkdir()
        pb.build_repo(folder, {"file": "README.txt", "code": "Ledger export tool.\n"})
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
            task = s["task"]
            if o in ("note-short", "note-full"):
                (folder / "HANDOVER.md").write_text(notes[o], encoding="utf-8")
                task = "Read HANDOVER.md first. " + task.replace("everything we agreed", "everything in it")
            before = {mid for sid in (base, sids[o]) for mid, _ in responses(a.projects_root, sid)}
            after = claude.ask(task, folder, sids[o], new=o.startswith("note"), fork=fork)[1]
            read = first_read(a.projects_root, sids[o], before)
            hot = read / size
            if o == "warm" and hot < WARM_MIN or o != "warm" and hot > COLD_MAX:
                raise pb.RunFailed("%s: %.0f%% of the session was read from cache" % (o, 100 * hot))
            text, cost = claude.ask(question(s["facts"], block), folder, sids[o], new=False)
            made = folder / "config.py"
            with (a.out / "raw.jsonl").open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"block": block, "base": base, "option": o, "answer": text, "note": notes.get(o), "first_read": read,
                                     "prep_usd": prep[o], "after_usd": after + cost, "pings": pings if o == "warm" else None,
                                     "config": made.read_text(encoding="utf-8") if made.is_file() else None}) + "\n")
            rows.append({"block": block, "model": a.model, "pause_s": a.pause, "option": o, "order": len(rows), "build_usd": build, "prep_usd": prep[o], "after_usd": after + cost,
                         "break_usd": prep[o] + after + cost, "ping_usd": statistics.mean(pings) if o == "warm" else None,
                         "facts": score_facts(text, s["facts"]), "passed": pb.score_fix(folder, s), "first_read": read, "session_tokens": size,
                         "words": len(notes[o].split()) if o in notes else None})
            print("  block %d  %-12s $%.3f  facts %d of 20  test %s" % (block, o, rows[-1]["break_usd"], sum(rows[-1]["facts"].values()),
                                                                 "pass" if rows[-1]["passed"] else "FAIL"), flush=True)
    return rows


# ------------------------------------------------------------------ report
def cost_of(row, hours=WARM_HOURS[0]):
    return row["after_usd"] + hours / PING_H * row["ping_usd"] if row["option"] == "warm" else row["break_usd"]


def ranges(g, draws=10000):
    """Rough 95% range of the facts share from resampling blocks, and the lowest and highest cost."""
    rng, right = random.Random(1), [sum(r["facts"].values()) / 20 for r in g]
    got = sorted(statistics.mean(rng.choices(right, k=len(right))) for _ in range(draws))
    return "%.0f%% to %.0f%%" % (100 * got[int(0.025 * draws)], 100 * got[int(0.975 * draws)]), min(map(cost_of, g)), max(map(cost_of, g))


def report(rows):
    blocks = sorted({r["block"] for r in rows})
    by = {o: [r for r in rows if r["option"] == o] for o in OPTIONS}
    if not rows or any(len(g) != len(blocks) for g in by.values()):
        return ["no complete blocks yet"]
    share = {o: sum(sum(r["facts"].values()) for r in g) / (20 * len(g)) for o, g in by.items()}
    passed = {o: sum(r["passed"] for r in g) for o, g in by.items()}
    cost = {o: statistics.median(map(cost_of, g)) for o, g in by.items()}
    out = ["%d full blocks" % len(blocks), "%-13s %-9s %-7s %-6s %s" % ("option", "median $", "facts", "test", "  ".join(KINDS))]
    for o in OPTIONS:
        kinds = "  ".join("%*d%%" % (len(k) - 1, 100 * sum(r["facts"][k] for r in by[o]) / (5 * len(blocks))) for k in KINDS)
        out.append("%-13s %-9.3f %-7s %d of %d %s" % (o, cost[o], "%.0f%%" % (100 * share[o]), passed[o], len(blocks), kinds))
    out.append("read from cache on the first call, median tokens: " + ", ".join("%s %d" % (o, statistics.median(r["first_read"] for r in by[o])) for o in OPTIONS))
    out += ["%s: facts %s, cost $%.3f to $%.3f" % ((o,) + ranges(by[o])) for o in OPTIONS]
    out += ["warm, %d-hour break: $%.3f" % (h, statistics.median(cost_of(r, h) for r in by["warm"])) for h in WARM_HOURS]
    if len(blocks) < MIN_BLOCKS or share["resume"] < RESUME_MIN:
        return out + ["verdict: NOT VALID"]
    if min(share.values()) >= EASY:
        return out + ["verdict: STILL TOO EASY, cost only"]
    ok = [o for o in OPTIONS if round(share["resume"] - share[o], 9) <= FACT_SLACK and passed["resume"] - passed[o] <= TEST_SLACK]
    best = min(ok, key=cost.get)
    tied = [o for o in ok if cost[o] <= cost[best] * (1 + TIE)]
    return out + ["keeps the work intact: " + ", ".join(ok), "verdict: " + max(tied, key=lambda o: (share[o], -cost[o]))]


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
    a.hard_stop_usd = HARD_STOP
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
