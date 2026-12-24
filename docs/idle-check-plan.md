# Idle check: does Claude Code's own fix catch your breaks?

Written 2026-12-24. **Not blind:** a rough count of one developer's sessions was seen first (about 10 of 97). The definitions below were then written down before the counting code. So this has no pass mark. It reports a count.

## Why

Since October 2026, Claude Code [compacts a long conversation](https://claude.com/changelog/claude-code-idle-compaction) that you leave idle, just before its cache expires. When it works, the break costs far less. It needs the 1-hour cache, a context of 200,000 tokens or more, an open session and a computer that is awake at about minute 54. Users have [reported](https://github.com/anthropics/claude-code/issues/108789) that it misses most of their long pauses. Nobody we found has published a tool that counts it.

## Definitions

A pause **counts** when all of these are true:

- it is over 60 minutes between two responses in the main conversation
- it started on or after 14 October 2026, in Claude Code 2.1.290 or later
- the last response before it had at least 200,000 tokens of context, on the 1-hour cache
- it was not a session run by a script (`claude -p` or the Agent SDK), where the feature does not run
- you did not compact by hand in the first 60 minutes

Each one gets one result:

| Result | Rule |
|---|---|
| Caught | An automatic compaction that Claude Code marks as prepared in advance, or one written 45 to 65 minutes after the last response |
| You compacted later | `/compact` by hand after the first 60 minutes, so with a cold cache |
| Compacted late | Any other automatic compaction in the pause |
| Missed | No compaction. Your next message loaded the conversation again |

## Limits known in advance

- It cannot see why a pause was missed. A sleeping computer, a closed session and being near a usage limit all look the same here.
- Pauses that never ended (you did not come back) are not counted.
- `CLAUDE_CODE_IDLE_COMPACT_MIN_TOKENS` and `idleCompaction: false` are not visible in the session files. If you changed either, the count is wrong for you.
