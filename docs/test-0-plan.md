# Test 0: how much cost does compaction cause?

Decision numbers were set before any data was read.

| Number | Pass | Stop |
|---|---|---|
| 1. Cache writes in the turn after a compaction, plus the summary call, as a share of total session cost | 10% or more | Under 5% |
| 2. Tool results as a share of the context at the end of the session (estimate) | 30% or more | Under 15% |
| 3. Long sessions that hit auto-compaction at least once | 30% or more | Under 10% |

- A long session has 50 or more turns in the main conversation. At least 20 are needed. With fewer, stop and say so.
- Pass needs number 1 and at least one other number to pass.
- Stop if number 1 is under 5%, whatever the others say.

## Decided after seeing the transcripts

- The summary call is not logged, so it is estimated twice: once as if the cache was cold, once as if it was warm. If the two fall in different bands, number 1 is unresolved.
- The plan did not say how to turn characters into tokens for number 2, or whether to use the median or the pooled figure. All four versions are reported.

Run it with `python3 analyzer/compaction_analyzer.py --root ~/.claude/projects --out ./local-results`. Result: [results.md](results.md).
