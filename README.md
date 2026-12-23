# pingu

**Taking a break from a big Claude Code session? Coming back can cost more than the work you came back to do.**

Claude Code keeps your conversation in a cache so that each turn is cheap. The cache expires, after an hour by default on a subscription. Your next message then loads the whole conversation again at the full write price.

We tested three ways to handle the break, on the same tasks:

| What you do | Cost of the break | Bug fixed | Facts remembered |
|---|---|---|---|
| Just resume | $0.316 | 4 of 4 | 5 of 5 |
| Run `/compact` before you leave | $0.122 (**61% less**) | 4 of 4 | 5 of 5 |
| Get a handover note, then start a new session | $0.048 (**85% less**) | 4 of 4 | 5 of 5 |

12 runs, Claude Sonnet 5.5, sessions of about 110,000 tokens, median cost at list price. The cost covers the summary or note, a small bug fix and five recall questions. To save time we simulated the break, with a 5-minute cache and a wait of five and a half minutes.

**The catch:** the work after the break did not need the files Claude had read before it. If you need all of them again, reading them again could cost as much as you saved, or more. By our estimate, resuming would then have been the cheapest of the three. [Method and limits](docs/results.md).

## The habit

Before a break of more than an hour, if you will come back to a **new piece of work**:

1. Ask: `Write HANDOVER.md for a colleague who has not seen this conversation. Include every rule and fact needed to carry on this work. Keep it short.`
2. When you come back, start a new session and say: `Read HANDOVER.md first.`

If you are in the middle of something and need most of what Claude has read, just resume. We have not tested that case yet.

On an API key, the cache lasts 5 minutes by default, so shorter breaks count too.

## See where your own usage went

You need Python 3.11 or later. There is nothing to install.

```
git clone https://github.com/WO0O0O/pingu.git
cd pingu
python3 pingu.py
```

```
  pingu: where your Claude Code usage went
  25 sessions, weighted by list price

  Reading cached context          ░░░░░░░░░░░░░░░░░░░░░░░░  32.2%
  Claude's output                 ░░░░░░░░░░░░░░░░░░        23.8%
  Caching new content             ░░░░░░░░░░░░░░            19.1%
  Again: after a pause            ▓▓▓▓▓▓▓▓▓                 12.7%
  Again: gaps inside subagents    ▓▓▓▓                       5.1%
  Again: switched model           ▓                          1.5%
  Again: other                    ▓▓                         2.4%
  Starting up, compaction, input  ░░                         3.2%

  ▓ Context loaded again after it was already cached: 21.7%
```

That is one developer's real usage: about a fifth of the cost was context loaded a second time. Yours may look very different. The output is a session count and percentages, so it is safe to share. Add `--json` for every number, including dollar amounts.

## Privacy

This covers `pingu.py` and everything in `analyzer/`. The test kit in `bench/` is different: it makes real Claude calls, only when you add `--approved`, and it sends only its own generated test files.

- It reads your session files and never changes them.
- It makes no network calls.
- It outputs counts, costs and model names. It never outputs prompts, code, file paths, project names or session ids.

## What is here

| Path | What it does |
|---|---|
| `pingu.py` | The summary above |
| [`analyzer/`](analyzer/) | The code behind it, and separate scripts that check it |
| [`bench/`](bench/) | The break test. Run it yourself for about $5 at list price |
| [`docs/`](docs/) | Results, and the plan for each test with its decision numbers |

## Other tools

- [ccusage](https://github.com/ccusage/ccusage) shows how much you used, by day and session.
- [ccmeter](https://github.com/vnmoorthy/ccmeter) is a fuller dashboard. It also spots cache rebuilds after idle time and estimates what they cost.
- Claude Code's own `/usage` shows the likely cause of your last cache miss.

pingu does two small things: it splits your whole cost into new work and context you loaded again, and it tests which habits help, with the method in the open.

## Contribute

The most useful thing you can do is try to break the result: a bigger session, another model, or work that does need the old files. See [CONTRIBUTING.md](CONTRIBUTING.md) and the [starter tasks](docs/starter-tasks.md).

## Licence

MIT. This is an independent project. It is not affiliated with or endorsed by Anthropic, or by the owners of the Pingu TV series.
