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

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/charts/idle-dark.svg"><img src="assets/charts/idle-light.svg" width="100%" alt="Of 38 long breaks, 7 were caught in time, 7 compacted by hand and 24 missed."></picture>

Claude Code keeps your conversation in a cache, which makes each turn cheap. On a subscription the cache lasts an hour by default. Come back later than that and your next message loads the whole conversation again at the full write price.

Since October 2026, Claude Code tries to prevent this. It [compacts big sessions](https://claude.com/changelog/claude-code-idle-compaction) that you leave idle, just before the cache runs out. For one developer, it caught **7 of 38** long breaks from sessions of 200,000 tokens or more. Users in [two](https://github.com/anthropics/claude-code/issues/108789) open [bug reports](https://github.com/anthropics/claude-code/issues/105877) count low rates too.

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
| `pingu --idle` | How many long breaks the safety net caught |
| `pingu --breaks` | How many of the old files you needed after each break |
| `pingu` | Where your usage went, and how much was context loaded twice |

**It stays on your machine.** pingu reads the session files Claude Code already keeps, changes nothing and makes no network calls. It never prints prompts, code, file paths or project names. What it prints is counts and percentages, so it is safe to share. Add `--json` for every number, including dollar amounts.

## What to do before you leave

We took 25 very short breaks, on purpose, and counted the money.

<p align="center">
  <img src="assets/hero.svg" width="100%" alt="Three penguins pull ice blocks sized by cost. Resume: $0.32. Compact first: $0.12. Handover note: $0.05.">
</p>

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/charts/cost-dark.svg"><img src="assets/charts/cost-light.svg" width="100%" alt="Dot plot of 25 runs. Medians for resume, compact and note: 0.32, 0.12 and 0.05 dollars with no old files needed; 0.33, 0.21 and 0.16 with 3 of 12; 0.34, 0.40 and 0.40 with all 12."></picture>

| When you come back, you will need | Do this | Against resuming |
|---|---|---|
| None of the old files: a new piece of work | Handover note, new session | **85% cheaper** (4 runs) |
| A few of them (3 of 12) | Handover note, new session | **50% cheaper** (3 runs) |
| All of them | **Just resume** | The note cost 21% more (2 runs) |

`/compact` before you leave is the middle option: 61% cheaper than resuming for a new piece of work, but still more than twice the price of the note.

Every finished run got the work right and remembered all five facts we had told it.

**Expect less than 85% if you have a lot installed.** Our test sessions start at about 6,000 tokens. Plugins, connectors and long instruction files make a real one bigger. At 51,000 tokens, which is typical for our developer, the saving in this test would be about 50%.

**What we mean by a handover note.** A file Claude writes for you *before* you leave, while the conversation is still cached. After the break you open a **new** session that starts by reading it. It is not a `/compact` summary, which stays in the old session, and not `CLAUDE.md`, which loads every time. Ours ran to 125 to 298 words. Before you go:

```
Write HANDOVER.md for a colleague who has not seen this conversation.
Include every rule and fact needed to carry on this work. Keep it short.
```

When you come back, start a new session:

```
Read HANDOVER.md first.
```

We do not know yet if a note is as *good* as resuming, only that it is cheaper. Nor do we know the best wording for one, or if it beats keeping the cache warm. [Study 2](docs/study-2-plan.md) is planned to find out.

On an API key the cache lasts 5 minutes by default and the safety net does not run, so a slow kettle is enough.

## Which case are you?

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/charts/breaks-dark.svg"><img src="assets/charts/breaks-light.svg" width="100%" alt="123 breaks by share of old files needed again: none 46, 1 to 25% 32, 26 to 50% 26, 51 to 75% 9, 76 to 100% 10."></picture>

We checked 123 real breaks. After 63% of them, a quarter of the old files or fewer came up again, so by our rule the note is the default on cost. We have not shown that it is as good. It is a weaker default if you are coming back for a long push on the same work: there it was only 42%.

<details>
<summary><b>How far can you trust this?</b></summary>

It is small, and we would rather you knew how small.

- The 38 and 123 breaks come from **one developer**, on a Mac, mostly in VS Code, and from few sessions. Resampling whole sessions gives rough ranges of 0% to 23% for the catch rate and 49% to 75% for the 63%. The true uncertainty is probably wider. Your rate may be very different. That is why there is a command.
- pingu can see that a break was missed, not why. The session may have been closed, near a usage limit, on a version without the feature, or using changed settings. Our developer uses a larger auto-compact window than the default. In the 6 misses where we could check, the computer was awake.
- Claude Code deletes session files after 30 days without use, by default. So pingu mostly sees your last month, and nobody can rerun our exact count.
- 25 finished runs in two tests, all on Claude Sonnet 5.5, in sessions of about 110,000 tokens. Costs are medians at list price.
- We simulated the break: a 5-minute cache and a wait of five and a half minutes.
- The tasks were easy. Nothing was answered wrong, so we cannot say which option loses quality first.
- Claude had no search tool in the test. With search, going back to a few files should be cheaper than we measured.
- We fixed the rules for winning before we saw any results, and we publish what did not fit. With 3 old files `/compact` came out 36% cheaper than resuming, but its summaries already held one of the three answers, so by our own rule it gets no verdict.

[The study](docs/study.md), with methods and ranges. [Every run and failure](docs/results.md).

</details>

## Where the usage went

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/charts/usage-dark.svg"><img src="assets/charts/usage-light.svg" width="100%" alt="24% of usage was context loaded a second time: 20.6% after a break, 2.2% with no visible cause, 1.2% after switching model."></picture>

The same developer's usage, up to 24 December 2026, from plain `pingu`. "After a break" includes short gaps inside subagents, which use a 5-minute cache.

## What is in here

| Path | What it does |
|---|---|
| `pingu.py` | The three commands above |
| [`analyzer/`](analyzer/) | The code behind it, and separate scripts that check it |
| [`bench/`](bench/) | The break tests. They make real Claude calls, only when you add `--approved`, and send only their own made-up files. About $6 to $7 at list price |
| [`docs/`](docs/) | [The study](docs/study.md), every result, and the plan for each test |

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
