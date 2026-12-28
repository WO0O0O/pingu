"""Study 3: does /compact lose things in a 300,000-token session, and does the message you give it matter?

Plan and decision numbers: docs/study-3-plan.md. One long session per block, copied for every /compact.

    python3 message_bench.py                                          # print the plan, no calls
    python3 message_bench.py --pilot --approved --max-total-usd 4     # one block that does not count
    python3 message_bench.py --approved --max-total-usd 13            # run the counted blocks
    python3 message_bench.py --report                                 # score the saved results
    python3 message_bench.py --recount                                # Study 2: count the facts in its saved summaries

Finished blocks are skipped. Results stay in ./runs, which git ignores.
"""
import argparse
import json
import os
import pathlib
import random
import re
import statistics
import sys
import tempfile
import time
import uuid

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import leave_bench as lb  # noqa: E402
import pause_bench as pb  # noqa: E402

ca = pb.ca

OPTIONS = ("plain", "vague", "short", "detailed")
KINDS = ("said", "reversed", "file_warning")
PARTS, PER_PART, BLOCKS, REPEATS, SEED = 3, 8, 3, 4, 20261225
KEPT, GAP = 0.95, 0.10       # fixed before data: "nothing much lost", and a difference that counts
CONTROL_MIN = 0.80           # the uncompacted session must get this share of the questions right
SIZE_MIN = 250000            # tokens the session must reach
# A warm block costs about 2.85. room() needs about 0.85 spare before every call, so a block must start with more.
HARD_STOP, BLOCK_USD = 18.59, 4.0     # for Sonnet 5.5; other models are scaled by price
REFRESH_S = 200             # the cache lasts 300 seconds, and summary requests did not seem to keep it alive
MESSAGES = {
    "plain": "/compact",
    "vague": "/compact Retain all relevant context and important context.",
    "short": "/compact " + pb.KEEP,
    "detailed": "/compact Next I will work on the %s. Keep every rule, limit, reason, dropped idea, current value and file "
                "warning about it, with exact numbers, names and codes. For the other modules keep one line each. "
                "Drop file contents, old values and anything already finished."}


def scenario(block):
    """24 made-up modules in three parts: 11 stated facts and 3 file warnings each, 336 in all. Every value is unique."""
    r = random.Random(SEED + block)
    numbers = iter(r.sample(range(1000, 9990), 6000))
    sounds = [a + b + c for a in "bra cor dul fen gri hol jas kel mir nor pel qui ros tav vel wen".split()
              for b in "a e i o u".split() for c in "ndor lvik mbry rtex sken ttle".split()]
    words = iter(r.sample(sounds, len(sounds)))
    modules = r.sample("importer exporter scheduler mailer billing search audit sync archiver notifier uploader indexer renderer router "
                       "tagger validator merger splitter reporter ledger-writer parser throttler reconciler dispatcher".split(), PARTS * PER_PART)
    say, facts, lines = [], [], []
    for part in range(PARTS):
        rules, dropped, changed, planted = [], [], [], {k: [] for k in range(1, pb.FILES + 1)}
        for name in modules[part * PER_PART:(part + 1) * PER_PART]:
            batch, keep, chunk, t_old, t_new = (next(numbers) for _ in range(5))
            error, log, ticket = "E-%d" % next(numbers), "LG-%d" % next(numbers), "AUD-%d" % next(numbers)
            team, vendor, lib, q_old, q_new, o_old, o_new = (next(words) for _ in range(7))
            rules.append("The %s takes at most %d rows in a batch; more must raise ValueError with the code %s. Its log lines start with %s. It runs "
                         "at night, because the %s team reads the output first thing. It retries, because %s drops the first calls. It keeps files for "
                         "%d minutes, because of ticket %s. For now its timeout is %d ms, its queue is %s and %s owns it."
                         % (name, batch, error, log, team, vendor, keep, ticket, t_old, q_old, o_old))
            dropped.append("For the %s we tried the %s library, which lost rows, and a chunk size of %d, which ran out of memory." % (name, lib, chunk))
            changed.append("The %s timeout is now %d ms, its queue is now %s and %s owns it from now on." % (name, t_new, q_new, o_new))
            facts += [(kind, "%s_%s" % (name, key), v, old, name) for kind, key, v, old in (
                ("said", "batch_row_limit", batch, None), ("said", "over_limit_error_code", error, None), ("said", "log_line_prefix", log, None),
                ("said", "team_that_is_why_it_runs_at_night", team, None), ("said", "vendor_that_is_why_it_retries", vendor, None),
                ("said", "ticket_that_is_why_files_are_kept", ticket, None), ("said", "library_we_dropped", lib, None),
                ("said", "chunk_size_that_ran_out_of_memory", chunk, None), ("reversed", "current_timeout_ms", t_new, t_old),
                ("reversed", "current_queue_name", q_new, q_old), ("reversed", "current_owner", o_new, o_old))]
            for what, why in (("open_rows", "its index breaks"), ("live_threads", "it stops without an error"), ("queued_jobs", "it drops the oldest")):
                v = next(numbers)
                planted[r.randint(1, pb.FILES)].append("# Careful: more than %d %s and the %s fails: %s." % (v, what.replace("_", " "), name, why))
                facts.append(("file_warning", "%s_limit_for_%s_that_a_file_warns_about" % (name, what), v, None, name))
        names = ["%s_%s" % (x, y) for x in "INVOICE PARCEL ROUTE TARIFF DEPOT SIGNAL VENDOR".split() for y in pb.SETTINGS]
        for k in planted:
            planted[k] += ["%s = %d" % (n, next(numbers)) for n in r.sample(names, 40)]
            r.shuffle(planted[k])
        lines.append(planted)
        for i in range(3):
            chunk_of = rules[i * 3:i * 3 + 3]
            files = ", ".join("part_%d/service_%02d.py" % (part + 1, k) for k in range(i * 4 + 1, i * 4 + 5))
            say.append(("Part %d of a back-office tool. " % (part + 1) if i == 0 else "") + "\n\n".join(chunk_of) +
                       "\n\nRead %s in full. Then reply with one short line per file." % files)
        say.append("Things we tried and dropped. " + " ".join(dropped) + " Reply in one line, no need to repeat this.")
        say.append("Some changes after talking to the team. " + " ".join(changed) + " Everything else stays. Reply in one line, no need to repeat this.")
    module = r.choice(modules)
    ours = [f for f in facts if f[4] == module]
    return {"say": say, "all_facts": facts, "lines": lines, "module": module,
            "facts": [f[:4] for f in ours + r.sample([f for f in facts if f[4] != module], 14)], "ours": {f[1] for f in ours}}


def holds(text, value):
    """Is this exact value in the text? It does not check that the text ties it to the right module."""
    v, text = str(value).lower(), re.sub(r"(?<=\d),(?=\d{3})", "", text.lower())
    edge = "0-9" if v.isdigit() else "a-z0-9"
    return re.search(r"(?<![%s])%s(?![%s])" % (edge, re.escape(v), edge), text) is not None


def count(text, s):
    """Facts found in a summary: by kind, for the module the work goes on with, and for all the others."""
    out = {k: [0, 0] for k in KINDS + ("next", "others")}
    for kind, key, value, _, module in s["all_facts"]:
        for k in (kind, "next" if module == s["module"] else "others"):
            out[k][0] += holds(text, value)
            out[k][1] += 1
    return out


def answers(text, s):
    """Questions right after the break: [next module, others], 14 each."""
    right = [0, 0]
    for f in s["facts"]:
        right[f[1] not in s["ours"]] += sum(lb.score_facts(text, [f[:4]]).values())
    return right


def room(claude, a, size):
    """Stop before a call that might not fit in the budget, even if the cache has run out."""
    worst = 0.1 + size * ca.rates_for(a.model, size)[1][1] / 1e6
    if claude.spent + worst > a.hard_stop_usd:
        raise pb.BudgetReached("spent %.2f USD, and the next call could cost %.2f" % (claude.spent, worst))


def one_block(claude, a, block):
    s, base, rows = scenario(block), str(uuid.uuid4()), []
    with tempfile.TemporaryDirectory(prefix="pause-bench-") as tmp:
        folder = pathlib.Path(tmp).resolve()
        for i, planted in enumerate(s["lines"]):
            part = folder / ("part_%d" % (i + 1))
            part.mkdir()
            pb.build_repo(part, {"file": "README.txt", "code": "Back-office tool.\n", "chars": 11500}, seed=pb.SEED + i)
            lb.plant(part, planted, SEED + 200 + 10 * block + i)
        build = sum(claude.ask(p, folder, base, new=(i == 0))[1] for i, p in enumerate(s["say"]))
        size = max(t["in"] + t["read"] + t["w5"] + t["w1"] for t in pb.transcript(a.projects_root, [base])["turns"].values())
        print("  block %d built: %d tokens, $%.2f" % (block, size, build), flush=True)
        if size < a.size_min:
            raise pb.RunFailed("the session is only %d tokens" % size)
        runs = [(o, n) for n in range(1, REPEATS + 1) for o in OPTIONS]
        random.Random(SEED + 100 + block).shuffle(runs)
        warmed = time.time()
        for o, n in [("control", 1)] + runs:
            room(claude, a, size)
            if time.time() - warmed > a.refresh:
                claude.ask(lb.PING, folder, str(uuid.uuid4()), new=False, fork=base)
                warmed = time.time()
                room(claude, a, size)
            sid, text, prep, words, found = str(uuid.uuid4()), "", 0.0, None, None
            if o != "control":
                message = MESSAGES[o] % s["module"] if o == "detailed" else MESSAGES[o]
                prep = claude.ask(message, folder, sid, new=False, fork=base)[1]
                text = pb.look_back(a.projects_root, [sid], 0, {"services": []})[1]
                if not text:
                    raise pb.RunFailed("no compaction summary")
                words, found = len(text.split()), count(text, s)
            right = cost = reply = None
            looked = False
            if n == 1:      # ask only once per option, to save money
                reply, cost = claude.ask(lb.question(s["facts"], block), folder, sid, new=False, fork=base if o == "control" else None)
                looked, right = lb.opened_files(a.projects_root, sid), answers(reply, s)
            with (a.out / "raw.jsonl").open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"block": block, "option": o, "repeat": n, "summary": text, "answer": reply}) + "\n")
            if o != "control" and prep > max(0.2, 0.5 * size * ca.rates_for(a.model, size)[1][0] / 1e6):     # after saving it
                raise pb.RunFailed("the cache had run out: one summary cost %.2f USD" % prep)
            rows.append({"block": block, "model": a.model, "option": o, "repeat": n, "build_usd": build, "prep_usd": prep, "ask_usd": cost,
                         "words": words, "found": found, "right": right, "looked": looked, "session_tokens": size})
            print("  block %d  %-8s %d  $%.3f  %s" % (block, o, n, prep, "%s words, %d of %d facts" % (
                words, *map(sum, zip(*(found[k] for k in KINDS)))) if found else "questions right %s" % right), flush=True)
    return rows


def share(rows, keys):
    return sum(r["found"][k][0] for r in rows for k in keys) / sum(r["found"][k][1] for r in rows for k in keys)


def report(rows):
    blocks = sorted({r["block"] for r in rows})
    if not rows:
        return ["no complete blocks yet"]
    by = {o: [r for r in rows if r["option"] == o] for o in OPTIONS}
    control = [r for r in rows if r["option"] == "control"]
    out = ["%d blocks" % len(blocks), "%-9s %-8s %-6s %-6s %-6s %-6s %s" % ("message", "median $", "words", "all", "next", "others", "  ".join(KINDS))]
    for o, g in by.items():
        out.append("%-9s %-8.3f %-6d %-6s %-6s %-6s %s" % (o, statistics.median(r["prep_usd"] for r in g), statistics.median(r["words"] for r in g),
                   *("%.0f%%" % (100 * share(g, k)) for k in (KINDS, ["next"], ["others"])), "  ".join("%.0f%%" % (100 * share(g, [k])) for k in KINDS)))
    for o, g in by.items():      # warnings were kept or lost as a group in the pilot, so count summaries too
        out.append("%-9s file warnings: all kept in %d of %d summaries, none in %d" % (
            o, sum(r["found"]["file_warning"][0] == r["found"]["file_warning"][1] for r in g), len(g), sum(r["found"]["file_warning"][0] == 0 for r in g)))
    for o, g in [("control", control)] + list(by.items()):
        asked = [r for r in g if r["right"]]
        out.append("%-9s questions right: next %d, others %d, of %d each%s" % (o, sum(r["right"][0] for r in asked), sum(r["right"][1] for r in asked),
                   14 * len(asked), "  (opened files %d times)" % sum(r["looked"] for r in asked) if any(r["looked"] for r in asked) else ""))
    if sum(sum(r["right"]) for r in control) / (28 * len(control)) < CONTROL_MIN or any(r["looked"] for r in control):
        return out + ["NOT VALID: the uncompacted session did not know enough, or opened files"]
    out.append("Does plain /compact lose things? %s" % ("NO, not here" if share(by["plain"], KINDS) >= KEPT else "YES"))
    if blocks == [0] and all(share(by[o], KINDS) >= KEPT for o in OPTIONS[:3]):
        out.append("STOP: plain, vague and short all kept 95% or more, so more blocks cannot rank them")
    for label, keys in (("everything", KINDS), ("the next module", ["next"])):
        for o in OPTIONS[1:]:
            gaps = [share([r for r in by[o] if r["block"] == b], keys) - share([r for r in by["plain"] if r["block"] == b], keys) for b in blocks]
            same = all(x >= GAP for x in gaps) or all(x <= -GAP for x in gaps)
            out.append("%s against plain, %s: %s%s" % (o, label, ", ".join("%+.0f" % (100 * x) for x in gaps),
                                                      "  DIFFERENT" if same else "  no clear difference"))
    return out + (["Fewer than %d blocks: a hint, not a result" % BLOCKS] if len(blocks) < BLOCKS else [])


def recount(path):
    """Look for the planted facts of Study 2 in its saved summaries and notes. Free: no calls."""
    kept, out = {}, []
    for r in pb.load(path):
        if r["note"] and r["block"] > 0:
            kept[r["option"], r["block"]] = r["note"]
    for (o, b), text in sorted(kept.items()):
        # Worker counts are small numbers that could match by chance, so they are left out.
        facts = [f for f in lb.scenario(b)["all_facts"] if "worker_count" not in f[1]]
        out.append("%-13s block %d  %4d words  " % (o, b, len(text.split())) + "  ".join(
            "%s %d of %d" % (k, sum(holds(text, f[2]) for f in facts if f[0] == k), sum(f[0] == k for f in facts)) for k in lb.KINDS))
    return out or ["no saved Study 2 results on this machine"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--approved", action="store_true", help="make real Claude calls")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--recount", action="store_true")
    ap.add_argument("--pilot", action="store_true", help="block 0, never counted")
    ap.add_argument("--max-total-usd", type=float)
    ap.add_argument("--model", default=pb.MODEL)
    ap.add_argument("--size-min", type=int, default=SIZE_MIN, help="only change it to test the kit")
    ap.add_argument("--refresh", type=float, default=REFRESH_S, help="only change it to test the kit")
    ap.add_argument("--out", type=pathlib.Path, default=HERE / "runs" / "message")
    ap.add_argument("--claude-bin", default="claude")
    ap.add_argument("--projects-root", default=os.path.expanduser("~/.claude/projects"))
    a = ap.parse_args(argv)
    if a.recount:
        print("\n".join(recount(HERE / "runs" / "leave" / "raw.jsonl")))
        return 0
    price = ca.rates_for(a.model, SIZE_MIN)[1]
    if price is None:
        ap.error("no price known for this model, so the budget cannot be kept. Add it to PRICES in analyzer/compaction_analyzer.py")
    scale = price[1] / ca.rates_for(pb.MODEL, SIZE_MIN)[1][1]
    hard_stop, block_usd = HARD_STOP * scale, BLOCK_USD * scale
    a.tools = lb.TOOLS
    saved = a.out / ("pilot.jsonl" if a.pilot else "results.jsonl")
    rows = [r for r in pb.load(saved) if r["model"] == a.model]
    if a.report:
        print("\n".join(report(rows)))
        return 0
    todo = [b for b in ([0] if a.pilot else range(1, BLOCKS + 1)) if b not in {r["block"] for r in rows}]
    print("%d blocks to do on %s, about $%.2f each" % (len(todo), a.model, 2.85 * scale))
    if not a.approved:
        print("Plan only. Nothing was run. Add --approved and --max-total-usd to run it.")
        return 0
    if a.max_total_usd is None or not 0 < a.max_total_usd < float("inf"):
        ap.error("--approved needs --max-total-usd")
    limit = a.hard_stop_usd = min(hard_stop, a.max_total_usd)
    a.out.mkdir(parents=True, exist_ok=True)
    claude = pb.Claude(a)
    for b in todo:
        if claude.spent + block_usd > limit:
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
    print("\n".join(report([r for r in pb.load(saved) if r["model"] == a.model])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
