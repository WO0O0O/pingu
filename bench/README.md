# Pause test

You leave a big Claude Code session and come back after the cache has expired. Is it cheapest to resume, to compact before you leave, or to start a new session from a handover note? And does Claude still remember what it needs?

There are two suites. `light` (the default) gives Claude new work after the break. `files` gives it work that needs 3 or all 12 of the old files.

[Results](../docs/results.md), and the plans with their decision numbers: [light](../docs/pause-test-plan.md), [files](../docs/files-test-plan.md).

```
python3 bench/pause_bench.py                                  # show the plan and estimate; makes no calls
python3 bench/pause_bench.py --approved --max-total-usd 10    # run it; uses your Claude plan or API key
python3 bench/pause_bench.py --report                         # score what has finished
python3 bench/pause_bench.py --suite files                    # the same three commands work for the other suite
```

- Each suite is 12 runs: about $6 (`light`) or $7 (`files`) at list price, and at least 66 minutes of waiting.
- Keep the computer awake, or a run can fail halfway. On a Mac, put `caffeinate -i` in front of the command and leave the lid open.
- Add `--limit 3` to try the first three runs. The same command later carries on where it stopped.
- It stops at your budget, or after two failures in a row. The check happens between commands, so the total can go over by the cost of one command.
- Spend is remembered in `runs/spend.jsonl` (`runs/files/` for the other suite), so the budget covers all your attempts together. Delete `runs/` to start again.
- It runs the edited Python file to score it, in a temporary folder.
