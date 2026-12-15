---
name: session-index
description: Build or query a searchable archive+index of all local Claude Code session transcripts. Mirrors them out of ~/.claude/projects/ (which Claude Code prunes after ~30 days) into a permanent archive, then indexes the archive. Use when the user asks about past sessions, what they worked on previously, finding a conversation about X, or any "did I ever ask you about Y" question.
---

# Session index

Claude Code prunes session files under `~/.claude/projects/*/*.jsonl` after ~30 days. This skill mirrors them into `archive/` (which is never pruned) and builds an index over the archive — so even sessions Claude Code deleted are still searchable.

## Files in this skill

- `build.py` — mirrors live transcripts to `archive/`, then writes `sessions.jsonl` + `sessions.md`
- `archive/<project_slug>/<session_id>.jsonl` — permanent copies of every transcript ever seen
- `sessions.jsonl` — machine-readable, one row per session (sorted newest-first)
- `sessions.md` — human-readable markdown table
- `cron.log` — output from the hourly cron run

## Hourly archive

A user crontab entry runs `build.py` every hour:

```
0 * * * * /usr/bin/env python3 $HOME/.claude/skills/session-index/build.py >> .../cron.log 2>&1
```

The script is idempotent — only copies files that are new or grew since last run.

If sessions stop being archived, check `cron.log` and that `/usr/sbin/cron` has Full Disk Access in macOS System Settings → Privacy & Security.

## When to rebuild manually

Run `python3 ~/.claude/skills/session-index/build.py` when:
- the user asks to refresh the index right now (don't wait for the hourly tick)
- you suspect the cron didn't run (check `cron.log` first)

## How to query

The index is plain JSONL — grep it directly, don't read it whole. Common patterns:

```bash
# find sessions about a topic
grep -i "auth" ~/.claude/skills/session-index/sessions.jsonl | jq -r '"\(.start) \(.project_slug) \(.session_id): \(.first_prompt)"'

# sessions in a specific project
jq -c 'select(.project_dir|test("work/my-repo"))' ~/.claude/skills/session-index/sessions.jsonl

# sessions in a date range
jq -c 'select(.start >= "2026-05-01" and .start < "2026-05-15")' ~/.claude/skills/session-index/sessions.jsonl

# count by project
jq -r '.project_slug' ~/.claude/skills/session-index/sessions.jsonl | sort | uniq -c | sort -rn
```

Once a session of interest is found, read its transcript directly at the `path` field. Those files can be large (MB-scale) — read with `offset`/`limit` or grep first.

## Row schema

```
session_id      filename stem (uuid)
archive_path    absolute path to the archived .jsonl
project_dir     cwd captured in the transcript (e.g. /Users/me/work/my-repo)
project_slug    parent dir name under ~/.claude/projects/
git_branch      branch at time of session
start, end      ISO timestamps of first/last record
records         total jsonl lines
user_msgs       real user prompts (excluding meta/command wrappers)
assistant_msgs  assistant turns
first_prompt    first real user message, truncated to 200 chars
last_prompt     last real user message, truncated to 200 chars
prompts_sample  first 5 + last 3 real user prompts (truncated to 300 each)
size_kb         file size
```

## Notes

- The build script ignores subagent transcripts (`*/subagents/*.jsonl`) on purpose — they're noise for "what was I working on" questions.
- `user_msgs = 0` rows exist for sessions that were opened but never sent a prompt (e.g. `/clear` artifacts). Filter them out when summarizing.
