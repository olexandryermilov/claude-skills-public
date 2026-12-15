---
name: standup
description: Generate my daily standup report: what i worked on since the last daily. Reads all claude code session transcripts in the window plus my github PRs (opened, merged, closed, new commits pushed to existing ones) and writes a short grouped report. Window is since yesterday 00:00, or since thursday 00:00 on mondays. Use for "standup", "daily report", "what did i do yesterday", "prep my daily", "what did i work on since last daily".
---

# standup

## 1. gather

```bash
python3 ~/.claude/skills/standup/gather.py [--since 2026-10-15] [--include-personal]
```

- default window: mon -> since thu 00:00 local, any other day -> since yesterday 00:00 local
- `--since` when the user gives a different start ("since friday", "since my vacation"), local tz if none given
- personal stuff (`~/personal` sessions, repos owned by anyone in `STANDUP_PERSONAL_OWNERS`) is dropped unless the user asks for it or passes `--include-personal`
- the current session and headless `sdk-cli` spawns (pre-pr-lite reviewers etc.) are skipped automatically

output is one JSON:
- `sessions[]`: `project_dir`, `branch`, `title` (ai title, can be stale for long-lived sessions), `prompts` (human prompts in the window only), `closing_replies` (last assistant messages, shows the outcome), `pr_links`
- `prs[]`: `events` (opened / merged / closed / pushed), `state`, `commits_in_window`, `reviews_received`, `body`
- `pr_error`: set if gh failed, report it and continue with sessions only

PRs whose `updatedAt` only moved because of bot comments are already filtered out.

## 2. synthesize

read the JSON and work out the real threads of work. the prompts are the source of truth, titles are hints.

- group by workstream (feature / ticket / investigation), not by session. one session often covers several things; several sessions often cover one thing
- tie sessions to PRs via `pr_links`, branch names, ticket ids (PROJ-12345), and topic
- sessions with no PR are still work: investigations, data checks (dashboards, monitoring), reviews, answering slack questions. keep them if they produced something; drop pure chit-chat, one-prompt "is it deployed?" checks, and skill/tooling tinkering unless it was a big chunk of the time
- if a transcript detail is unclear and matters, grep the transcript at `~/.claude/projects/*/<session_id>.jsonl` rather than guessing

## 3. report

print in the terminal, no artifact unless asked. ~25 lines max. lowercase, no fluff, no praise, no em dashes.

```
standup (since thu 15 oct)

done
1. <workstream>: <what happened, one line>. <repo>#<n> merged
2. ...

in progress
1. <workstream>: <where it stands>. <repo>#<n> open, <n> commits pushed, <review state if any>
2. ...

other
- <investigations / data checks / reviews, one line each>

next
- <inferred from open PRs and the last prompts; mark as a guess>
```

- PR refs as markdown links: `[my-repo#1234](url)`
- merged in window -> `done`. opened or pushed and still open -> `in progress`. closed unmerged -> mention in one line
- `next` is a guess; keep it to 1-3 items
- after the report, offer once to copy it as plain slack text
