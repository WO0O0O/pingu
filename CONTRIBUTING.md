# Contributing

Thanks for helping. Small pull requests are the easiest to review. New here? Pick a [starter task](docs/starter-tasks.md).

## Run the tests

```
python3 -m unittest discover -s analyzer/tests
python3 -m unittest discover -s bench/tests
```

They need Python 3.11 or later, use no network and cost nothing. The `bench` tests use a stand-in for Claude and need macOS or Linux.

## Rules

1. **Never post real session data.** No transcripts, prompts, paths or session ids in code, tests, issues or screenshots. Test data must be made up.
2. **Standard library only.** People run this on private files, so there should be nothing else to trust.
3. **Write the decision numbers first.** A new test needs a plan in `docs/` that says what counts as a win and what counts as a stop, before anyone looks at the data. Do not change the numbers afterwards.
4. **Report results that disagree.** If your data shows something different, that is useful. Open an issue with your percentages.

## Sharing your own numbers

Paste what `python3 pingu.py --idle` or `python3 pingu.py` prints. It has counts and percentages only. Add roughly how many sessions it covers and whether you use subagents a lot.
