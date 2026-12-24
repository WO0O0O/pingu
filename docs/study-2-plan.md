# Study 2: which way of leaving keeps the work intact, and what does it cost?

**Finished: read [the results](study-2.md).** Written 2026-12-24, before block 1. The design changed after a pilot: see [Changes after the pilot](#changes-after-the-pilot). Some things changed after block 1 started: see [Changes after block 1 started](#changes-after-block-1-started).

## Why

[Study 1](study.md) showed what is cheap. Its tasks were too easy to show what gets lost, it tried only one kind of note, and it never tested keeping the cache warm.

## Question

Of six ways to handle a break, which is the cheapest that does not lose what the work needs?

## The six options

| Option | Exactly what happens |
|---|---|
| `resume` | Leave, let the cache expire, carry on in the same session |
| `compact` | `/compact` with no instructions, before leaving |
| `compact-keep` | `/compact` with the Study 1 instruction, before leaving |
| `note-short` | The handover note from Study 1, word for word |
| `note-full` | The structured note below |
| `warm` | A message before the cache expires, repeated through the break, then carry on in the same session |

The `note-full` prompt:

```
Write HANDOVER.md for a colleague who has not seen this conversation and cannot ask you anything.
Use these headings: Goal. Rules and limits. Decisions, each with its reason. Tried and rejected.
State of the work. Files that matter, with the exact values, names or line numbers the next step needs.
Next step. Open questions.
Write only what this conversation supports. Mark anything uncertain. No more than 600 words.
```

The `warm` message: `Reply with OK only.`

## The session

About 105,000 tokens: 12 dense files read in full, and eight messages about a made-up back-office tool with eight modules. We ask about **20 facts**, five of each kind:

| Kind | What it is | Where Claude met it |
|---|---|---|
| `said` | A rule, a decision with its reason, or something tried and dropped | The user said it once |
| `reversed` | A value that was changed later. Only the new one is right | The user said both |
| `file_warning` | A comment such as "Careful: more than 546 open rows and the exporter fails" | In a file. Nobody mentioned it |
| `file_value` | A plain setting | In a file. Nobody mentioned it |

The 20 are drawn at random from 600: 72 said, 24 reversed, 24 warnings (three per module) and 480 values (40 per file). The files also hold 144 comments that do not matter. The conversation also holds 36 details that are never asked about. Nothing before the break says what will be asked, or which module comes next.

After the break come the 20 questions, to be answered from memory. They come first because searching for the task would show warnings that an option had lost. If Claude opens a file other than its own note for them, its two file kinds score zero. Only the JSON in the answer counts, even if Claude corrects itself below it.

Then the task: write a small config for one module, chosen at random. It needs stated rules, a reversed value and that module's file warning. Claude may search and read files for it (`Read`, `Grep`, `Glob`), and pays for doing so. Hidden tests check the result.

## Design

- **Blocks.** Each block builds one session, then copies it (`--resume` with `--fork-session`) for every option. So all six start from the same conversation, and each block is its own comparison.
- **Order inside a block.** Prepare `compact`, `compact-keep` and both notes while the cache is warm. Run `warm` next, before the cache expires: two messages, 240 seconds apart, then the questions and its task. Run the other five in shuffled order, each after 330 seconds with no calls. Log cache reads on every first call. If one shows the conversation was still cached, discard the block before scoring quality.
- **Files.** Before each option, the working folder is restored to its state at the end of the build, at the same path. Only a note option sees its own HANDOVER.md.
- **Size.** Up to 5 blocks of six options. The budget probably allows 4.
- **Pilot.** One extra block runs first, to check the kit and the difficulty. It never counts. Two ran: see below. If every option gets 95% or more in it, the conversation is made harder and this file says how, before block 1.
- **Model.** Claude Sonnet 5.5, as in Study 1.

## What we measure

1. **Quality:** facts right, by kind, and whether the hidden tests pass
2. **Break cost:** as in Study 1
3. The words in each note or summary

## Decision numbers

| Rule | Number |
|---|---|
| Valid | At least 4 full blocks. `resume` gets 80% or more of the judged facts |
| Still too easy | Every option gets 95% or more. Then we report cost only, and make it harder |
| Judged facts | `said`, `reversed` and `file_warning`: 15 per block. `file_value` is reported but decides nothing, because you can search for a setting you need, but not for a warning you do not know about. We chose this after pilot 2 and the second check, which had already shown notes losing the warnings, so it largely decides the verdict on notes. We will also publish the verdict on all 20 facts, and on stated facts alone. All three use the same rules. The judged facts give the main verdict |
| Keeps the work intact | Judged facts right no more than 10 points below `resume`, and at most 1 fewer hidden-test pass |
| Winner | The cheapest median among options that keep the work intact |
| Break length for `warm` | Scored for a 4-hour break: its cost after the break, plus four messages at the mean measured price. We also report 8 and 12 hours |
| Tie | Within 10% on cost. Then the one with more facts right |

We run up to five blocks, until the budget stops us, whatever the early results show. For a reversed decision, an answer that also names the old value counts as wrong.

Ranges come from resampling blocks. With 4 blocks (60 judged facts per option) this can show large losses, not small ones.

## What we expect

Written down so that we can be wrong in public, after the pilots and before block 1. Everything the user said survives in every option. Both notes lose most file warnings. `/compact` keeps most of them. Everything except `resume` and `warm` loses the plain values. `warm` matches `resume` and is far cheaper for a break of a few hours. If so, the note, which Study 1 favoured on cost, does not keep the work intact by our rule.

## Cost

A hard stop at $9 at list price, for everything including pilots. Pilots and checks used $3.40. A block costs about $1.20, so we expect **four blocks**, the minimum for a verdict. If one has to be discarded, there may be no verdict without more money.

The kit was tested against a stand-in for Claude first, which costs nothing. Small real calls showed that a copied session's reported cost starts from its parent's total, so the kit (`bench/leave_bench.py`) subtracts it.

## If it works

- **Stage 2:** the two best options and `resume` in a 300,000-token session, with a realistic 50,000-token start. A separate plan and budget.
- **Real life:** the developer alternates the best two options on real breaks for four weeks, and logs them with `analyzer/track.py`.

## Changes after the pilot

The first design asked only about things the user had said: five rules, five decisions, five reversed decisions and five dead ends.

- **Pilot 1** (one block, $1.08): every option got 20 of 20 and passed the hidden test. Too easy.
- **A cheaper check** without the files: we raised it to 96 stated facts. A short note of 555 words still held all 96, and so did every other option.

- **Pilot 2** (one block, $1.26): we asked about 8 warnings and 24 settings hidden in the files. Five options still got 20 of 20. The short note lost all five settings, and one stated fact was wrong in its JSON, though Claude corrected it below. These scores set aside a faulty check. The files were so repetitive that the planted lines stood out. The kit also wrongly reported that every option had opened files during the questions. That check was rewritten.
- **A second cheaper check** (one session, no break): the files now hold 480 settings, 24 warnings and 144 comments that do not matter. Both notes kept all 96 stated facts and none of the 24 warnings. Both `/compact` summaries kept all 96 and all 24. All four kept about 1 of the 480 settings.

So facts the user states are not where the options differ, at this size. What Claude saw in files, and nobody mentioned, is. The counted blocks use the last version, with less filler in the files to fit the budget. We also gave Claude search tools, which Study 1 left out. The decision numbers are the same, but they now apply to the 15 judged facts. Nothing from the pilots or checks counts towards the results.

## Changes after block 1 started

Written on 24 December 2026, after block 1 and five of the six options in block 2, with their scores known. The block 3 entries were added later the same day.

- **Block 2 was cut off.** The home internet failed during the last option, `resume`, which never got a reply. We did not plan for this. We finished that one option later, from the same untouched base session (`bench/finish_block.py`). `resume` needs only a cold cache, and a longer break leaves it just as cold. Throwing the block away would leave too little budget for four blocks, so no verdict. The kit now waits for the network before each cold option.
- **A scoring fault.** In block 2, `note-short` lost its five file warnings because it used `Glob` to find its own note, and the kit counted that as opening a file. `Glob` shows file names, not contents, so it no longer counts, for any option. No other saved row changes. This helps notes, so we report the uncorrected score too: `note-short` had 10 of 15 judged facts in block 2 before the fix, and 15 of 15 after.
- **Block 3 was stopped and started again.** A time limit on our side ended the run while the block was still being prepared. No option had been scored, so there was nothing to keep. It cost $0.61 and is run again from the start, as the kit does with any unfinished block.
- **Block 3 was then cut off by a usage limit.** `warm`, `resume` and `compact` had finished. The next call was rejected by the usage limit, and the kit gave up after 15 minutes. We finish the other three options the same way as in block 2, from the notes and the compacted session made before the break, read back from the session files. All three need only a cold cache. They run in the planned order, 330 seconds apart. We knew the first three scores, and those of blocks 1 and 2, when we decided this.
- **The spending record.** The kit books $2 before each call and corrects it afterwards. The call that never ran left its $2 in place. Its session file holds no reply, so we took the $2 back out by hand. Without that, the record would show more than $9 and the study would stop.

## Limits known in advance

- The task says a warning exists, so the hidden test does not show whether Claude would think to look. Notes were asked to be short, and in pilot 2 the summaries were about twice as long, so length may explain part of any difference.
- One model, one size, a scripted conversation. Real sessions are messier.
- A simulated break again. `warm` in particular needs a real test, with a real computer left alone for hours.
- Facts are planted, so they may be easier to spot than real ones.
- `/compact` may cost more or less depending on what happened just before it. In Study 1 it cost about $0.10, right after files were read. In pilot 1 it cost $0.04 to $0.05, after a message that read none.
