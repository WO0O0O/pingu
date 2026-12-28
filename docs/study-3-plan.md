# Study 3: does `/compact` lose things in a bigger session, and does your message matter?

**Unfinished and stopped: one full block of three. [What we saw](study-3.md).** Written on 25 December 2026, before any real call. The number of summaries changed after the pilot: see [After the pilot](#after-the-pilot).

## Why

In [Study 2](study-2.md), sessions of about 105,000 tokens lost nothing we judged. A later count found every one of the 112 stated facts and file warnings we could check in every summary and note. When nothing is lost, no instruction can help. So this test has three times as much to remember.

## Questions

1. Does plain `/compact` start to lose things in a session of about 300,000 tokens?
2. Does the message after `/compact` change what is kept?

## The four messages

| Name | What we type |
|---|---|
| `plain` | `/compact` |
| `vague` | `/compact Retain all relevant context and important context.` |
| `short` | `/compact Include every rule and fact needed to carry on this work. Keep it short.` |
| `detailed` | `/compact Next I will work on the [module]. Keep every rule, limit, reason, dropped idea, current value and file warning about it, with exact numbers, names and codes. For the other modules keep one line each. Drop file contents, old values and anything already finished.` |

Only `detailed` says what comes next. That is the point: it is the one thing Claude cannot guess.

## The session

A made-up tool with 24 modules, in three parts of 12 files. We count 336 facts, 14 for each module: 8 the user said once, 3 that were changed later, and 3 warnings that appear only in a file. The files also hold 1,440 plain settings, which we do not count, because Study 2 showed that summaries drop them.

## Design

- **Blocks.** Each block builds one session and copies it for every message. Each message is used four times per block, in shuffled order, because the same message gives a different summary each time. Three blocks: 48 summaries, 12 for each message.
- **No breaks.** We are testing what is kept, not the price of a break. Nothing waits for a cache to expire, so the costs here are for compacting with a warm cache.
- **Main measure.** The share of the 336 facts whose exact value is in the summary. We report it for the next module (14 facts) and for all the others (322).
- **Check.** One copy per message is then asked 28 questions, 14 on the next module and 14 on others. So is one copy that was never compacted, as a control. Reported, but it does not decide the verdict.
- **Pilot.** One block that never counts.
- **Model.** Claude Sonnet 5.5, as before.

## Decision numbers

| Rule | Number |
|---|---|
| Valid | The control gets 80% or more of its questions right without opening files. The session reaches 250,000 tokens |
| Plain `/compact` loses things | It keeps under 95% of the 336 facts |
| A message makes a difference | It is at least 10 points above plain in all three blocks, or at least 10 below in all three. Checked for everything, and for the next module |
| Stop after the pilot | `plain`, `vague` and `short` all keep 95% or more. Then more blocks cannot rank them. `detailed` is left out of this rule, because it tells Claude to drop most of the other modules. We report one session as a hint and stop |

## What we expect

Plain, `vague` and `short` come out alike. `detailed` keeps the next module better and the others much worse. We are unsure whether plain drops below 95%.

## Cost

An estimate from Study 2's prices: about $2.75 a block at list price, of which about $1.20 builds the session. The pilot had a limit of $3.50 and cost $2.04. Pilot and three blocks together have a hard stop at $11.

## After the pilot

Written on 28 December 2026, before block 1. The pilot was one session of 301,000 tokens, with two summaries for each message. It does not count.

| Message | Facts kept, each time | File warnings |
|---|---|---|
| `plain` | 336, 336 | All kept, both times |
| `vague` | 336, 264 | All kept once, all lost once |
| `short` | 264, 264 | All lost, both times |
| `detailed` | 267, 152 | Only those of the next module kept |

The control got all 28 questions right. The stop rule did not apply, so the study goes on.

**What we changed.** Except for `detailed`, a summary kept all 72 file warnings or none of them. So each summary says about as much as one coin toss, and two per message is too few. We now make four per message in each block, and also report how many summaries kept every warning. The messages, the facts, the questions and the decision numbers are the same.

**What we now expect.** Plain keeps nearly everything. `short` loses the file warnings, perhaps because of "Keep it short". `vague` is somewhere between. This is not what we wrote above.

## Why it stopped

Added on 28 December 2026, after block 1 and part of block 2. The cache ran out during each block, so the later summaries cost about eight times more, and the budget ended in block 2. The total was $11.59, which is $0.59 over the hard stop. The unfinished block does not count. [Details](study-3.md#what-went-wrong).

The kit now sends a small message to refresh the cache (later replaced, see below), stops if a summary was made with a cold cache, and does not start a call or a block that might not fit in the budget. A pilot and three blocks fit in $13 (our own total is higher: see [Going on](#going-on)). We have tested these changes only against the stand-in for Claude. The decision numbers are the same.

## Going on

Written before the next call was made. We had seen the pilot, block 1 and part of block 2. The developer approved up to $7 more, for blocks 2 and 3, so our total may reach $18.59. Block 2 is run again from the start, as the kit does with any unfinished block, and its first, partial data do not count. The messages, the facts, the order and the decision numbers are the same. If a summary is made with a cold cache, the run stops.

## Why we stopped for good

Added on 28 December 2026. The message meant to refresh the cache did not keep it alive for the summaries. The new guard stopped block 2 after one cold summary, at a total of $14.35. At about $3.20 a block, that left enough for one more, and the plan needs two. So there is no verdict, and we did not spend the rest. We also found that Claude had recognised our files as filler and often left out the file warnings' numbers, perhaps for that reason, so more blocks of the same kind might not have answered the question. The kit now uses the 1-hour cache, which costs more to write. A pilot and three blocks should fit in $14.50. This is tested only against the stand-in for Claude. [Details](study-3.md#what-went-wrong).

## Limits known in advance

- An exact value in the summary does not prove that the summary ties it to the right module. The questions are the check on that.
- `detailed` is told the right module. If you guess wrong about what comes next, it should do worse than plain. The "others" column shows by how much.
- We test one detailed message, one vague one and one short one, not every wording.
- Automatic compaction is not tested. [Claude Code's documentation](https://code.claude.com/docs/en/context-window) says it works the same way.
- Three made-up sessions, one model. The facts are packed more tightly than in most real work.
- One compaction only. Sessions that are compacted several times may lose more.

## Run it

```
python3 bench/message_bench.py                                        # print the plan, no calls
python3 bench/message_bench.py --pilot --approved --max-total-usd 4.7   # the pilot
python3 bench/message_bench.py --approved --max-total-usd 14.5          # the counted blocks
```
