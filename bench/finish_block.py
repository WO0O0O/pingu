"""Finish a Study 2 block that lost its last option, `resume`, to a network failure.

    python3 finish_block.py --block 2                                      # rebuild the saved options, no calls
    python3 finish_block.py --block 2 --approved --max-total-usd 9         # then run `resume`

Only for `resume`, and only if it never got a reply. It copies the untouched base session, which is cold after any
break over 5 minutes, so a longer break changes nothing it measures. The other five rows are rebuilt from raw.jsonl
and the session files by the same scoring code. `--check 1` rebuilds a finished block and compares it with what was saved.
"""
import argparse
import json
import os
import pathlib
import sys
import tempfile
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


def finish(claude, a, block, base, rows):
    """Run `resume` as one_block does, in a rebuilt copy of the same folder."""
    s, folder, sid = lb.scenario(block), base_folder(a.projects_root, base)[1], str(uuid.uuid4())
    if folder.exists() or not folder.parent.name.startswith("pause-bench-"):
        raise pb.RunFailed("the old folder is not free to rebuild")
    claude.totals[base] = rows[0]["build_usd"]
    try:
        fill(folder, s, block)
        for p in folder.iterdir():
            os.utime(p, (1.7e9, 1.7e9))     # older than the session, as in the original run
        lb.wait_online(a)
        before = {mid for mid, _ in lb.responses(a.projects_root, base)}
        text, cost = claude.ask(lb.question(s["facts"], block), folder, sid, new=False, fork=base)
        read = lb.first_read(a.projects_root, sid, before)
        if read / rows[0]["session_tokens"] > lb.COLD_MAX:
            raise pb.RunFailed("resume was still cached")
        after = claude.ask(s["task"], folder, sid, new=False)[1]
        made = folder / "config.py"
        raw = {"block": block, "base": base, "option": "resume", "answer": text, "note": None, "first_read": read, "prep_usd": 0.0,
               "after_usd": after + cost, "pings": None, "config": made.read_text(encoding="utf-8") if made.is_file() else None}
        with (a.out / "raw.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(raw) + "\n")
    finally:
        lb.shutil.rmtree(folder.parent, ignore_errors=True)
    return raw


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--block", type=int)
    ap.add_argument("--check", type=int, metavar="BLOCK")
    ap.add_argument("--build-usd", type=float, help="what the base session cost; default: from the spend ledger")
    ap.add_argument("--approved", action="store_true")
    ap.add_argument("--max-total-usd", type=float, default=lb.HARD_STOP)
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
    if old or sorted(r["option"] for r in raw) != sorted(set(lb.OPTIONS) - {"resume"}):
        print("Nothing to finish: this needs all options but resume, and no saved block")
        return 1
    claude = pb.Claude(a)
    if a.build_usd is None:      # the failed block is the last thing in the ledger: its calls end with the one that cost nothing
        steps = [json.loads(x) for x in (a.out / "spend.jsonl").read_text().splitlines()]
        steps = steps[-50:]      # 25 calls: 8 build, 4 leave, 2 messages, 10 for the finished options, 1 failed
        calls = [a_ + b_ for a_, b_ in zip(steps[::2], steps[1::2])]
        prep = {r["option"]: r["prep_usd"] for r in raw}
        if set(steps[::2]) != {pb.CALL_CAP} or calls[-1] != 0 or len(lb.scenario(block)["say"]) != 8 or \
                any(abs(calls[8 + i] - prep[o]) > 1e-6 for i, o in enumerate(("compact", "compact-keep", "note-short", "note-full"))):
            print("Cannot read the build cost from the ledger")
            return 1
        a.build_usd = sum(calls[:8])
    rows = rebuild(a, block, raw, a.build_usd)
    for r in rows:
        print("  block %d  %-12s $%.3f  facts %d of 20  test %s" % (block, r["option"], r["break_usd"], sum(r["facts"].values()), "pass" if r["passed"] else "FAIL"))
    print("build cost $%.3f, spent so far $%.2f" % (a.build_usd, claude.spent))
    if not a.approved:
        return 0
    if claude.spent + 0.5 > min(lb.HARD_STOP, a.max_total_usd):
        print("Not enough budget left")
        return 1
    raw.append(finish(claude, a, block, raw[0]["base"], rows))
    rows = rebuild(a, block, raw, a.build_usd)
    with (a.out / "results.jsonl").open("a", encoding="utf-8") as fh:
        fh.writelines(json.dumps(r, sort_keys=True) + "\n" for r in rows)
    print("resume $%.3f, %s, test %s. Total $%.2f" % (rows[-1]["break_usd"], rows[-1]["facts"], rows[-1]["passed"], claude.spent))
    return 0


if __name__ == "__main__":
    sys.exit(main())
