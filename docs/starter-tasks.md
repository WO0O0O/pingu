# Starter tasks

Good first contributions. Each is small and can be tested with made-up data.

1. **Add prices for a new model.** Add a row to `PRICES` in `analyzer/compaction_analyzer.py`, link the official price page in the pull request, and add a test with a hand-worked cost.
2. **Add a `--since` date option** to `pingu.py`, so people can compare one month with the next.
3. **Add a `--svg` option** to `pingu.py` that saves the summary as an image people can share.
4. **Explain the "other" rebuilds.** About 2.5% of cost had no visible cause. Changes of effort level, tools or Claude Code version may explain some of it. Check which of these the transcript records.
5. **Support another coding agent**, such as Codex CLI: a reader that produces the same turn records.
6. **Make the pause test harder.** Add a task to `bench/pause_bench.py` whose fix needs the files read before the break. This is the biggest gap in the current result.
7. **Run the pause test on another model** and open an issue with the report it prints.
