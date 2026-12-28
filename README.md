<p align="center">
  <img src="assets/logo.svg" width="128" alt="pingu logo: a penguin whose face is a terminal prompt">
</p>

<h1 align="center">pingu</h1>

<p align="center"><strong>Claude Code has a safety net for your breaks. See how often it works.</strong></p>

<p align="center">
  <a href="https://github.com/WO0O0O/pingu/actions/workflows/tests.yml"><img src="https://github.com/WO0O0O/pingu/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
  <img src="https://img.shields.io/badge/python-3.11%2B-5CC8FF" alt="Python 3.11 or later">
  <img src="https://img.shields.io/badge/dependencies-0-5CC8FF" alt="No dependencies">
  <a href="LICENSE"><img src="https://img.shields.io/badge/licence-MIT-5CC8FF" alt="MIT licence"></a>
</p>

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/charts/idle-dark.svg"><img src="assets/charts/idle-light.svg" width="100%" alt="Of 28 long breaks, 7 were caught in time, 6 compacted by hand and 15 missed."></picture>

Claude Code keeps your conversation in a cache, which makes each turn cheap. On a subscription the cache lasts an hour by default. Come back later than that and your next message loads the whole conversation again at the full write price.

Since October 2026, Claude Code tries to prevent this. It [compacts big sessions](https://claude.com/changelog/claude-code-idle-compaction) that you leave idle, just before the cache runs out. For one developer, it caught **7 of 28** long breaks from sessions of 200,000 tokens or more. Users in [two](https://github.com/anthropics/claude-code/issues/108789) open [bug reports](https://github.com/anthropics/claude-code/issues/105877) count low rates too.

## Check yours

With [uv](https://docs.astral.sh/uv/) installed, there is nothing to clone:

```
uvx --from git+https://github.com/WO0O0O/pingu pingu --idle
```

Or with plain Python 3.11 or later:

```
git clone https://github.com/WO0O0O/pingu.git
cd pingu
python3 pingu.py --idle
```

With `uvx`, `pingu` below is short for the full command above.

| Command | What it tells you |
|---|---|
| `pingu --idle` | How many long breaks the safety net caught. On a Mac, also whether it slept too soon, for about the last week |
| `pingu --breaks` | How many of the old files you needed after each break |
| `pingu` | Where your usage went, and how much was context loaded twice |

**It stays on your machine.** pingu reads the session files Claude Code already keeps, and for `--idle` on a Mac, the system's power log, where it uses only the times the Mac slept and woke. It changes nothing and makes no network calls. It never prints prompts, code, file paths or project names. What it prints is counts and percentages, so it is safe to share. Add `--json` for every number, including dollar amounts.

## What to do before you leave

**Run `/compact` before a long break.** One command, about a third of the price of coming back cold. The exception: if you will need nearly all the old files again, just resume.

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/charts/leave-dark.svg"><img src="assets/charts/leave-light.svg" width="100%" alt="Dot plot, four sessions per option. Median cost: resume 0.30 dollars, structured note 0.11, short note 0.10, keep warm for 4 hours 0.10, compact 0.09, compact with an instruction 0.09. Only resume and keep warm still knew the plain settings."></picture>

We built four long sessions, copied each one six times, and left each copy in a different way. Then we asked Claude 20 questions from memory and gave it a job to do.

| Before you go | Against just resuming | What Claude forgot |
|---|---|---|
| `/compact` | **69% to 71% cheaper** | Plain settings it had read in files |
| Handover note, then a new session | 64% to 66% cheaper | The same |
| Keep the cache warm with small messages | 66% cheaper for 4 hours, 37% for 12 | Nothing we asked about |

Every option kept every rule, decision and warning we asked about, and passed the coding task. So the test was still too easy to say which is *best*, only which is cheapest. If you need an exact value from a file afterwards, let Claude open the file again.

**What we mean by a handover note.** A file Claude writes for you *before* you leave. After the break you open a **new** session that starts by reading it. It is handy when someone else takes over, or when you want to read and correct what is carried across:

```
Write HANDOVER.md for a colleague who has not seen this conversation.
Include every rule and fact needed to carry on this work. Keep it short.
```

Then, in the new session: `Read HANDOVER.md first.` We tested notes at about 105,000 tokens, not in bigger sessions.

[Study 2 in full](docs/study-2.md).

**With plain `/compact`, what you said survived. What Claude only read sometimes did not.** We started a third study at 300,000 tokens and stopped before it was finished, so take this as a hint: four sessions, one of them a pilot, pooled afterwards. All 10 plain `/compact` summaries kept every fact we had stated. Warnings that were only in files survived in 5 of 10. With our short instruction from Study 2, it was 0 of 12. Claude had noticed those warnings and left their numbers out, perhaps partly because our test files looked fake. So type nothing after `/compact`, or name the next job: then everything about that job survived in 11 of 11, and much of the rest did not. [What we saw](docs/study-3.md).

<details>
<summary><b>Didn't you say a note was cheapest?</b></summary>

<p align="center">
  <img src="assets/hero.svg" width="100%" alt="Three penguins pull ice blocks sized by cost. Resume: $0.32. Compact first: $0.12. Handover note: $0.05.">
</p>

Yes, in our first test, and the penguins still show it. Those conversations held only five rules, so the notes were tiny. With real decisions to carry, notes got longer and `/compact` came out slightly ahead. The first test also showed when *not* to bother: if you will need nearly all the old files again, just resume.

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/charts/cost-dark.svg"><img src="assets/charts/cost-light.svg" width="100%" alt="Dot plot of 25 runs. Medians for resume, compact and note: 0.32, 0.12 and 0.05 dollars with no old files needed; 0.33, 0.21 and 0.16 with 3 of 12; 0.34, 0.40 and 0.40 with all 12."></picture>

</details>

On an API key the cache lasts 5 minutes by default and the safety net does not run, so a slow kettle is enough.

## Which case are you?

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/charts/breaks-dark.svg"><img src="assets/charts/breaks-light.svg" width="100%" alt="123 breaks by share of old files needed again: none 46, 1 to 25% 32, 26 to 50% 26, 51 to 75% 9, 76 to 100% 10."></picture>

We checked 123 real breaks. After 63% of them, a quarter of the old files or fewer came up again, so compacting or leaving a note is a sensible default. It is weaker if you are coming back for a long push on the same work: there it was only 42%.

<details>
<summary><b>How far can you trust this?</b></summary>

It is small, and we would rather you knew how small.

- The 28 and 123 breaks come from **one developer**, on a Mac, mostly in VS Code, and from few sessions. Resampling whole sessions gives rough ranges of 6% to 45% for the catch rate and 49% to 75% for the 63%. The true uncertainty is probably wider. Your rate may be very different. That is why there is a command.
- pingu can see that a break was missed, not why. On a Mac it can say whether the computer slept first, for about the last week. The session may have been closed, near a usage limit, or using changed settings. A bug that could skip it was fixed in version 2.1.332. Since then it caught 4 of 22. Our developer uses a larger auto-compact window than the default. The computer also has to stay awake, and ours was not fully awake for some of them. [We first said sleep was not the reason](docs/results.md).
- We first published 7 of 38. Ten of those breaks were from before the feature reached VS Code, so that was unfair to Claude Code.
- Claude Code deletes session files after 30 days without use, by default. So pingu mostly sees your last month, and nobody can rerun our exact count.
- 25 finished runs in Study 1 and 24 in Study 2, all on Claude Sonnet 5.5, in sessions of about 105,000 to 110,000 tokens. Costs are medians at list price.
- Plugins, connectors and long instruction files make a new session bigger, so a handover note saves less if you have a lot installed.
- We simulated the break: a 5-minute cache and a wait of five and a half minutes.
- The tasks were easy. In both studies nothing we judged was lost, so we cannot say which option loses quality first.
- Claude had no search tool in Study 1. With search, going back to a few files should be cheaper than we measured.
- We fixed the rules for winning before we saw any results, and we publish what did not fit. In Study 1, with 3 old files, `/compact` came out 36% cheaper than resuming, but its summaries already held one of the three answers, so by our own rule it gets no verdict.

[Study 1](docs/study.md) and [Study 2](docs/study-2.md), with methods and ranges. [Every run and failure](docs/results.md).

</details>

## Where the usage went

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/charts/usage-dark.svg"><img src="assets/charts/usage-light.svg" width="100%" alt="24% of usage was context loaded a second time: 20.6% after a break, 2.2% with no visible cause, 1.2% after switching model."></picture>

The same developer's usage, up to 24 December 2026, from plain `pingu`. "After a break" includes short gaps inside subagents, which use a 5-minute cache.

## What is in here

| Path | What it does |
|---|---|
| `pingu.py` | The three commands above |
| [`analyzer/`](analyzer/) | The code behind it, and separate scripts that check it |
| [`bench/`](bench/) | The break tests. They make real Claude calls, only when you add `--approved`, and send only their own made-up files. About $6 to $15 each at list price |
| [`docs/`](docs/) | [Study 1](docs/study.md), [Study 2](docs/study-2.md), [Study 3 so far](docs/study-3.md), every result, and the plan for each test |

## Other tools

- [ccusage](https://github.com/ccusage/ccusage) shows how much you used, by day and session.
- [ccmeter](https://github.com/vnmoorthy/ccmeter) is a fuller dashboard. It also spots cache rebuilds after idle time and estimates their cost.
- Claude Code's own `/usage` shows the likely cause of your last cache miss.
- Many plugins write handover notes for you. pingu does not. It measures whether you need one.

pingu counts what your breaks cost and whether the safety net caught them, then tests what to do about it.

## Prove us wrong

Run `pingu --idle` and [share your number](https://github.com/WO0O0O/pingu/issues/new?template=my-numbers.md), good or bad. Or run the break test on another model, a bigger session or a nastier task. A result that disagrees with ours is the most useful thing you can send. Start with [CONTRIBUTING.md](CONTRIBUTING.md) or a [starter task](docs/starter-tasks.md).

## Licence

MIT. The fonts in `assets/fonts` are under the SIL Open Font License. pingu is an independent project, not affiliated with or endorsed by Anthropic or the owners of the Pingu TV series. Our penguin is a different penguin.
