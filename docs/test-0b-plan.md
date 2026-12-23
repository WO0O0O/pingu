# Test 0b: what are the other cache writes?

Written 2026-12-23, before the split was run on any real session. Do not change the numbers below after seeing data.

## Question

Test 0 found that cache writes outside compaction are the largest cost line. How much of that is new content, and how much is old context being cached a second time?

## Definitions

Turns are ordered by time inside one chain (the main conversation, or one subagent).

- **Previously cached** = the previous turn's cache reads plus its cache writes.
- **Re-cached tokens** = the smaller of (previously cached, this turn's reads plus writes), minus this turn's reads. Never below 0, never above this turn's writes.
- **New content** = this turn's writes minus re-cached tokens.
- **Start** = writes in the first turn of a chain. There is no earlier turn to compare with.
- **After compaction** = writes in the first turn after a compaction. Kept separate, as in Test 0.

Each re-cached turn gets one cause, checked in this order:

1. **Model switch:** the model differs from the previous turn.
2. **Expired:** the gap since the previous turn is longer than the cache lifetime last used in that chain (5 minutes or 1 hour).
3. **Other:** the cache should have been warm. The prefix changed for a reason the transcript does not show.

Cost uses each turn's own write price. **Avoidable premium** is that cost minus what a cache read would have cost.

## Decision numbers

Measure: write cost of re-cached tokens, all causes, as a share of total logged cost across all sessions.

| Result | Number | What we do |
|---|---|---|
| Headline | 15% or more | Re-caching leads the project |
| Middle | 5% to under 15% | One finding among several |
| Drop | Under 5% | Report it in one line and move on |

Also report the share without the largest session. If that changes the band, say the result rests on one session.

## Limits known in advance

- One user and one machine.
- The gap is measured between logged responses, not requests, so turns close to the cache lifetime can be put in the wrong cause.
- "Expired" is inferred from the gap. The transcript does not state a cause.
