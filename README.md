# claude-skills

my Claude Code skills. take whatever's useful.

## install

```bash
git clone <this repo>
cd claude-skills
./install.sh          # symlinks each skill into ~/.claude/skills/ and each agent into ~/.claude/agents/
```

`./install.sh --copy` copies instead of symlinking. existing skills are backed up to `<name>.bak.<ts>`.

or grab a single skill: copy `skills/<name>/` into `~/.claude/skills/`.

## skills

| skill | what it does |
|-------|--------------|
| audit-ai-reviewer | audit a CI AI reviewer across many PRs: group what it flagged by theme, approve/decline each in a browser, turn the rulings into prompt edits |
| babysit-pr | watch a PR: poll CI, catch new bot/human review comments, triage them with you, fix + reply + resolve, optionally verify on a preview env |
| codex-first | route hands-on implementation to Codex CLI, keep Claude on spec, review and verify |
| contribution-summary | summarize a GitHub user's contributions in a repo over a timeframe, enriched with Jira context |
| deshittify | strip AI-writing tells (dramatic dashes, "it's not X, it's Y", hype words) while keeping the author's voice |
| i-have-adhd | shape output for an ADHD reader: next action first, numbered steps, concrete time estimates |
| idea-tracker | park ideas in a local git repo and keep sessions, branches and artifacts attached so resuming is one command |
| pr-comment-triage | pick which PR review comments to fix or ignore in a browser page, then act on the picks |
| pre-pr-lite | pre-PR gate: diff scan against the repo's own rules (`.pre-pr-lite.json`), lint/types/unit in parallel, three narrow reviewer subagents, browser triage of every finding. a hook blocks the first push / `gh pr create` until it's done. needs `triage-ui` |
| rewrite | rewrite a doc/message as clean, my casual style, or LinkedIn slop |
| session-index | archive + index local Claude Code transcripts so they survive the ~30-day prune, and query them |
| session-log-lite | ~25-line decision log for the current session (intent, decisions, rejected options, open items), optionally posted on the PR |
| stale-cleanup | sweep a repo for dead branches and abandoned PRs: tag the author, close + delete after a grace period. dry-run by default |
| standup | daily standup report from Claude session transcripts + your PRs since the last daily. set `STANDUP_PERSONAL_OWNERS` to filter out personal repos |
| triage-ui | shared plumbing: local web page to rule on a list of items (fix/ignore, approve/decline) with notes, used by the triage skills |
| yagni-review | review a diff for code that shouldn't exist: dead code, duplicated helpers, speculative abstractions |

## agents

| agent | what it does |
|-------|--------------|
| yagni-reviewer | read-only reviewer used by yagni-review |

## notes

- `session-index` keeps its transcript archive inside its own dir. that data is gitignored and install.sh never symlinks it, so your transcripts stay local.
- nothing here holds secrets; scripts read creds from your environment / gh keyring at runtime.
- `add.sh <name>` moves a skill from `~/.claude/skills/` into the repo, symlinks it back, commits and pushes.
