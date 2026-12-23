# Pause test: what is the cheapest way to come back to a big session?

Written 2026-12-23, before any run. **Run the same day: see [results.md](results.md).** The plan below is unchanged, apart from this line.

## Why this test

Test 0b found that rebuilding expired cache is a large cost. The fix is a habit, not a tool: what you do before and after a break. This test compares three habits.

| Arm | Before the break | After the break |
|---|---|---|
| `resume` | Nothing | Resume the same session |
| `compact` | Run `/compact` while the cache is warm | Resume the same session |
| `handover` | Ask Claude to write `HANDOVER.md` | Start a new session that reads the file |

## Method

- Each run gets a fresh copy of a small generated code base, built from a fixed seed.
- Three prompts build context: read 12 files and take in five facts that are stated only in the chat.
- The break is 330 seconds. The cache lifetime is set to 5 minutes, so a short wait has the same effect as a long one on a 1-hour cache.
- After the break: one bug fix that must follow the facts, then five recall questions.
- A hidden test scores the fix. Recall needs the right value; units, case and extra words are ignored.
- `/compact` and the handover prompt get the same instruction about what to keep.
- Pilot size: 2 tasks x 3 arms x 2 repeats = 12 runs, in a seeded random order.

## Measure

**Break cost** = everything spent from the before-break step onwards. Lower is better.

Claude Code does not log the `/compact` summary call in the transcript. So the cost comes from the total that each command reports. A run fails if that total goes down, or if `/compact` reports less than half the cost of reading its own context. The report warns when the transcript and the reported cost differ by over 15% in the other two arms.

## Decision numbers

| Result | Number |
|---|---|
| Pilot valid | At least 10 of 12 runs finish and are scored |
| An arm beats `resume` | Median break cost at least 20% lower, the share of fixes passed no lower, and mean recall no more than 1 of 5 lower |
| No clear difference | Anything else |

Four runs per arm is small. The pilot is exploratory: it can show a large effect and prove that the kit works. It cannot settle a close result.

## Limits

- **The test favours the two alternatives to `resume`.** The work after the break does not need the 12 files that were read before it. When you do need them again, a compacted or new session has to read them again. So a win here applies to coming back for a new piece of work, not to carrying on in the middle of one.
- A 5-minute cache write costs 1.25x the input price. A 1-hour write costs 2x, and that is what a subscription's main conversation uses. A real rebuild costs more than it does here.
- The test context is much smaller than a real long session. Savings should grow with context size, but that is a prediction, not a result.
- We did not find a doc that confirms `/compact` runs in scripted mode. The kit looks for the compaction marker in the transcript and marks the run invalid if it is missing.
- Claude Code can also compact an idle session by itself on the 1-hour cache. This test does not cover that.

## Safety

- The kit prints its plan and an estimate by default. It makes no calls without `--approved`.
- It stops before the next command once the total passes `--max-total-usd`. Spend is saved around every command. One that crashes or gives no readable reply counts as the full USD 2 limit per command.
- Claude gets only the Read, Edit and Write tools, in a temporary folder, with your own settings, hooks and plugins off (`--safe-mode`).
