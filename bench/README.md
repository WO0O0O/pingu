# Pause test

You leave a big Claude Code session and come back after the cache has expired. Is it cheapest to resume, to compact before you leave, or to start a new session from a handover note? And does Claude still remember what it needs?

[Results](../docs/results.md) and the [plan with its decision numbers](../docs/pause-test-plan.md).

```
python3 bench/pause_bench.py                                  # show the plan and estimate; makes no calls
python3 bench/pause_bench.py --approved --max-total-usd 10    # run it; uses your Claude plan or API key
python3 bench/pause_bench.py --report                         # score what has finished
```

- The full pilot is 12 runs: about $5 at list price (an estimate) and at least 66 minutes of waiting.
- Keep the computer awake, or a run can fail halfway. On a Mac, put `caffeinate -i` in front of the command and leave the lid open.
- Add `--limit 3` to try the first three runs. The same command later carries on where it stopped.
- It stops at your budget, or after two failures in a row. The check happens between commands, so the total can go over by the cost of one command.
- Spend is remembered in `runs/spend.jsonl`, so the budget covers all your attempts together. Delete `runs/` to start again.
- It runs the edited Python file to score it, in a temporary folder.
