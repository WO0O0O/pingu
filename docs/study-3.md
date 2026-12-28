# Study 3: in a bigger session, does `/compact` lose things, and does your message matter?

**Unfinished, and we have stopped. Read it as a hint, not a result.** Run on 25 and 28 December 2026. [The plan](study-3-plan.md) needs three full sessions. We have one. Two attempts at the second stopped part way, and there was one pilot, which was never meant to count. By our own rules there is no verdict.

## What we saw

Sessions of about 300,000 tokens, holding 336 facts. We compacted copies of them with four different messages and searched each of the 46 summaries for every fact.

| Message | Summaries | Kept **every** file warning | Kept every stated fact | Kept everything about the **next** job |
|---|---|---|---|---|
| `/compact` | 10 | 5 | 10 | 5 |
| `/compact Retain all relevant context and important context.` | 13 | 2 | 12 | 3 |
| `/compact Include every rule and fact needed to carry on this work. Keep it short.` | 12 | **0** | 10 | **0** |
| `/compact Next I will work on the [module]. Keep every rule… For the other modules keep one line each.` | 11 | 0 | 5 | **11** |

This table pools all four sessions: the pilot, the full one and the two unfinished ones, which had the same content. We decided to pool them after seeing the data. The uncompacted copy answered all 28 questions correctly every time.

- **Plain `/compact` kept everything the user had stated**, in all 10 summaries.
- **It did not always keep warnings that appeared only in files.** In 5 of 10 plain summaries, all or nearly all of the 72 were gone.
- **Those warnings were noticed, but their numbers were left out.** 28 of the 35 summaries made without naming a next job left out most or all of the warnings. All 28 mention them, and all 28 describe our files as filler, generated or generic. Many add that the warnings are "only comments". They are right: we generated those files, and they do not contain the modules. The 7 that kept every warning describe the files the same way, so this may be part of the reason, but it does not explain the difference. Either way, this part of the test partly measures what Claude thinks is worth keeping in a made-up project. Real warnings in real code may survive better.
- **Our message ending "Keep it short" did worst.** We cannot say which part of it is to blame. It is the instruction we used in Studies 1 and 2. None of its 12 summaries kept a single file warning, and 2 also dropped facts the user had stated.
- **Asking for "all important context" did not help.**
- **Naming the next job worked for that job.** All 11 kept all 14 facts about it, warnings included. The price is the rest: they kept 69 to 253 of the 322 facts about other modules.

**Sessions, not summaries, are the real unit here**, and they differed a lot. Plain summaries that kept every warning, by session: 2 of 2, 3 of 4, 0 of 2 and 0 of 2. The last two sessions had the same content, so whether plain `/compact` keeps the warnings may depend mostly on the conversation.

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
3. **If something in a file matters, say so in the chat**, or put it in `CLAUDE.md`. Otherwise Claude decides whether it is worth keeping.

## What went wrong

- **The cache ran out during the test, three times.** All the summaries in a session read the same cached conversation. We assumed that each read would keep the 5-minute cache alive. It did not seem to: summaries started more than about five minutes after the session was built cost about $0.65 instead of $0.08. This also shows the price of compacting too late: **about eight times more with a cold cache.**
- **Our first fix did not work.** We sent an ordinary message to refresh the cache. That message read the conversation from the cache, but a summary two minutes later still found it expired. We do not know why, because Claude Code does not log the summary request. The kit now uses the 1-hour cache instead. **We have not tested that with real calls.**
- **We went over our first limit.** The hard stop was $11 and the total reached $11.59. The kit checked the budget before each call, but not whether the next call would fit. It now does, and it stops after one summary made with a cold cache. In the next run that guard worked.
- **The total was $14.35.** We then stopped, with $4.24 of the approved money unspent. At about $3.20 a session it would have paid for one more, and we needed two.
- **The facts are not affected.** A cold cache changes the price, not what Claude reads.

## Limits

- **Our files looked fake, and Claude noticed.** See above. It is the biggest fault in this test. We found it only when a reviewer read the summaries instead of the counts. A better test would hide the warnings in real code.
- We changed the session size and the amount to remember together, so we cannot say that size is the reason for any difference from Study 2.
- One model (Claude Sonnet 5.5), made-up work, facts packed tightly.
- The value being in the summary does not prove that it is tied to the right module.
- One wording for each kind of message. Other short or detailed wordings may do better.
- We do not know how often plain `/compact` loses the warnings. 5 of 10, from four sessions, fits a wide range.

**To run it yourself:** `python3 bench/message_bench.py` prints the plan. Adding `--approved --max-total-usd 14.5` makes the real calls. We expect about $3.20 a session on Sonnet 5.5. A run on another model would be just as useful.
