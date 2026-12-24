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

<p align="center">
  <img src="assets/idle.svg" width="100%" alt="38 long breaks as penguins. Caught in time: 7. Compacted by hand: 7. Missed and paid again: 24.">
</p>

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

| When you come back, you will need | Do this | Against resuming |
|---|---|---|
| None of the old files: a new piece of work | Handover note, new session | **85% cheaper** (4 runs) |
| A few of them (3 of 12) | Handover note, new session | **50% cheaper** (3 runs) |
| All of them | **Just resume** | The note cost 21% more (2 runs) |

`/compact` before you leave is the middle option: 61% cheaper than resuming for a new piece of work, but still more than twice the price of the note.

Every finished run got the work right and remembered all five facts we had told it.

**Expect less than 85% if you have a lot installed.** Our test sessions start at about 6,000 tokens. Plugins, connectors and long instruction files make a real one bigger. At 51,000 tokens, which is typical for our developer, the saving in this test would be about 50%.

**The note.** Before you go:

```
Write HANDOVER.md for a colleague who has not seen this conversation.
Include every rule and fact needed to carry on this work. Keep it short.
```

When you come back, start a new session:

```
Read HANDOVER.md first.
```

On an API key the cache lasts 5 minutes by default and the safety net does not run, so a slow kettle is enough.

## Which case are you?

<p align="center">
  <img src="assets/breaks.svg" width="100%" alt="124 breaks as penguins. Old files needed again: none after 46, a quarter or fewer after 32, some after 36, nearly all after 10.">
</p>

We checked 124 real breaks. After 63% of them, a quarter of the old files or fewer came up again, so the note is a good default. It is a weaker one if you are coming back for a long push on the same work: there it was only 42%.

<details>
<summary><b>How far can you trust this?</b></summary>

It is small, and we would rather you knew how small.

- The 38 and 124 breaks come from **one developer**, on a Mac, in VS Code. Your rate may be very different. That is why there is a command.
- pingu can see that a break was missed, not why. The session may have been closed, near a usage limit, on a version without the feature, or using changed settings. Our developer uses a larger auto-compact window than the default. In the 6 misses where we could check, the computer was awake.
- Claude Code deletes session files after 30 days without use, by default. So pingu mostly sees your last month, and nobody can rerun our exact count.
- 25 finished runs in two tests, all on Claude Sonnet 5.5, in sessions of about 110,000 tokens. Costs are medians at list price.
- We simulated the break: a 5-minute cache and a wait of five and a half minutes.
- The tasks were easy. Nothing was answered wrong, so we cannot say which option loses quality first.
- Claude had no search tool in the test. With search, going back to a few files should be cheaper than we measured.
- We fixed the rules for winning before we saw any results, and we publish what did not fit. With 3 old files `/compact` came out 36% cheaper than resuming, but its summaries already held one of the three answers, so by our own rule it gets no verdict.

[Every number, limit and failed run](docs/results.md).

</details>

## Where the usage went

<p align="center">
  <img src="assets/usage.svg" width="100%" alt="Output of pingu.py on one developer's sessions: 21.7% of cost was context loaded a second time.">
</p>

The same developer's usage over ten weeks, from plain `pingu`.

## What is in here

| Path | What it does |
|---|---|
| `pingu.py` | The three commands above |
| [`analyzer/`](analyzer/) | The code behind it, and separate scripts that check it |
| [`bench/`](bench/) | The break tests. They make real Claude calls, only when you add `--approved`, and send only their own made-up files. About $6 to $7 at list price |
| [`docs/`](docs/) | Results, and the plan for each test |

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
