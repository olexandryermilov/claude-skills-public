---
name: pr-comment-triage
description: >-
  Interactively triage a GitHub PR's review comments in a local web page, deciding
  per comment whether the LLM should Fix it or Ignore it (with an optional note), then
  acting on those choices. Use this whenever the user wants to CHOOSE which review
  comments to act on before anything is changed — phrases like "triage the PR comments",
  "let me pick which review comments to fix", "review the PR feedback and decide what to
  fix vs ignore", "which of these comments should I fix", "go through the PR comments with
  me", or any time a PR has several reviewer comments and the user wants a say in which
  get addressed. Prefer this over fix-codex-review / babysit-pr when the user wants a
  human-in-the-loop gate; those two auto-fix everything without asking.
---

# PR Comment Triage

Help the user triage a PR's review comments through a local web page: each comment is
marked **Fix** (the LLM will address it) or **Ignore** (with an optional note), then you
act on the decisions. The point is the **human-in-the-loop gate** — nothing in the PR or
the code changes until the user has gone through every comment and confirmed.

## When to use this vs. the auto-fixers

`fix-codex-review` and `babysit-pr` fetch reviewer feedback and fix it all. Use **this**
skill instead when the user wants to decide *which* comments to act on first — to skip
nits, push back on some, and only fix the ones they agree with. If the user just says
"fix all the review comments," prefer `fix-codex-review`.

## Why the flow is shaped this way

- **A local server, not a static file.** The page must POST the user's choices back to
  disk. Serving the page *from* the server makes it same-origin, so the browser's
  `fetch('/save')` needs no CORS or auth — a `file://` page can't do that.
- **Batch the fixes, don't fix comment-by-comment.** Reviewers often leave related
  comments ("rename this", "and the caller too", "add a test for it"). Fixing each in
  isolation produces churn and conflicts. So you wait until *all* comments are triaged,
  then address every approved comment together as one coherent change.
- **Pause before touching the PR.** Pushing code and resolving threads is hard to undo
  and is outward-facing. Show the plan first; only act after the user confirms.

## Workflow

Set a stable working dir so a backgrounded server and the saved decisions survive across
turns (re-running for the same PR resumes where the user left off). Prefer the session
scratchpad if you know it; otherwise:

```bash
SKILL=~/.claude/skills/pr-comment-triage
TRIAGE=~/.claude/skills/triage-ui              # shared server + clustering
PR=<number>                       # from the argument, or: gh pr view --json number -q .number
REPO=$(gh repo view --json nameWithOwner -q .nameWithOwner)
WORK="${TMPDIR:-/tmp}/pr-comment-triage/$(echo "$REPO" | tr / -)-$PR"
mkdir -p "$WORK"
```

This skill owns the PR-specific bits (fetching threads, replying, resolving); the
interactive page itself comes from the shared **triage-ui** skill, so the server and
clustering aren't reimplemented here.

### 1. Resolve the PR

If the user gave a PR number or URL, use it. Otherwise detect it from the current branch
with `gh pr view --json number -q .number`. Confirm the PR title back to the user so
they know you're on the right one.

### 2. Fetch unresolved comments

```bash
bash "$SKILL/scripts/fetch_comments.sh" "$PR" "$WORK" "$REPO"
```

This writes `$WORK/threads.json` — every **unresolved** review thread (human + bot, with
each comment's author / body / path / line / replies) plus the latest non-superseded bot
review *summary* per bot. Resolved threads are skipped (they're already handled). If there
are zero unresolved comments, tell the user and stop.

### 3. Build triage units and cluster into themes

Convert the fetched threads into the shared triage-ui contract, then cluster:

```bash
python3 "$SKILL/scripts/build_units.py" "$WORK"      # threads.json -> units.json + ui.json (Fix/Ignore)
python3 "$TRIAGE/scripts/group.py" "$WORK"           # add --no-group for one card per comment
```

`build_units.py` puts the thread id / comment id / path on each member so the action step
can reply + resolve later, and marks bot summaries non-resolvable. `group.py` (shared)
collapses near-duplicate comments into one **theme** so a single ruling covers them all;
distinct comments stay standalone. Grouping is on by default — `--no-group` for small PRs.

### 4. Open the triage page (shared server)

```bash
python3 "$TRIAGE/scripts/server.py" "$WORK"          # run in BACKGROUND; prints REVIEW_URL=...
```

Run it as a background process so it keeps serving across turns. Read the printed
`REVIEW_URL` (or `$WORK/server_port.txt`) and open it:

```bash
open "http://127.0.0.1:$(cat "$WORK/server_port.txt")/"
```

Tell the user: each card has **Fix** / **Ignore** + an optional note; choices autosave to
`decisions.json`; click **Finish** and tell you when done. Then wait — do not proceed
until they say they're finished.

### 5. Read decisions and apply fixes — all at once

When the user says they're done, read `$WORK/decisions.json`. For every item marked
**fix**, gather the comment(s) and make **one coherent set of code edits** that addresses
them jointly. Read the surrounding code first; respect the repo's style. Do NOT fix one,
then the next — consider them together so related comments produce a single clean change.

Optionally write `$WORK/fixes.json` mapping each fixed item id to a short reply line
(e.g. `{"item3": "Renamed to `tenantId` and updated the two callers."}`) — that text is
posted as the thread reply in step 7. Without it, a generic "Addressed in the latest push"
is used.

### 6. Show the plan and pause

Before changing the PR, show the user:
- the combined working-tree **diff** of all the fixes, and
- the planned thread actions (dry run):

```bash
python3 "$SKILL/scripts/post_actions.py" "$WORK"   # dry run — prints replies/resolves, changes nothing
```

The dry run lists, per thread: fixed → reply + resolve; ignored-with-note → reply the note
+ resolve; ignored-without-note → left untouched; bot summaries → reported, not resolved.
**Stop here and get explicit confirmation** — the user has a standing rule never to commit
or push without approval, and replies/resolves are outward-facing.

### 7. On confirmation: push, then reply + resolve

Commit and push the fixes following the repo's normal git flow (use the repo's
own commit/push skill if it has one; otherwise commit to the PR branch and push).
Push *before* replying so "addressed" is true. Then:

```bash
python3 "$SKILL/scripts/post_actions.py" "$WORK" --apply
```

Report what landed: which comments were fixed (with the pushed SHA), which were
replied-to-and-resolved as won't-fix, and which were left untouched. Note any bot
summaries that couldn't be auto-resolved (they have no thread) so the user can handle
them manually.

## Cleanup

When fully done, stop the background server (kill the process bound to the port in
`$WORK/server_port.txt`). The `$WORK` dir can stay — it lets a later re-run resume.

## Notes & limits

- `fetch_comments.sh` pages the first 100 threads / 30 comments each — plenty for normal
  PRs; if a PR is enormous, say so rather than silently truncating.
- Bot *summary* findings (top-level Codex/Claude reviews) aren't resolvable threads, so
  fixes apply but the summary itself isn't auto-resolved — call that out in the report.
- Everything lives under `$WORK` (a temp dir), never in the repo, so the user's working
  tree only ever changes via the actual code fixes.
