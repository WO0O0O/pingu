# Study 2: which way of leaving keeps the work intact, and what does it cost?

Written 2026-12-24. **No counted block has run yet.** The design changed after a pilot: see [Changes after the pilot](#changes-after-the-pilot). Do not change anything below after block 1 starts.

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

About 115,000 tokens: 12 files read in full, and eight messages about a made-up back-office tool with eight modules. We ask about **20 facts**, five of each kind:

| Kind | What it is | Where Claude met it |
|---|---|---|
| `said` | A rule, a decision with its reason, or something tried and dropped | The user said it once |
| `reversed` | A value that was changed later. Only the new one is right | The user said both |
| `file_warning` | A comment such as "never pass more than 546 open rows to the exporter" | In a file. Nobody mentioned it |
| `file_value` | A plain setting | In a file. Nobody mentioned it |

The 20 are drawn at random from 128: 72 said, 24 reversed, 8 warnings and 24 values. The conversation also holds 36 details that are never asked about. Nothing before the break says what will be asked, or which module comes next.

After the break, the task is to write a small config for one module, chosen at random. It needs stated rules, a reversed value and that module's file warning. Claude may search and read files for it (`Read`, `Grep`, `Glob`), and pays for doing so. Hidden tests check the result. Then come the 20 questions, to be answered from memory. If Claude opens a file for them anyway, its two file kinds score zero.

## Design

- **Blocks.** Each block builds one session, then copies it (`--resume` with `--fork-session`) for every option. So all six start from the same conversation, and each block is its own comparison.
- **Order inside a block.** Prepare `compact`, `compact-keep` and both notes while the cache is warm. Run `warm` next, before the cache expires: two messages, 240 seconds apart, then its task. Run the other five in shuffled order, each after 330 seconds with no calls. Log cache reads on every first call. If one shows the conversation was still cached, discard the block before scoring quality.
- **Files.** Before each option, the working folder is restored to its state at the end of the build, at the same path. Only a note option sees its own HANDOVER.md.
- **Size.** 5 blocks, 30 option runs.
- **Pilot.** One extra block runs first, to check the kit and the difficulty. It never counts. If every option gets 95% or more in it, the conversation is made harder and this file says how, before block 1.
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
| Judged facts | `said`, `reversed` and `file_warning`: 15 per block. `file_value` is reported but decides nothing, because it can be looked up again |
| Keeps the work intact | Judged facts right no more than 10 points below `resume`, and at most 1 fewer hidden-test pass |
| Winner | The cheapest median among options that keep the work intact |
| Break length for `warm` | Scored for a 4-hour break: its cost after the break, plus four messages at the mean measured price. We also report 8 and 12 hours |
| Tie | Within 10% on cost. Then the one with more facts right |

We run all five blocks unless the budget stops us, whatever the early results show. For a reversed decision, an answer that also names the old value counts as wrong.

Ranges come from resampling blocks. With 5 blocks (75 judged facts per option) this can show large losses, not small ones.

## What we expect

Written down so that we can be wrong in public. Everything the user said survives in every option. `file_warning` is where they differ: `note-full` keeps more of them than `note-short`, and `/compact` is in between. Nearly all `file_value` facts are lost by notes and by `/compact`. `warm` matches `resume` on facts at a fraction of its cost, and wins overall for breaks of a few hours.

## Cost

About $1.50 a block at list price, so **about $7.50**, with a hard stop at $9. The pilot comes out of the same $9, so we may finish only four blocks. If one is also discarded, we may have too few for a verdict. The kit is built and tested against a stand-in for Claude first, which costs nothing. Small real calls showed that a copied session's reported cost starts from its parent's total, so the kit (`bench/leave_bench.py`) subtracts it.

## If it works

- **Stage 2:** the two best options and `resume` in a 300,000-token session, with a realistic 50,000-token start. A separate plan and budget.
- **Real life:** the developer alternates the best two options on real breaks for four weeks, and logs them with `analyzer/track.py`.

## Changes after the pilot

The first design asked only about things the user had said: five rules, five decisions, five reversed decisions and five dead ends.

- **Pilot 1** (one block, $1.08): every option got 20 of 20 and passed the hidden test. Too easy.
- **A cheaper check** without the files: we raised it to 96 stated facts. A short note of 555 words still held all 96, and so did every other option.

So facts the user states are not where the options differ, at this size. We now also ask about things Claude saw in files that nobody mentioned. We also gave Claude search tools, which Study 1 left out. The decision numbers are the same, but they now apply to the 15 judged facts. Neither pilot counts towards the results.

## Limits known in advance

- One model, one size, a scripted conversation. Real sessions are messier.
- A simulated break again. `warm` in particular needs a real test, with a real computer left alone for hours.
- Facts are planted, so they may be easier to spot than real ones.
- `/compact` may cost more or less depending on what happened just before it. In Study 1 it cost about $0.10, right after files were read. In pilot 1 it cost $0.04 to $0.05, after a message that read none.
