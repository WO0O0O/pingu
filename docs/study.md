# Coming back to a long Claude Code session: what it costs and what helps

Study 1. Data cut-off: 24 December 2026, 03:48 UTC. Next: [Study 2](study-2.md), which replaces the advice here on what to do before a break.

## Summary

- **Question.** What is the cheapest way to leave a long session for longer than its cache lasts, and carry on afterwards without losing anything?
- **Method.** Two observational studies of one developer's sessions, one controlled test with 25 runs, and one simulation.
- **Findings.** Claude Code's own fix caught 7 of 28 long breaks. After 63% of breaks, a quarter of the old files or fewer came up again. In the test, a handover note cost 85% less than resuming when no old files were needed, 50% less when 3 of 12 were, and 21% more when all 12 were.
- **Limits.** One developer, one test model, small numbers, and tasks too easy to show a loss of quality. So we can say what was cheap here. We cannot yet say what is best.

## 1. Terms

**Break.** More than one hour between two responses in the main conversation, so the cache has expired. The two observational studies add their own conditions: see [the idle check](idle-check-plan.md) and [real breaks](real-breaks-plan.md).

**Resume.** Reopen the same session and type. The next message loads the whole conversation again at the cache write price.

**`/compact` first.** Before leaving, while the cache is warm, Claude Code replaces the conversation with a summary. You carry on in the same session. We gave it this instruction: *"Include every rule and fact needed to carry on this work. Keep it short."*

**Idle compaction.** The same thing done by Claude Code itself after about 54 minutes idle, for contexts of 200,000 tokens or more.

**Handover note.** In this study it means exactly these four steps:

1. Before leaving, in the old session and while its cache is warm, the user sends: *"Write HANDOVER.md for a colleague who has not seen this conversation. Include every rule and fact needed to carry on this work. Keep it short."*
2. Claude writes the file. The user does not edit it.
3. After the break, the user starts a **new** session. It has no link to the old one.
4. The first message begins *"Read HANDOVER.md first."* and then gives the next task.

What it is not: a `/compact` summary (which stays in the same session), `CLAUDE.md` or memory (which load in every session), or a note written after the break (by then the expensive reload has already happened).

**What the notes looked like.** The 11 scored handover runs produced notes of 125 to 298 words, with a median of 172. Every one listed the project rules and the work so far. Most added advice for the next step. None recorded decisions with reasons, or things that had been tried and dropped, because our test conversations had none. A shortened real example, about a made-up project:

```
# Handover
## Project rules
- Discounts are capped at 35 percent. Above the cap, raise ValueError with code E-4417.
- Money is whole pence and always rounds down.
- The reviewer is Marlow. The staging port is 8462.
## Work so far
- Read service_01.py to service_12.py in full. No files were changed.
- None of the 12 files has discount or rounding logic, so these rules are not implemented yet.
## Next
- Any new discount or money code must follow the rules above.
```

## 2. How big is the problem?

<picture><source media="(prefers-color-scheme: dark)" srcset="../assets/charts/usage-dark.svg"><img src="../assets/charts/usage-light.svg" width="100%" alt="24% of usage was context loaded a second time: 20.6% after a break, 2.2% with no visible cause, 1.2% after switching model."></picture>

**Method.** Token counts in the session files, priced at list price. A cache write counts as "loaded again" when the same amount of context had been cached by the previous turn. [Rules](test-0b-plan.md).

**Result.** 24% of cost was context loaded a second time: 15.2% after breaks of over an hour in the main conversation, 5.4% after gaps of over 5 minutes inside subagents, which use a shorter cache, and 3.4% for other reasons. This developer runs very long sessions and many subagents, so it may be high.

## 3. Does the built-in fix catch it?

<picture><source media="(prefers-color-scheme: dark)" srcset="../assets/charts/idle-dark.svg"><img src="../assets/charts/idle-light.svg" width="100%" alt="Of 28 long breaks, 7 were caught in time, 6 compacted by hand and 15 missed."></picture>

**Method.** Every break of over an hour from a session of 200,000 tokens or more, with no work still running and no script on either side. [Rules](idle-check-plan.md).

**Result.** 7 of 28, or 25%. The 28 breaks come from only 7 sessions, so the range is wide: **6% to 45%** (95%, resampling whole sessions). With so few sessions, the true uncertainty is probably wider. A bug that could skip it was [fixed in 2.1.332](https://code.claude.com/docs/en/changelog). Since then it caught 4 of 22. All 15 missed breaks were followed by a reload of about 90% or more of the context. We cannot see why they were missed, though [sleep goes with some later ones](results.md#idle-check-does-claude-codes-own-fix-catch-your-breaks).

## 4. Did this developer need the old files?

<picture><source media="(prefers-color-scheme: dark)" srcset="../assets/charts/breaks-dark.svg"><img src="../assets/charts/breaks-light.svg" width="100%" alt="123 breaks by share of old files needed again: none 46, 1 to 25% 32, 26 to 50% 26, 51 to 75% 9, 76 to 100% 10."></picture>

**Method.** For each break, the files Claude used before it, and the share whose names came up again after it. [Rules and decision numbers](real-breaks-plan.md), written first.

**Result.** After 78 of 123 breaks (63%), it was a quarter or fewer. Range: **49% to 75%**. Our line for "the note is the right default" was 50%, so the result passes, but the low end of the range does not.

The split below was chosen after a first look at the data.

| Work after the break | A quarter of the files or fewer | Range |
|---|---|---|
| Under 50 steps | 62 of 85 (73%) | 57% to 82% |
| 50 steps or more | 16 of 38 (42%) | 32% to 65% |

## 5. What does each option cost?

<picture><source media="(prefers-color-scheme: dark)" srcset="../assets/charts/cost-dark.svg"><img src="../assets/charts/cost-light.svg" width="100%" alt="Dot plot of 25 runs. Medians for resume, compact and note: 0.32, 0.12 and 0.05 dollars with no old files needed; 0.33, 0.21 and 0.16 with 3 of 12; 0.34, 0.40 and 0.40 with all 12."></picture>

**Method.** Each run built a real session of about 110,000 tokens (12 files read, five facts told), took a simulated break, then did a small coding task and answered five questions about the facts. The break was a 5-minute cache and a wait of 330 seconds. Model: Claude Sonnet 5.5. Order: shuffled, except two of the three note runs with 3 files, which we added after seeing the first results. Decision numbers: [set before the runs](pause-test-plan.md), then [again for the files test](files-test-plan.md).

| Next work needs | `/compact` against resume | Note against resume | Verdict by our rules |
|---|---|---|---|
| None of the 12 files | 61% less | 85% less | Both beat resuming |
| 3 of the 12 | 36% less | 50% less | The note wins. No verdict on `/compact`: its summary already held answers |
| All 12 | 18% more | 21% more | Resuming beats the note |

All 25 finished runs passed the task and recalled all five facts. That means the test was **too easy to compare quality**, not that quality is equal.

With 2 to 4 runs per option we do not give statistical ranges. The chart shows every run instead.

## 6. A fourth option: keep the cache warm

A small message sent before the hour is up resets the cache timer. Reading cached context costs a fraction of loading it again: in our breaks, a median reload cost about as much as 37 such messages. [Several](https://github.com/ARahim3/cachebeat) [tools](https://github.com/paulbkim-dev/claude-code-cache-warmer) already do this. We found no controlled test of it in Claude Code.

<picture><source media="(prefers-color-scheme: dark)" srcset="../assets/charts/warm-dark.svg"><img src="../assets/charts/warm-light.svg" width="100%" alt="Simulated cost of 123 breaks if kept warm, as a share of reloading: 4 hours 64%, 8 hours 43%, 12 hours 33%, 24 hours 33%. A note is estimated at 27%."></picture>

**Method.** Arithmetic on the same 123 breaks: one message every 55 minutes, 50 tokens of output each, stopping after a set number of hours. **This is a simulation.** It assumes every message arrives in time, which needs an open session and a computer that is awake. It leaves out sessions you never return to, which would still use up messages until the limit, and any message sent just before you return. The note estimate also leaves out notes for sessions you never reopen. We chose 12 hours after seeing this curve, so it is a best case.

**Result.** Keeping warm for up to 12 hours would have cost 33% of what reloading cost. A note before every break is estimated at 27%. The costs are close, and keeping warm loses no context. So it may be the better choice, but it was untested here. [Study 2](study-2.md) tried it in a short simulated break. It also uses your plan's allowance while you are away.

## 7. What we can and cannot say

| Claim | Status |
|---|---|
| Resuming after the cache expires is expensive in long sessions | Well supported, here and elsewhere |
| Idle compaction misses many breaks | Supported for one developer. [Two](https://github.com/anthropics/claude-code/issues/108789) [bug reports](https://github.com/anthropics/claude-code/issues/105877) agree |
| A note is cheaper than resuming when few old files are needed | Supported in a small test on one model |
| A note is as good as resuming | **Not shown.** [Study 2](study-2.md) found no loss on what we judged, but was still too easy. Both notes and summaries lose plain settings read in files |
| The best wording for a note | **Unknown.** Two did equally well in Study 2 |
| Keeping the cache warm beats a note | About the same cost for 4 hours in Study 2, and it kept everything we asked about. Dearer for longer. Not tested over real hours |

## 8. Threats to validity

- **One person.** Sections 2 to 4 describe one developer's habits, on macOS, mostly in VS Code, with a larger auto-compact window than the default.
- **Missing history.** Claude Code deletes session files after 30 days without use. Older breaks survive only in sessions still in use, so the sample is not random.
- **File names stand in for need.** Claude can use what it read without naming the file, and can name a file it does not need.
- **Fresh sessions were small in the test**, at about 6,000 tokens. At this developer's real size, about 51,000, the 85% saving would be about 50%.
- **A short cache stood in for a long one.** The 1-hour cache costs more to write, so real reloads cost more than in our test.
- **Checks after the fact.** The idle check was defined after a rough first count and corrected twice. The second time, we had been counting breaks from before the feature reached VS Code: 7 of 38 became 7 of 28. All of this is recorded in its plan.
- **`/compact` may look too dear here.** It cost about $0.10 to run in our test, right after files had been read. In a later pilot, after a message that read no files, it cost $0.04 to $0.05. That could close much of its gap to the note. In [Study 2](study-2.md) it did: `/compact` came out cheaper.
- **Conflicting evidence.** [Another test](https://dev.to/rulestack/claude-codes-compact-cost-006-at-136k-tokens-with-a-warm-cache-9x-that-cold-and-clear-sent-85f) found a note dearer than `/compact`, by about a third at 136,000 tokens. Its notes took two requests to write and its fresh sessions started at about 15,000 tokens. It did not test resuming a session.

## 9. Repeat it

```
python3 analyzer/study.py --until 2026-12-24T03:48:00     # sections 2, 3, 4 and 6, on your own sessions
python3 bench/pause_bench.py --suite light                # section 5, first row: prints the plan and cost
python3 bench/pause_bench.py --suite files                # section 5, other rows
python3 analyzer/track.py                                 # keep a log of your breaks before the files are deleted
```

Every run, failure and change of plan is in [results.md](results.md).
