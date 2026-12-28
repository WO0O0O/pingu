# Idle check: does Claude Code's own fix catch your breaks?

Written 2026-12-24. **Not blind:** a rough count of one developer's sessions was seen first (about 10 of 97). The definitions below were then written down before the counting code. So this has no pass mark. It reports a count. **Run the same day: see [results.md](results.md).**

## Why

Since October 2026, Claude Code [compacts a long conversation](https://claude.com/changelog/claude-code-idle-compaction) that you leave idle, just before its cache expires. When it works, the break costs far less. It needs the 1-hour cache, a context of 200,000 tokens or more, an open session and a computer that is awake at about minute 54. Users have [reported](https://github.com/anthropics/claude-code/issues/108789) that it misses most of their long pauses. Nobody we found has published a tool that counts it.

## Definitions

A pause **counts** when all of these are true:

- it is over 60 minutes between two responses in the main conversation, with no subagent response or tool result in the last 60 of them
- it started on or after 14 October 2026, in Claude Code 2.1.290 or later in the terminal, or 2.1.314 or later in VS Code and the desktop app, which got the feature later ([changelog](https://code.claude.com/docs/en/changelog))
- the last response before it had at least 200,000 tokens of context, on the 1-hour cache
- neither side of it was a script (`claude -p` or the Agent SDK), where the feature does not run
- you did not compact by hand in the first 60 minutes after the last sign of work, and nothing was compacted before it

Each one gets one result:

| Result | Rule |
|---|---|
| Caught | An automatic compaction that Claude Code marks as prepared in advance, or one written 45 to 65 minutes after the last sign of work (a response, subagent response or tool result) |
| You compacted later | `/compact` by hand after the first 60 minutes, so with a cold cache |
| Compacted late | Any other automatic compaction in the pause |
| Missed | No compaction before your next message |

## Corrections

A review on the same day found two ways the first count was unfair to Claude Code. It counted breaks that ended when a script resumed the session, and gaps where a subagent or a long command was still running. Both are now left out. The rules above are the corrected ones. The first count was 10 of 71. The corrected one is 7 of 38. Part of that drop has another cause: Claude Code deleted the older session files between the two counts.

**A second correction, later the same day.** We had been counting from version 2.1.290 everywhere. The feature reached VS Code and the desktop app only in 2.1.314. Ten breaks were from before that, so they could not have been caught. The corrected count is **7 of 28**. The published 7 of 38 was unfair to Claude Code.

## Did the Mac sleep?

Added on 28 December 2026, after we had seen a rough count, so this is not blind either. `pingu --idle` now reads the Mac's own power log, on macOS only.

- **Slept:** the Mac was not fully awake at some moment in the 54 minutes after the last sign of work. That includes "dark wake", when it does small jobs with the screen off.
- **Stayed awake:** it was fully awake for all 54.
- **Unknown:** the break started before the log does. macOS keeps about a week.

If the Mac was shut down or crashed while awake, it still counts as awake, because we read only sleep and wake.

It shows whether the Mac slept, not that sleep was the cause. A rough check the same day used the first 60 minutes instead of 54.

## Limits known in advance

- It cannot see why a pause was missed. A closed session and being near a usage limit look the same here. Sleep can be checked only on a Mac, and only for about the last week.
- Claude Code deletes session files after 30 days without use, by default. So this mostly sees the last month, plus older breaks in sessions you still use.
- If Claude was waiting for your answer or permission, your reply can look like a tool result. That break is left out.
- Pauses that never ended (you did not come back) are not counted.
- A bug could skip the feature until 2.1.332. Breaks from before that fix are still counted.
- `CLAUDE_CODE_IDLE_COMPACT_MIN_TOKENS` and `idleCompaction: false` are not visible in the session files. If you changed either, the count is wrong for you.
