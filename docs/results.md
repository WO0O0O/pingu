# Results so far

## Pause test: what is the cheapest way to come back?

Plan and decision numbers: [pause-test-plan.md](pause-test-plan.md), written before the runs. Run on 23 December 2026 with Claude Code 2.1.352 and `claude-sonnet-5-5`.

**Result: both alternatives beat resuming.** An arm had to cost at least 20% less, with no loss in fixes and at most 1 fact in 5 lost.

| Arm | Runs | Median break cost | Range | Against resume | Fixed | Mean recall |
|---|---|---|---|---|---|---|
| `resume` | 4 | $0.316 | $0.314 to $0.317 | | 4 of 4 | 5.0 of 5 |
| `compact` | 4 | $0.122 | $0.119 to $0.128 | 61% less | 4 of 4 | 5.0 of 5 |
| `handover` | 4 | $0.048 | $0.048 to $0.050 | 85% less | 4 of 4 | 5.0 of 5 |

Break cost is everything from the step before the break onwards: writing the summary or note, the fix, and the recall questions.

**Why:** the first turn after the break wrote about 109,000 tokens back to the cache with `resume` and 5,000 to 7,000 with `compact`. The `handover` session never grew past about 6,100 tokens. At $2.50 per million tokens, writing 109,000 tokens costs about $0.27. That leaves about $0.04 of the $0.316 for the fix and the questions.

**What this does not show:**

- **It suits the alternatives.** The fix did not need the 12 files that Claude had read before the break. If your next step needs them, a compacted or new session has to read them again. Reading all 12 cost about $0.31 in these runs. Adding that would bring `handover` to about $0.36 and `compact` to about $0.43, against $0.316 for `resume`. So if you need everything again, resuming is probably cheapest. This is an estimate, not a test.
- Every run fixed the bug and scored 5 of 5, so the test was too easy to show any loss of quality. Longer sessions with more to remember could lose facts.
- Two small tasks, one model, one size of session, four runs per arm.
- The break was simulated: a 330-second wait with the 5-minute cache, instead of over an hour with the 1-hour cache. The 1-hour cache costs more to write (2x the input price instead of 1.25x).

**Failed attempts:** one `compact` run failed when the computer went to sleep, and was run again. One `handover` run was cut off by a time limit before it finished, and was run again. No finished run was left out.

**Cost check:** the cost Claude Code reported matched the session files in every `resume` and `handover` run. For `compact`, the difference was the `/compact` call, which is not logged in the session file.

## Where one developer's usage went

Data: one developer's Claude Code sessions, 11 October to 23 December 2026. 25 sessions, about 21,000 model responses, heavy subagent use. Costs are list-price equivalents, not what a subscription was charged. The figures are a snapshot from 23 December 2026. Later runs the same day gave 21.1% and 21.7% (the README shows the last one), because work went on in open sessions.

## Test 0b: how much cost is re-caching?

Plan, definitions and decision numbers: [test-0b-plan.md](test-0b-plan.md), written before the split was run.

**Result: 21.2% of cost was spent caching context that had been cached before. That is over the 15% headline line.** Without the largest session it is 21.4%, so it does not rest on one session.

| Cause of the cache write | Share of total cost |
|---|---|
| New content | 18.9% |
| Re-cached: break of over an hour in the main conversation | 12.1% |
| Re-cached: gap of over 5 minutes inside a subagent | 5.1% |
| Re-cached: other (the cause is not in the transcript) | 2.5% |
| Re-cached: model switch | 1.6% |
| First turn of a session or subagent | 2.2% |
| First turn after a compaction | 0.9% |

The rest is cache reads (32.8%), output (23.9%) and fresh input (0.1%).

Reading that context from cache would have cost very little. The extra paid was 20.6% of total cost, 16.7% from breaks and gaps alone. Not all of it is avoidable: you do have to take breaks.

### How long were the pauses?

An extra look, not part of the plan. In the main conversation, which uses a 1-hour cache:

| Pause | Share of the re-caching cost |
|---|---|
| 1 to 4 hours | 39% |
| 4 to 12 hours | 42% |
| Over 12 hours | 19% |

### Would a 1-hour cache help subagents?

No, not on this data. This was an extra check, not part of the plan. Subagents use a 5-minute cache by default. A 1-hour cache would have avoided some rebuilds, but every write would cost more. Subagent write cost would have gone **up by about 40%**.

### Cross-check

`analyzer/recount_expired.py` shares no code with the main script and uses a stricter rule: the turn must read under 10% of the previous prompt from cache. It found 45.2 million tokens rebuilt after pauses. The main script found 50.9 million. Both make the same assumptions about conversations and cache lifetime, so this checks the code, not the method.

## Test 0: how much cost is compaction?

**Result: inconclusive.** The plan needed 20 long sessions and there were 14. Compaction came out at 1.3% to 5.1% of cost. The range is wide because Claude Code does not log the call that writes the summary, so its cost had to be estimated. The stop line was under 5% and the pass line was 10%.

## Limits

- One person, one machine. Your split may look very different.
- Token counts cannot tell old text from new. If a conversation shrinks and then fills with new text, some of that new text is counted as re-cached.
- The cause is inferred: the gap was longer than the cache lifetime. The transcript does not state a cause.
- Gaps are measured between logged responses, so turns close to the cache lifetime can land in the wrong group.
- The unlogged compaction summary calls are missing from the totals.
