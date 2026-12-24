# Real breaks: do you need the old files when you come back?

Written 2026-12-23, before looking at this in any real session. Do not change the decision numbers below after seeing data. **Run on 23 and 24 December: see [results.md](results.md).**

## Why

The two break tests say what to do in each case. A handover note wins when the next work needs few of the old files. Resuming wins when it needs all of them. They do not say which case real breaks are. This looks at past sessions to find out. It makes no Claude calls.

## Definitions

- **Break:** a turn in the main conversation that had to cache old context again because the gap was longer than the cache lifetime. Same rule as [Test 0b](test-0b-plan.md). Breaks with under 20,000 re-cached tokens are left out, because they cost little either way.
- **Old files:** files that Claude read, edited or wrote in that conversation before the break, since the last compaction. Breaks with no old files are counted as needing none.
- **After the break:** from that turn until the next break, the next compaction or the end of the session.
- **Needed again, narrow:** Claude opened or changed the file again.
- **Needed again, wide:** the file's name appears anywhere in what Claude wrote or ran. This is the figure we judge by. It counts too many (two files can share a name), so it leans against the handover note.

## Decision numbers

Share of breaks where the wide count is a quarter of the old files or fewer:

| Result | Number |
|---|---|
| The note is the right default | 50% or more |
| It depends, so ask yourself each time | 25% to under 50% |
| Resuming is the right default | Under 25% |
| Too few breaks to say | Fewer than 20 breaks |

## Estimated saving

For each break, the cost of loading the context again is compared with an estimate for a note: reading the context once from the warm cache, 1,000 tokens of output, a typical new session start, and reading the needed files again. This is reported as an estimate and decides nothing.

## Limits known in advance

- One developer. The rule that fits them may not fit you.
- Claude can use what it read earlier without naming the file. Then even the wide count is too low.
- The note only works if you write it before the cache expires. Nobody plans every break.
- File names are compared on your machine. Only counts and shares are printed.
