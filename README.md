<p align="center">
  <img src="assets/logo.svg" width="128" alt="pingu logo: a penguin whose face is a terminal prompt">
</p>

<h1 align="center">pingu</h1>

<p align="center"><strong>Your lunch break has a price. We measured it.</strong></p>

<p align="center">
  <a href="https://github.com/WO0O0O/pingu/actions/workflows/tests.yml"><img src="https://github.com/WO0O0O/pingu/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
  <img src="https://img.shields.io/badge/python-3.11%2B-5CC8FF" alt="Python 3.11 or later">
  <img src="https://img.shields.io/badge/dependencies-0-5CC8FF" alt="No dependencies">
  <a href="LICENSE"><img src="https://img.shields.io/badge/licence-MIT-5CC8FF" alt="MIT licence"></a>
</p>

<p align="center">
  <img src="assets/hero.svg" width="100%" alt="Three penguins pull ice blocks sized by cost. Resume: $0.32. Compact first: $0.12. Handover note: $0.05.">
</p>

Claude Code keeps your conversation in a cache, which makes each turn cheap. On a subscription the cache lasts an hour by default. Come back later than that and your next message loads the whole conversation again at the full write price.

So we took 23 very short breaks, on purpose, and counted the money.

## What to do before you leave

| When you come back, you will need | Do this | Against resuming |
|---|---|---|
| None of the old files: a new piece of work | Handover note, new session | **85% cheaper** (4 runs) |
| A few of them (3 of 12) | Handover note, new session | **45% cheaper** (1 run) |
| All of them | **Just resume** | The note cost 21% more (2 runs) |

`/compact` before you leave is the middle option: 61% cheaper than resuming for a new piece of work, but still more than twice the price of the note.

Every finished run got the work right and remembered all five facts we had told it.

**The note.** Before you go:

```
Write HANDOVER.md for a colleague who has not seen this conversation.
Include every rule and fact needed to carry on this work. Keep it short.
```

When you come back, start a new session:

```
Read HANDOVER.md first.
```

On an API key the cache lasts 5 minutes by default, so a slow kettle is enough.

<details>
<summary><b>How far can you trust this?</b></summary>

It is a small test, and we would rather you knew how small.

- 23 finished runs in two tests, all on Claude Sonnet 5.5, in sessions of about 110,000 tokens. Costs are medians at list price.
- We simulated the break: a 5-minute cache and a wait of five and a half minutes.
- The tasks were easy. Nothing was answered wrong, so we cannot say which option loses quality first.
- Claude had no search tool in the test. With search, going back to a few files should be cheaper than we measured.
- We fixed the rules for winning before we saw any results, and we publish what did not fit. With 3 old files `/compact` came out 36% cheaper than resuming, but its summaries already held one of the three answers, so by our own rule it gets no verdict.

[Every number, limit and failed run](docs/results.md).

</details>

## See your own number

```
git clone https://github.com/WO0O0O/pingu.git
cd pingu
python3 pingu.py
```

<p align="center">
  <img src="assets/usage.svg" width="100%" alt="Output of pingu.py on one developer's sessions: 21.7% of cost was context loaded a second time.">
</p>

That is one developer's real usage over ten weeks. Yours may look very different. The output is a session count and percentages, so it is safe to share. Add `--json` for every number, including dollar amounts.

**It stays on your machine.** `pingu.py` reads the session files Claude Code already keeps, changes nothing and makes no network calls. It never prints prompts, code, file paths or project names. The test kit in `bench/` is separate: it makes real Claude calls, only when you add `--approved`, and it sends only its own made-up files.

## What is in here

| Path | What it does |
|---|---|
| `pingu.py` | The summary above |
| [`analyzer/`](analyzer/) | The code behind it, and separate scripts that check it |
| [`bench/`](bench/) | The break tests. Run one yourself for about $6 to $7 at list price |
| [`docs/`](docs/) | Results, and the plan for each test |

## Other tools

- [ccusage](https://github.com/ccusage/ccusage) shows how much you used, by day and session.
- [ccmeter](https://github.com/vnmoorthy/ccmeter) is a fuller dashboard. It also spots cache rebuilds after idle time and estimates their cost.
- Claude Code's own `/usage` shows the likely cause of your last cache miss.

pingu splits your cost into new work and context you loaded twice, then tests what to do about it.

## Prove us wrong

Run the test on another model, a bigger session or a nastier task. A result that disagrees with ours is the most useful thing you can send. Start with [CONTRIBUTING.md](CONTRIBUTING.md) or a [starter task](docs/starter-tasks.md).

## Licence

MIT. The fonts in `assets/fonts` are under the SIL Open Font License. pingu is an independent project, not affiliated with or endorsed by Anthropic or the owners of the Pingu TV series. Our penguin is a different penguin.
