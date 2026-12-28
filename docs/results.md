# Results so far

This is the full record, run by run. For the short version with charts and ranges, read [the study](study.md).

**Newest first:** [Study 3](study-3.md) was stopped unfinished. It suggests that naming the next job after `/compact` protects that job, and that asking for a short summary drops more. [Study 2](study-2.md) compared six ways to handle a break. Every way of preparing cost about a third of resuming, `/compact` was cheapest, and nothing we judged was lost. The tests below came earlier.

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

- **It suits the alternatives.** The fix did not need the 12 files that Claude had read before the break. If your next step needs them, a compacted or new session has to read them again. Reading all 12 cost about $0.31 in these runs. Adding that would bring `handover` to about $0.36 and `compact` to about $0.43, against $0.316 for `resume`. So if you need everything again, resuming is probably cheapest. That was our estimate before we tested it: see the files test below.
- Every run fixed the bug and scored 5 of 5, so the test was too easy to show any loss of quality. Longer sessions with more to remember could lose facts.
- Two small tasks, one model, one size of session, four runs per arm.
- **Fresh sessions were unusually small.** In the kit a new session starts at about 6,000 tokens. With plugins, connectors and long instruction files, real ones start larger: a median of about 51,000 tokens for the developer below. Loading 45,000 more would add about $0.11 and cut the note's saving from 85% to about 50%. In a bigger session the gap widens again: see the estimate for real breaks below.
- The break was simulated: a 330-second wait with the 5-minute cache, instead of over an hour with the 1-hour cache. The 1-hour cache costs more to write (2x the input price instead of 1.25x).

**Failed attempts:** one `compact` run failed when the computer went to sleep, and was run again. One `handover` run was cut off by a time limit before it finished, and was run again. No finished run was left out.

**Cost check:** the cost Claude Code reported matched the session files in every `resume` and `handover` run. For `compact`, the difference was the `/compact` call, which is not logged in the session file.

## Files test: what if you need the old files after the break?

Plan and decision numbers: [files-test-plan.md](files-test-plan.md). We pushed it on 23 December 2026, about a minute after the first run started and before any run had finished. Same kit, model, session size and simulated break.

**Result: with 3 of the 12 old files, a handover note still wins (three runs). With all 12, resuming wins.**

| Task | Arm | Runs | Median break cost | Range | Against resume | Verdict by the plan |
|---|---|---|---|---|---|---|
| Needs 3 files | `resume` | 2 | $0.329 | $0.326 to $0.331 | | |
| | `compact` | 2 | $0.211 | $0.206 to $0.216 | 36% less | None: not a fair test |
| | `handover` | 3 | $0.164 | $0.149 to $0.181 | 50% less | Beats resume |
| Needs all 12 | `resume` | 2 | $0.336 | $0.334 to $0.338 | | |
| | `compact` | 2 | $0.397 | $0.342 to $0.453 | 18% more | No clear win |
| | `handover` | 2 | $0.405 | $0.391 to $0.419 | 21% more | Resume wins |

All 13 finished runs filled in the table correctly and scored 5 of 5 on recall.

**Why `compact` has no verdict with 3 files.** The plan says that if a note or summary already held more than a quarter of the needed values, the files were not really needed. In both runs the summary happened to hold 1 of the 3. Claude still read all 3 files again, but the rule is the rule.

**Where is the crossover?** A straight line between the two `handover` results meets `resume` at about 9 of the 12 files. That is a rough guess from five runs, not a measurement.

**What this does not show:**

- Two or three runs per arm. With 3 files, the note in one of the three `handover` runs already held 1 of the 3 values. That is within our limit on average (11%), but not in that run. Without it the note is 48% cheaper. `resume wins` with 12 files is just past the 20% line.
- Claude had no search tool, so it had to read whole files. With search, going back to a few files should cost less.
- With all 12 files, some notes and summaries still held a few of the values: 1 and 3 of 12 for `handover`, 0 and 5 for `compact`. The averages are under the limit (17% and 21%), but one `compact` run was over it at 5 of 12. That run read only 8 files again and was the cheaper one ($0.342 against $0.453). So the alternatives look slightly better here than they should.
- `resume` answered from memory without reading any file again. Longer sessions may not manage that.

**Extra runs and runs that did not finish:** the twelfth planned run and one extra `handover` run with 3 files were added on 24 December, under a rule we added after seeing the first results. The extra run was cut off by a time limit once and repeated. That used the budget for the second planned extra run, so it never started. On 23 December, four attempts failed with a command error and were run again. No finished run was left out.

## Idle check: does Claude Code's own fix catch your breaks?

Definitions: [idle-check-plan.md](idle-check-plan.md). A rough count had been seen before they were written, so this is a count, not a test with a pass mark. Data: one developer, 14 October to 24 December 2026, VS Code on a Mac.

**Result: idle compaction caught 7 of 28 long breaks from sessions of 200,000 tokens or more (25%).** Those breaks come from 7 sessions, so the range is 6% to 45% when whole sessions are resampled.

**Corrected on 24 December 2026.** We first published 7 of 38. Ten of those breaks were from before the feature reached VS Code, in version 2.1.314. A bug that could skip it was fixed in 2.1.332. Since that fix it caught 4 of 22 (18%, range 0% to 27%).

| What happened | Breaks |
|---|---|
| Caught: the conversation was already summarised on return | 7 |
| Compacted by hand after the first hour | 6 |
| Missed: no compaction | 15 |

After all 15 missed breaks, the next message loaded about 90% or more of the conversation again. Those reloads were 3.4% of all cost.

**Checks we made to break it:**

- A review found two ways the first count (10 of 71) was unfair to Claude Code: breaks ended by a script, and gaps where a subagent or a long command was still running. Both are left out here.
- Claude Code shows a notice when it uses a summary written while you were away. Counting those notices, with separate code, gives the same 7 breaks.
- It does not rest on one session. The two busiest had 3 of 12 and 1 of 6 caught.
- It did not go away with updates: December alone was 3 of 18.
- **Corrected on 28 December 2026.** We wrote here that sleep does not explain the latest misses, because the Mac was awake 54 minutes into all 6 that we could check. That was wrong. It was not fully awake in 2 of the 6.

**Sleep, checked again.** Idle compaction [needs the computer to stay awake](https://code.claude.com/docs/en/settings-reference#idlecompaction) until it runs. `pingu --idle` now [checks this](idle-check-plan.md#did-the-mac-sleep) on a Mac. On 28 December the power log covered 18 long breaks that were not compacted by hand, most of them after the snapshot above:

| In the 54 minutes after the last sign of work | Caught | Missed |
|---|---|---|
| The Mac slept | 0 | 7 |
| It stayed awake | 5 | 6 |

So sleep goes with about half of these misses, and something else is behind the rest. This is one computer and a few sessions, and we did not control when it slept.

**What this does not show:** why they were missed. The session may have been closed or dropped by the app, or refused near a usage limit. This developer also uses a larger auto-compact window than the default, and we do not know if that matters. None of it is visible in the session files.

Two public bug reports, both open, describe low rates in the desktop app: [104 of 615 caught](https://github.com/anthropics/claude-code/issues/108789), and [0 of 166 for another user](https://github.com/anthropics/claude-code/issues/105877). The first traces about half of its misses to the app closing idle sessions when memory runs low.

**You cannot rerun this exactly.** Claude Code deletes session files after 30 days without use, by default, and it did so while we were working on this. The count here is a snapshot from 24 December 2026.

Our break tests used sessions of about 110,000 tokens. Idle compaction starts at 200,000 by default, so it could not have helped there.

## Real breaks: do you need the old files when you come back?

Plan and decision numbers: [real-breaks-plan.md](real-breaks-plan.md), written before looking. Data: 123 breaks in 16 sessions from the same developer, up to 03:48 UTC on 24 December 2026. A first look the day before, with files that have since been deleted, had 134 breaks and gave 60%.

**Result: after 63% of breaks, a quarter of the old files or fewer were needed again. That is over the 50% line, so by our plan the note is the right default.** [Study 2](study-2.md) later found `/compact` slightly cheaper, so read "note" here as "compact or leave a note".

| Old files needed again | Breaks | Share |
|---|---|---|
| None (in 12 of these there were no old files) | 46 | 37% |
| Up to a quarter | 32 | 26% |
| More than a quarter, under three quarters | 35 | 28% |
| Three quarters or more | 10 | 8% |

"Needed" is the wide count: the file's name appears anywhere in what Claude wrote or ran afterwards. Counting only files that were opened again, 96% of breaks needed a quarter or fewer. Files read only through shell commands are not counted as old files.

**Where it gets weaker.** The longer you work after a break, the more old files come up. After breaks followed by 50 steps or more, only 42% needed a quarter or fewer (38 breaks). That is below our 50% line, so for a long push on the same work the answer is "it depends".

Because breaks in one session are alike, the 63% is uncertain: 49% to 75% when whole sessions are resampled. The low end is just under our 50% line.

Other cuts, added after the first look: 59% without the busiest session, 58% if every session counts once, 55% for breaks with at least 4 old files and 10 steps after.

**Estimated saving.** Leaving a note before every one of these breaks would have cost about 73% less than reloading. This is arithmetic, not a test. It includes the real size of a fresh session for this developer (a median of about 51,000 tokens) and reading the needed files again. It assumes the note was written before the cache expired. Some of these breaks ended when a script resumed the session, and some may be gaps where a long command was running.

## Where one developer's usage went

Data: one developer's Claude Code sessions, 11 October to 23 December 2026. 25 sessions, about 21,000 model responses, heavy subagent use. Costs are list-price equivalents, not what a subscription was charged. The figures are a snapshot from 23 December 2026. Later runs the same day gave 21.1% and 21.7%, because work went on in open sessions. By the cut-off for [the study](study.md), 24 December, it was 24.0%, after Claude Code had deleted older sessions.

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
