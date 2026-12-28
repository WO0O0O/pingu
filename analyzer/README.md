# Analyzer

Reads Claude Code session files and reports token and cost totals. Python standard library only, read-only, no network.

| Script | What it answers |
|---|---|
| `cause_split.py` | What was each cache write for: new content, a rebuild after a pause, a model switch? |
| `compaction_analyzer.py` | How much cost does compaction cause? Also holds the price table and the file reader |
| `idle_check.py` | Did Claude Code's idle compaction catch your long breaks? |
| `real_breaks.py` | How many of the old files were needed again after each break? |
| `sleep_check.py` | Did the Mac sleep before idle compaction could run? Used by `idle_check.py`. macOS only |
| `study.py` | Every figure in [the study](../docs/study.md) that comes from real sessions, with ranges. `--until` sets a cut-off date |
| `track.py` | Keeps a private log of your long breaks, because Claude Code deletes old session files. It is the only script here that writes by itself, and only to `analyzer/local-results/` |
| `recount_expired.py` | Separate check of the pause finding |
| `recount.py` | Separate check of the token totals |

```
python3 analyzer/cause_split.py --root ~/.claude/projects --out ./local-results
python3 analyzer/compaction_analyzer.py --root ~/.claude/projects --out ./local-results
python3 analyzer/recount_expired.py ~/.claude/projects
python3 analyzer/recount.py ~/.claude/projects
python3 -m unittest discover -s analyzer/tests
```

## How it counts

- Claude Code writes the same response several times while it streams. Repeats are dropped by message id.
- Each model has its own prices, and 5-minute and 1-hour cache writes are priced separately. Prices were read from Anthropic's pricing page on 2026-12-22. A model with no price is reported as unpriced, never guessed.
- Subagents count towards cost. Each one is followed as its own conversation.
- Files are read by field name, so a change to Claude Code's format can break this.
