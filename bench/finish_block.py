"""Finish a Study 2 block that an outage or a usage limit cut off after `warm`.

    python3 finish_block.py --block 3                                      # rebuild the saved options, no calls
    python3 finish_block.py --block 3 --approved --max-total-usd 9         # then run the options that are left

Only `warm` needs a live cache, and it always runs first. The rest need a cold one, so a longer break changes nothing
they measure. The options that are left run in the planned order, 330 seconds apart, from the same base session, notes
and compacted copies. An option that already got a reply is never run again. The finished rows are rebuilt from
raw.jsonl and the session files by the same scoring code. `--check 1` rebuilds a finished block and compares it with
what was saved.
"""
import argparse
import json
import os
import pathlib
import random
import sys
import tempfile
import time
import uuid

import leave_bench as lb

pb = lb.pb


def base_folder(root, base):
    """The session file of `base` and the folder it ran in."""
    path = next(pathlib.Path(root).glob("*/%s.jsonl" % base))
    lines = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
    used = {b["name"] for o in lines if o.get("type") == "assistant" for b in (o["message"].get("content") or []) if b.get("type") == "tool_use"}
    if used - {"Read", "Grep", "Glob"}:
        raise pb.RunFailed("the base session changed files, so they cannot be rebuilt")
    return path, next((pathlib.Path(o["cwd"]) for o in lines if o.get("cwd")), None)


def fill(folder, s, block):
    folder.mkdir(parents=True)
    pb.build_repo(folder, {"file": "README.txt", "code": "Back-office tool.\n", "chars": 11500})
    lb.plant(folder, s["lines"], lb.SEED + 200 + block)


def looked_up(path, answer):
    """opened_files() for the session whose reply is this answer. Two options can give the same answer: then they must agree."""
    want = {json.dumps(answer, ensure_ascii=x)[1:-1] for x in (True, False)}
    looked = set()
    with tempfile.TemporaryDirectory() as d:
        (pathlib.Path(d) / "p").mkdir()
        for p in path.parent.glob("*.jsonl"):
            lines = p.read_text(encoding="utf-8").splitlines()
            end = next((i for i, x in enumerate(lines) if '"assistant"' in x and any(w in x for w in want)), None)
            if end is not None:      # stop at the answer, because the task that follows may open files
                (pathlib.Path(d) / "p" / p.name).write_text("\n".join(lines[:end + 1]), encoding="utf-8")
                looked.add(lb.opened_files(d, p.stem))
    if len(looked) != 1:
        raise pb.RunFailed("cannot tell whether files were opened for one answer")
    return looked.pop()


def rebuild(a, block, raw, build):
    """The rows of the options that finished, as one_block would have written them."""
    s, rows = lb.scenario(block), []
    path = base_folder(a.projects_root, raw[0]["base"])[0]
    size = max(t["in"] + t["read"] + t["w5"] + t["w1"] for t in pb.transcript(a.projects_root, [raw[0]["base"]])["turns"].values())
    for r in raw:
        right = lb.score_facts(r["answer"], s["facts"])
        looked = looked_up(path, r["answer"])
        if looked:
            right.update(file_warning=0, file_value=0)
        with tempfile.TemporaryDirectory() as d:
            folder = pathlib.Path(d) / "work"
            fill(folder, s, block)
            if r["config"] is not None:
                (folder / "config.py").write_text(r["config"], encoding="utf-8")
            passed = pb.score_fix(folder, s)
        rows.append({"block": block, "model": a.model, "pause_s": lb.COLD_S, "option": r["option"], "order": len(rows), "build_usd": build,
                     "prep_usd": r["prep_usd"], "after_usd": r["after_usd"], "break_usd": r["prep_usd"] + r["after_usd"],
                     "ping_usd": sum(r["pings"]) / len(r["pings"]) if r["pings"] else None, "facts": right, "looked": looked, "passed": passed,
                     "first_read": r["first_read"], "session_tokens": size, "words": len(r["note"].split()) if r["note"] is not None else None})
    return rows


PREPARED = ("compact", "compact-keep", "note-short", "note-full")      # the order one_block prepares them in


def has(text, prompt):
    return any(json.dumps(prompt, ensure_ascii=x)[1:-1] in text for x in (True, False))


def left_over(path):
    """{option: compacted session id, or the note's text}, read from the block's session files."""
    got = {}
    for p in path.parent.glob("*.jsonl"):
        text = p.read_text(encoding="utf-8")
        for o, prompt in (("note-short", lb.NOTE_SHORT), ("note-full", lb.NOTE_FULL)):
            if has(text, prompt):
                said = [x for x in map(json.loads, text.splitlines()) if x.get("type") == "assistant"]     # not Claude Code's own request log
                used = [b for x in said for b in x["message"].get("content") or []
                        if b.get("type") == "tool_use" and b["name"] in ("Write", "Edit")]
                if o in got or len(used) != 1 or used[0]["name"] != "Write" or pathlib.Path(used[0]["input"]["file_path"]).name != "HANDOVER.md":
                    raise pb.RunFailed("cannot recover " + o)
                got[o] = used[0]["input"]["content"]
        if '"compact_boundary"' in text:
            o = "compact-keep" if has(text, pb.KEEP) else "compact"
            if o in got:
                raise pb.RunFailed("cannot recover " + o)
            got[o] = p.stem
    return got


def costs(a, raw):
    """(cost of the base session, {option: cost to prepare}) from the ledger, checked against every saved cost."""
    steps = [json.loads(x) for x in (a.out / "spend.jsonl").read_text().splitlines()]
    n = 2 * (8 + 4 + lb.WARM_PINGS + 2 * len(raw) + 1)      # build, prepare, warm messages, two calls an option, the call that failed
    steps = steps[-n:]
    calls = [x + y for x, y in zip(steps[::2], steps[1::2])]
    prep, rest = dict(zip(PREPARED, calls[8:12])), calls[12 + lb.WARM_PINGS:]
    want = [(calls[12:12 + lb.WARM_PINGS], raw[0]["pings"])] + [([sum(rest[2 * i:2 * i + 2])], [r["after_usd"]]) for i, r in enumerate(raw)]
    want += [([prep[r["option"]]], [r["prep_usd"]]) for r in raw if r["option"] in prep]
    if len(steps) != n or set(steps[::2]) != {pb.CALL_CAP} or abs(calls[-1]) > 1e-9 or \
            any(abs(x - y) > 1e-6 for got, saved in want for x, y in zip(got, saved)):
        raise pb.RunFailed("the ledger does not match the saved options")
    return sum(calls[:8]), prep


def finish(claude, a, block, base, build, prep, size, todo):
    """Run each option in `todo` as one_block does, in a rebuilt copy of the same folder."""
    s, (path, folder) = lb.scenario(block), base_folder(a.projects_root, base)
    if folder.exists() or not folder.parent.name.startswith("pause-bench-"):
        raise pb.RunFailed("the old folder is not free to rebuild")
    left = left_over(path)
    for o in todo:
        if o.startswith("compact") and has((path.parent / (left[o] + ".jsonl")).read_text(encoding="utf-8"), lb.QUESTION):
            raise pb.RunFailed(o + " was already asked")
    try:
        for i, o in enumerate(todo):
            if i:
                time.sleep(a.pause)
            lb.wait_online(a)
            lb.shutil.rmtree(folder, ignore_errors=True)
            fill(folder, s, block)
            for p in folder.iterdir():
                os.utime(p, (1.7e9, 1.7e9))     # older than the session, as in the original run
            mine, sid, fork = o.startswith("note"), str(uuid.uuid4()), None
            if mine:
                (folder / "HANDOVER.md").write_text(left[o], encoding="utf-8")
            elif o == "resume":
                fork, claude.totals[base] = base, build
            else:
                sid = left[o]
                claude.totals[sid] = build + prep[o]
            before = {mid for x in (base, sid) for mid, _ in lb.responses(a.projects_root, x)}
            text, cost = claude.ask(("Read HANDOVER.md first. " if mine else "") + lb.question(s["facts"], block), folder, sid, new=mine, fork=fork)
            read = lb.first_read(a.projects_root, sid, before)
            if read / size > lb.COLD_MAX:
                raise pb.RunFailed(o + " was still cached")
            task = s["task"].replace("everything we agreed", "everything in HANDOVER.md") if mine else s["task"]
            after = claude.ask(task, folder, sid, new=False)[1]
            made = folder / "config.py"
            note = left[o] if mine else None if o == "resume" else pb.look_back(a.projects_root, [sid], 0, {"services": []})[1]
            with (a.out / "raw.jsonl").open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"block": block, "base": base, "option": o, "answer": text, "note": note, "first_read": read,
                                     "prep_usd": prep.get(o, 0.0), "after_usd": after + cost, "pings": None,
                                     "config": made.read_text(encoding="utf-8") if made.is_file() else None}) + "\n")
            print("  %s done, $%.3f. Total $%.2f" % (o, prep.get(o, 0.0) + after + cost, claude.spent), flush=True)
    finally:
        lb.shutil.rmtree(folder.parent, ignore_errors=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--block", type=int)
    ap.add_argument("--check", type=int, metavar="BLOCK")
    ap.add_argument("--approved", action="store_true")
    ap.add_argument("--max-total-usd", type=float, default=lb.HARD_STOP)
    ap.add_argument("--pause", type=float, default=lb.COLD_S, help="seconds; only change it to test the kit")
    ap.add_argument("--model", default=pb.MODEL)
    ap.add_argument("--out", type=pathlib.Path, default=lb.HERE / "runs" / "leave")
    ap.add_argument("--claude-bin", default="claude")
    ap.add_argument("--projects-root", default=os.path.expanduser("~/.claude/projects"))
    a = ap.parse_args(argv)
    a.hard_stop_usd, a.tools, block = lb.HARD_STOP, lb.TOOLS, a.check or a.block
    saved = pb.load(a.out / "results.jsonl")
    old = [r for r in saved if r["block"] == block]
    raw = [r for r in pb.load(a.out / "raw.jsonl") if r["block"] == block]
    raw = [r for r in raw if r["base"] == raw[-1]["base"]]
    if a.check:
        new = rebuild(a, block, raw, old[0]["build_usd"])
        same = [{k: round(v, 9) if isinstance(v, float) else v for k, v in r.items()} for r in new] == \
               [{k: round(v, 9) if isinstance(v, float) else v for k, v in r.items()} for r in old]
        print("block %d rebuilt: %s" % (block, "same as saved" if same else "DIFFERENT"))
        return 0 if same else 1
    if old or not raw or raw[0]["option"] != "warm" or len({r["option"] for r in raw}) != len(raw):
        print("Nothing to finish: this needs an unsaved block with `warm` done")
        return 1
    order = [o for o in lb.OPTIONS if o != "warm"]
    random.Random(lb.SEED + 100 + block).shuffle(order)
    todo, claude = [o for o in order if o not in {r["option"] for r in raw}], pb.Claude(a)
    build, prep = costs(a, raw)
    rows = rebuild(a, block, raw, build)
    for r in rows:
        print("  block %d  %-12s $%.3f  facts %d of 20  test %s" % (block, r["option"], r["break_usd"], sum(r["facts"].values()), "pass" if r["passed"] else "FAIL"))
    print("left to run: %s. Build cost $%.3f, spent so far $%.2f" % (", ".join(todo), build, claude.spent), flush=True)
    left_over(base_folder(a.projects_root, raw[0]["base"])[0])      # stops here if a note or a compacted session is missing
    if not a.approved:
        return 0
    if claude.spent + 0.5 > min(lb.HARD_STOP, a.max_total_usd):
        print("Not enough budget left")
        return 1
    finish(claude, a, block, raw[0]["base"], build, prep, rows[0]["session_tokens"], todo)
    raw = [r for r in pb.load(a.out / "raw.jsonl") if r["base"] == raw[0]["base"]]
    rows = rebuild(a, block, raw, build)
    with (a.out / "results.jsonl").open("a", encoding="utf-8") as fh:
        fh.writelines(json.dumps(r, sort_keys=True) + "\n" for r in rows)
    for r in rows:
        print("  block %d  %-12s $%.3f  %s  test %s" % (block, r["option"], r["break_usd"], r["facts"], "pass" if r["passed"] else "FAIL"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
