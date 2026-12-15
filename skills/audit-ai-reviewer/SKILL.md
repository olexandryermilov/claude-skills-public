---
name: audit-ai-reviewer
description: >-
  Audit a CI AI code reviewer (e.g. a "Migration AI Review" / Codex review bot running in CI)
  by gathering every comment it has left across the PRs that triggered it, grouping the
  findings by recurring theme, and letting the user Approve / Decline each in a local web
  page — then turning those rulings into edits to the reviewer's prompt so it stops over-
  firing and keeps the good catches. Use this whenever the user wants to REVIEW THEIR AI
  REVIEWER rather than a single PR — phrases like "gather all the comments my migration
  reviewer made", "audit the AI reviewer", "let me review what the codex/migration bot
  flagged", "teach the migration reviewer", "which of the reviewer's comments are noise",
  "tune the AI review prompt based on what it actually flagged". For triaging ONE PR's
  review comments to fix/ignore, use pr-comment-triage instead; this one is about judging
  the reviewer itself across many PRs.
---

# Audit AI Reviewer

Gather everything a CI AI reviewer has said across the PRs it ran on, let the user judge
each finding (Approve = keep raising it / Decline = noise), then feed those rulings back
into the reviewer's prompt. The interactive page is the shared **triage-ui**; this skill
provides the discovery + extraction and the synthesis brief.

## When to use this vs. pr-comment-triage

- **pr-comment-triage**: one PR, comments → Fix / Ignore → change the code, reply, resolve.
- **audit-ai-reviewer** (this): many PRs, the *reviewer's* findings → Approve / Decline →
  change the *reviewer's prompt*. It never touches PR code; the output is prompt edits.

## How the reviewer is identified

Default target is a migration reviewer: workflow `migration-ai-review.yml`,
posting as `github-actions[bot]` with `codex-review` markers, prompt at
`.github/prompts/migration-review.md`. It generalizes — pass a different workflow file and
bot login for any reviewer that posts the same Codex-style summaries + inline findings.

## Workflow

```bash
SKILL=~/.claude/skills/audit-ai-reviewer
TRIAGE=~/.claude/skills/triage-ui
REPO=$(gh repo view --json nameWithOwner -q .nameWithOwner)
WORK="${TMPDIR:-/tmp}/audit-ai-reviewer/$(echo "$REPO" | tr / -)"
mkdir -p "$WORK"
```

### 1. Gather the reviewer's findings

```bash
bash "$SKILL/scripts/gather.sh" "$WORK"     # [workflow.yml] [repo] [bot-login] [since-ISO-date]
```

`gather.sh` lists every successful run of the workflow (`gh run list --workflow`), maps each
triggering branch to its PR, then `gather_comments.py` extracts the bot's findings per PR —
the sticky verdict, the final review's "All Findings", and the deduped inline issue/why/fix
text — cleaning out Cursor links and HTML markers. Output: `$WORK/units.json` (one unit per
distinct finding) + `$WORK/ui.json` (Approve/Decline). Pass a `since` date (e.g. when the
reviewer shipped) to scope the window; pass a workflow file + bot login to audit a different
reviewer. If discovery finds nothing, double-check the workflow **file name** (not its
display name).

### 2. Cluster into themes and open the page

```bash
python3 "$TRIAGE/scripts/group.py" "$WORK"        # recurring findings collapse into themes
python3 "$TRIAGE/scripts/server.py" "$WORK"       # run in BACKGROUND; prints REVIEW_URL=...
open "http://127.0.0.1:$(cat "$WORK/server_port.txt")/"
```

Clustering is the point here: the same nag ("PR body missing checklist", "no tests", "no
metrics") recurs across many PRs, so it collapses into one theme the user rules on once.
Tell the user: **Approve** = keep raising, **Decline** = noise, and the note is what becomes
the prompt edit. Then wait until they click Finish and say they're done.

### 3. Synthesize and edit the prompt

```bash
python3 "$SKILL/scripts/synthesize.py" "$WORK"    # Approved (keep) vs Declined (drop) + notes
```

Read the brief, then edit the reviewer's prompt (default
`.github/prompts/migration-review.md`): for **Declined** themes, add a clear "do NOT flag …
(why)" rule or move them under "what not to flag"; for **Approved** themes, keep/strengthen
them; fold each note into the specific rule, explaining the reasoning rather than piling on
rigid MUSTs. Show the prompt diff and let the user confirm. Committing the prompt change is a
separate, explicit step — follow the repo's git rules (use its own commit/PR skill if it has one;
never commit/push without the user's say-so).

## Cleanup

Kill the background server (PID on the port in `$WORK/server_port.txt`) when done. Keep
`$WORK` so a re-run resumes from the saved decisions.

## Notes

- `gather.sh` keys on `conclusion == success` runs, so it captures PRs where the reviewer
  actually executed — even if a later push removed the matching files (the run log is the
  ground truth, more reliable than re-deriving from the current diff or the head-commit check).
- Bot top-level summaries are non-resolvable umbrellas over the inline findings; the
  extractor prefers the inline issue/why/fix detail and falls back to the summary text.
