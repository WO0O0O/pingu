# Files test: what if you need the old files after the break?

Written 2026-12-23, before any result. **Run the same day: see [results.md](results.md).** The plan below is unchanged, apart from this line and the "Extra repeats" section.

## Why

In the [first pause test](results.md), the work after the break did not need the files Claude had read before it. That suits a handover note and `/compact`. This test removes that advantage.

## What changes

Same kit, same three arms, same break, same 12 files. Only the work after the break is different. Each file now holds 12 settings, spread through the code. Claude must copy one of them, `RETRY_BUDGET_SECONDS`, into a table, using rules that were stated only in the chat. Nothing before the break says which setting will be needed.

| Task | Files needed after the break |
|---|---|
| `few` | 3 of 12 |
| `all` | 12 of 12 |

2 tasks x 3 arms x 2 repeats = 12 runs.

## Decision numbers

Each task is scored on its own. Break cost, fixes and recall are measured as before.

| Result | Number |
|---|---|
| Valid | At least 10 of 12 runs finish, with every arm in both tasks |
| An arm beats `resume` | Median break cost at least 20% lower, share of fixes no lower, mean recall no more than 1 of 5 lower |
| `resume` wins | The arm costs at least 20% more, and `resume` is no worse on fixes and recall by the same rule |
| Not a fair test | On average, the note or summary already held more than a quarter of the needed values. Then the files were not needed, and the arm gets no verdict |
| No clear win | Anything else |

Each run also records how many of the needed files were read again after the break, and how many needed values the note or summary held.

## What we expect

Written down so that we can be wrong in public: with 3 files, a handover note should still be cheaper. With all 12, resuming should be about level or cheaper.

## Extra repeats (added 23 to 24 December 2026, after the results above were known)

The win with 3 files rested on one `handover` run. We add the planned run that never started and two more, only for that arm. They cannot change the verdict rules. They are published whatever they show. If the median of all the runs is no longer 20% below `resume`, the claim comes off the README.

## Limits

- Two runs per arm in each task. Costs barely moved between repeats last time, but this cannot show small differences.
- Claude has no search tool here, so it has to read a file to find the constant. With search, going back to a few files is cheaper than this test shows.
- Same simulated break, model and session size as the first test.

Run it with `python3 bench/pause_bench.py --suite files --approved --max-total-usd 7.6`.
