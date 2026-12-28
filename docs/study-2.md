# Study 2: does anything get lost, and what does it cost?

Run on 24 December 2026. Rules and predictions: [the plan](study-2-plan.md), written before the first counted block. It also lists what changed along the way.

## Summary

- **Question.** Of six ways to handle a break, which is the cheapest that does not lose what the work needs?
- **Method.** Four sessions of about 105,000 tokens. Each was copied six times, once for each option, so all six started from the same conversation. After the break: 20 questions from memory, then a small coding task.
- **Cost.** Every way of preparing cost 64% to 71% less than just resuming, counting a 4-hour break for keeping the cache warm. `/compact` was the cheapest: $0.09, against $0.10 to $0.11 for a note and $0.30 for resuming.
- **Quality.** All six options kept everything we judged: 60 of 60 facts each. By our own rule that means the test was **still too easy to rank them on quality**, so this is a result about cost only.
- **What was lost.** Only plain settings that Claude had read in files and nobody had mentioned. Resuming and keeping the cache warm kept all 20 we asked about. The summaries and notes kept none.

<picture><source media="(prefers-color-scheme: dark)" srcset="../assets/charts/leave-dark.svg"><img src="../assets/charts/leave-light.svg" width="100%" alt="Dot plot, four sessions per option. Median cost: resume 0.30 dollars, structured note 0.11, short note 0.10, keep warm for 4 hours 0.10, compact 0.09, compact with an instruction 0.09. Only resume and keep warm still knew the plain settings."></picture>

## Results

| Option | Median cost | Range | Against resuming | Judged facts | Settings from files | Hidden test |
|---|---|---|---|---|---|---|
| `resume` | $0.302 | $0.299 to $0.303 | | 60 of 60 | 20 of 20 | 4 of 4 |
| `compact` | $0.093 | $0.088 to $0.101 | 69% less | 60 of 60 | 0 of 20 | 4 of 4 |
| `compact-keep` | $0.086 | $0.082 to $0.093 | 71% less | 60 of 60 | 0 of 20 | 4 of 4 |
| `note-short` | $0.104 | $0.096 to $0.110 | 66% less | 60 of 60 | 0 of 20 | 4 of 4 |
| `note-full` | $0.109 | $0.105 to $0.118 | 64% less | 60 of 60 | 0 of 20 | 4 of 4 |
| `warm`, 4-hour break | $0.102 | $0.099 to $0.103 | 66% less | 60 of 60 | 20 of 20 | 4 of 4 |

Judged facts are the 15 per block that decide the verdict: things the user said, decisions that were changed later, and warnings in files. In all four sessions, both kinds of `/compact` cost less than both notes.

**`warm` gets dearer with time.** It would cost $0.10 for 4 hours, $0.15 for 8 and $0.19 for 12. We sent two messages in each session and worked out the rest.

### The verdicts by our rules

| Facts used | Verdict |
|---|---|
| The 15 judged facts (the main one) | Still too easy. Cost only |
| All 20 facts | `warm`. Only it and `resume` keep the work intact |
| Only what the user said | Still too easy. Cost only |

### What changed our mind

| We expected | What happened |
|---|---|
| Everything the user said survives | Yes |
| Both notes lose most file warnings | **No.** They kept every one we asked about |
| `/compact` keeps most of the warnings | Yes, every one we asked about |
| Only `resume` and `warm` keep the plain settings | Yes |
| `warm` matches `resume` and is far cheaper for a few hours | Yes |

The notes surprised us because of one session we ran before the study. There, both notes left out all 24 file warnings, while both summaries kept all 24. In the counted sessions the notes held all 24 every time. We searched each note for them afterwards. So a note *can* drop what nobody said aloud. We saw it once in an uncounted session with fuller files, and not in these four. We never saw a `/compact` summary drop a warning.

### An extra look: 112 facts, not only the ones we asked about

Added on 25 December 2026, after the results, so it is not part of the plan. We asked about 20 facts in each session, but the summaries and notes are saved, so we searched them for more: 112 stated facts and file warnings per session.

**All 112 were in every one of the 16 summaries and notes.** They held 0 to 3 of the 480 plain settings. The shortest had 767 words.

So for these 112 facts, the instruction after `/compact` had nothing to improve. This checks that the exact value is there, not that it is tied to the right module. We left out eight small worker counts, which could match by chance. We also did not count retry counts, how long files are kept, or the owner, flag and alert level of each file. To repeat it on your own saved results: `python3 bench/message_bench.py --recount`.

## What to do

1. **Before a long break, run `/compact`.** The exception: if you will need nearly all the old files again, just resume (Study 1). `/compact` was the cheapest here, it is one command, and it dropped nothing we judged. At this size, adding an instruction made little difference. In our next test, the instruction we used here kept less than plain `/compact`, so type nothing instead: see [Study 3](study-3.md), which is unfinished.
2. **A handover note is fine too.** It costs slightly more. It suits a new piece of work, someone else picking it up, or a record you can read and correct.
3. **Need exact values from files afterwards?** Let Claude open the files again, or keep the session warm if you will be back within a few hours.
4. **Whatever you choose, choose before you go.** Preparing costs a third of coming back cold.

This replaces the advice in Study 1, where the note was clearly cheapest: $0.05 against $0.12. Its conversations held only five rules, so its notes were tiny. With real decisions to carry, notes ran to 767 to 952 words, and `/compact` cost less to run than it had in Study 1.

## How far to trust it

- **Four sessions, one model** (Claude Sonnet 5.5), made-up work, simulated breaks. A loss that happens once in ten sessions could easily be missed.
- **"60 of 60" is not proof of equal quality.** The 60 come from only four sessions.
- **The structured notes ran over their limit.** We asked for no more than 600 words and got 767 to 952. Shorter ones might cost less, or lose more.
- **The questions came straight after the break.** We did not test hours of further work from a summary.
- **Costs are for sessions of about 105,000 tokens** with few tools installed. A new session with many plugins starts larger, which makes a note dearer.
- **`warm` was not tested over real hours** with a real computer left alone.
- **We fixed a scoring fault after seeing scores.** In block 2 the short note lost five points because Claude searched for its own note by name, and the kit counted that as opening a file. Without the fix the short note has 55 of 60, the test no longer counts as too easy, and the verdict on judged facts is `compact-keep`. So the cheapest option is the same either way.
- **Two of the four blocks were interrupted** and finished later: one option in block 2 after the internet failed, and three in block 3 after a usage limit. All needed only a cold cache, and their costs match the other blocks. A third interruption, before anything was scored, meant starting block 3 again.
- **We learned the first scores before finishing.** The rules, questions and order did not change after block 1, apart from the scoring fix above.

Everything, pilots included, cost $8.54 at list price, against a limit of $9.

## Repeat it

```
python3 bench/leave_bench.py                                  # print the plan, no calls
python3 bench/leave_bench.py --approved --max-total-usd 9     # run it, block by block
python3 bench/leave_bench.py --report                         # score the saved results
```

## What next

A bigger session of about 300,000 tokens, with three times as much to remember, and four different messages after `/compact`: [Study 3, unfinished](study-3.md). Long work after the break, and more than one compaction, come later.
