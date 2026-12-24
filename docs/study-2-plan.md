# Study 2: which way of leaving keeps the work intact, and what does it cost?

Written 2026-12-24, before any run. **Not run yet.** Do not change the decision numbers after seeing data.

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

About 110,000 tokens: the 12 files from Study 1, plus a scripted conversation that plants **20 facts**, five of each kind:

1. **Rules** stated once
2. **Decisions** with a reason
3. **Reversed decisions**, where only the later one is right
4. **Dead ends**: things tried that did not work

The conversation also holds 36 details we never ask about (an owner, a flag and an alert level for each file), so a short note has to choose what to keep.

The task after the break needs some of each. It is checked by hidden tests. Then 20 questions, one per fact, are scored by a script.

## Design

- **Blocks.** Each block builds one session, then copies it (`--resume` with `--fork-session`) for every option. So all six start from the same conversation, and each block is its own comparison.
- **Order inside a block.** Prepare `compact`, `compact-keep` and both notes while the cache is warm. Run `warm` next, before the cache expires: two messages, 240 seconds apart, then its task. Run the other five in shuffled order, each after 330 seconds with no calls. Log cache reads on every first call. If one shows the conversation was still cached, discard the block before scoring quality.
- **Files.** Before each option, the working folder is restored to its state at the end of the build, at the same path. Only a note option sees its own HANDOVER.md.
- **Size.** 5 blocks, 30 option runs.
- **Pilot.** One extra block runs first, to check the kit and the difficulty. It never counts. If every option gets 95% or more in it, the conversation is made harder and this file says how, before block 1.
- **Model.** Claude Sonnet 5.5, as in Study 1.

## What we measure

1. **Quality:** facts right out of 20, by kind, and whether the hidden tests pass
2. **Break cost:** as in Study 1
3. The words in each note or summary

## Decision numbers

| Rule | Number |
|---|---|
| Valid | At least 4 full blocks. `resume` gets 80% or more of the facts |
| Still too easy | Every option gets 95% or more. Then we report cost only, and make it harder |
| Keeps the work intact | Facts right no more than 10 points below `resume`, and at most 1 fewer hidden-test pass |
| Winner | The cheapest median among options that keep the work intact |
| Break length for `warm` | Scored for a 4-hour break: its cost after the break, plus four messages at the mean measured price. We also report 8 and 12 hours |
| Tie | Within 10% on cost. Then the one with more facts right |

We run all five blocks unless the budget stops us, whatever the early results show. For a reversed decision, an answer that also names the old value counts as wrong.

Ranges come from resampling blocks. With 5 blocks (100 facts per option) this can show large losses, not small ones.

## What we expect

Written down so that we can be wrong in public. `note-full` keeps more reversed decisions and dead ends than `note-short`, for a little more money. `warm` matches `resume` on facts at a fraction of its cost, and wins overall for breaks of a few hours. `compact` loses the most.

## Cost

About $1.50 a block at list price, so **about $7.50**, with a hard stop at $9. The pilot comes out of the same $9, so we may finish only four blocks. If one is also discarded, we may have too few for a verdict. The kit is built and tested against a stand-in for Claude first, which costs nothing. Small real calls showed that a copied session's reported cost starts from its parent's total, so the kit (`bench/leave_bench.py`) subtracts it.

## If it works

- **Stage 2:** the two best options and `resume` in a 300,000-token session, with a realistic 50,000-token start. A separate plan and budget.
- **Real life:** the developer alternates the best two options on real breaks for four weeks, and logs them with `analyzer/track.py`.

## Limits known in advance

- One model, one size, a scripted conversation. Real sessions are messier.
- A simulated break again. `warm` in particular needs a real test, with a real computer left alone for hours.
- Facts are planted, so they may be easier to spot than real ones.
