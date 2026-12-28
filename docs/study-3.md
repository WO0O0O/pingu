# Study 3: in a bigger session, does `/compact` lose things, and does your message matter?

**Unfinished. Read it as a hint, not a result.** Run on 25 and 28 December 2026. [The plan](study-3-plan.md) needs three full sessions. We have one. A second stopped part way when the budget ran out, and there was one pilot, which was never meant to count. By our own rules there is no verdict.

## What we saw

Sessions of about 300,000 tokens, holding 336 facts. We compacted copies of them with four different messages and searched each summary for every fact.

| Message | Summaries | Kept **every** file warning | Kept every stated fact | Kept everything about the **next** job |
|---|---|---|---|---|
| `/compact` | 8 | 5 | 8 | 5 |
| `/compact Retain all relevant context and important context.` | 10 | 2 | 9 | 3 |
| `/compact Include every rule and fact needed to carry on this work. Keep it short.` | 9 | **0** | 7 | **0** |
| `/compact Next I will work on the [module]. Keep every rule… For the other modules keep one line each.` | 9 | 0 | 3 | **9** |

This table pools the pilot, the full session and the unfinished one. We decided to pool them after seeing the data. The uncompacted copy answered all 28 questions correctly in all three sessions.

- **At this size, `/compact` can lose things.** In 3 of 8 plain summaries, all or nearly all of the 72 warnings that appeared only in files were gone. In Study 2, at 105,000 tokens, no summary lost any.
- **What you say survives better than what Claude reads.** All 8 plain summaries kept everything the user had stated.
- **Our message ending "Keep it short" did worst.** We cannot say which part of it is to blame. It is the instruction we used in Studies 1 and 2. None of its 9 summaries kept a single file warning, and 2 also dropped facts the user had stated.
- **Asking for "all important context" did not help.**
- **Naming the next job worked for that job.** All 9 kept all 14 facts about it, warnings included. The price is the rest: they kept 69 to 253 of the 322 facts about other modules.

Sessions, not summaries, are the real unit here, and there are only three. They also differed: plain kept every warning in both pilot summaries, in 3 of 4 in the first session, and in neither of 2 in the second.

## The counted session on its own

| Message | Facts kept, four summaries | File warnings kept, of 72 |
|---|---|---|
| plain | 336, 336, 336, 264 | 72, 72, 72, 0 |
| vague | 336, 288, 264, 264 | 72, 24, 0, 0 |
| short | 264, 264, 264, 264 | 0, 0, 0, 0 |
| detailed | 267, 267, 221, 129 | 3, 3, 3, 3 |

Plain kept 94.6% of the facts on average, just under our 95% line for "nothing much lost". One summary made the difference.

## What to do, for now

1. **Type nothing rather than that short message.** Plain `/compact` kept at least as much in every session.
2. **If you know the next job, name it** and ask for every rule, value and warning about it. Expect the rest to shrink.
3. **In a very big session, put warnings and limits that matter in a file**, such as `CLAUDE.md`, or say them in the chat.

## What went wrong

- **The cache ran out during the test.** All the summaries in a session read the same cached conversation. We assumed each read would keep the 5-minute cache alive. It did not seem to: summaries started more than about five minutes after the last ordinary message cost about $0.65 instead of $0.08. Two sessions used up the money for three. This also shows the price of compacting too late: **about eight times more with a cold cache.**
- **We went over our limit.** The hard stop was $11 and the total is $11.59. The kit checked the budget before each call, but not whether the next call would fit. It now does, it refreshes the cache, and it stops if a summary was made with a cold cache.
- **The facts are not affected.** A cold cache changes the price, not what Claude reads.

## Limits

- One model (Claude Sonnet 5.5), made-up work, facts packed tightly.
- The value being in the summary does not prove that it is tied to the right module.
- One wording for each kind of message. Other short or detailed wordings may do better.
- We do not know how often plain `/compact` loses the warnings. 5 of 8, from three sessions, fits a wide range.

**To run it yourself:** `python3 bench/message_bench.py` prints the plan. Adding `--approved --max-total-usd 13` makes the real calls, about $2.85 a session on Sonnet 5.5. Our own copy has used its budget, so it refuses to go on until we raise the limit. A run on another model would be just as useful.
