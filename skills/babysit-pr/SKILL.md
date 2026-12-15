---
name: babysit-pr
description: Babysit a GitHub PR — poll its CI checks and watch for new review comments from bot reviewers (claude[bot], codex / chatgpt-codex-connector, cursor) and human reviewers, surface each new comment as a numbered triage list with a recommended action, then on the user's pick apply the fixes, push, and reply + resolve the threads. If the repo deploys a per-PR preview env, it also waits for it and offers to e2e-verify the flow there. Use this whenever the user says "babysit the pr", "babysit my pr", "keep babysitting", "watch the pr", "poll the pr", "any new pr comments?", "do we have new pr comments", "check the pr for new comments", "any new comments from reviewers", "wait for the deploy and verify", or otherwise wants to sit on a PR and react as CI, reviewers, or the preview env change. Prefer this over a one-shot review-fix when the intent is to keep watching the PR over time rather than fix everything once.
argument-hint: "[PR number or URL] [--once] [--auto-fix] [--interval <seconds>]"
allowed-tools: Bash, Read, Edit, Glob, Grep, AskUserQuestion
---

# Babysit a PR

Sit on a pull request and react as it changes: poll CI, catch new review comments the moment reviewers (bot or human) leave them, triage them *with* the user, apply the picked fixes, and, if the repo has preview envs, wait for the preview deploy so the flow can be verified end to end. This is the "keep an eye on it for me" loop, not a one-shot fix-everything pass.

The reason it's triage-first by default is that the user almost never wants every comment fixed blindly — the real pattern is "1 fix, 2 skip for now, 3 fix, 5 maybe drop entirely, 6 leave it". Respecting that judgment is the whole point. (If they'd rather just fix everything once and not be asked, that's a different skill — `fix-codex-review` — or pass `--auto-fix` here.)

## Modes

- **Default (watch loop):** poll on an interval until something actionable happens (new comments, CI finished, deploy ready), report it, act, then keep watching until CI is green and no unresolved threads remain.
- **`--once`:** do a single pass — report current CI status + any unresolved comments, then stop. Good for a quick "anything new?" check.
- **`--auto-fix`:** skip the triage prompt and fix every actionable comment using engineering judgment (like `fix-codex-review`). Use only when the user explicitly wants no questions.
- **`--interval <seconds>`:** poll cadence (default 60). CI watches use `gh pr checks --watch` which blocks efficiently; comment/deploy polls sleep between rounds.

## Step 1: Identify the PR and repo

If a PR number/URL is given, use it. Otherwise auto-detect from the branch:

```bash
gh pr view --json number,url,headRefName,isDraft,baseRefName
```

Capture `PR_NUMBER`, `PR_URL`, `BRANCH_NAME`. Resolve the repo (drives the preview step):

```bash
REPO=$(gh repo view --json nameWithOwner -q .nameWithOwner)
```

If you can't resolve a PR (detached branch, no PR yet), say so and stop — there's nothing to babysit.

## Step 2: Establish the watermark

The loop must only surface *new* feedback, otherwise it re-triages the same comments every round. Before the first poll, record the newest comment timestamp already seen and the set of comment IDs you've already shown the user. On a fresh start with existing unresolved comments, treat them as "new" once (the user asked you to babysit — they want to see what's open), then track from there.

Track across rounds: `LAST_SEEN_TS` (max `updated_at` shown), `SHOWN_IDS` (comment db ids already triaged), `RESOLVED_IDS` (from GraphQL — never re-show).

## Step 3: One poll round

Each round does three cheap checks. Run them, then decide what to report.

### 3a. CI status

```bash
gh pr checks "$PR_NUMBER" 2>&1
```

Classify: all green, still running, or failing. If a required check is failing, that's actionable — surface the failing check name and offer to dig into its log (`gh run view <run-id> --log-failed`). Don't auto-fix CI failures silently; tell the user what broke.

### 3b. New review comments (all reviewers, bot + human)

Bots and humans leave feedback through two surfaces — fetch both. See `references/github-mechanics.md` for the exact pagination + thread-resolution commands (reused from the proven `fix-codex-review` flow). The short version:

- **Issue comments** (`/issues/{pr}/comments`) — codex posts its summary here (`codex-cli-review-comment` marker), and claude[bot] / cursor sometimes post top-level summaries here too.
- **Review comments / inline** (`/pulls/{pr}/comments`) — human inline comments and most bot inline findings. These live in **review threads**, which is what you reply to and resolve.

Then filter to genuinely actionable, *new* feedback:
- Drop anything in a **resolved** thread (`RESOLVED_IDS`) — that's the authoritative "handled" signal, don't second-guess it with text heuristics.
- Drop replies (`in_reply_to_id` set) — triage the parent only.
- Drop anything already in `SHOWN_IDS` or older than `LAST_SEEN_TS`.
- Drop pure status/heartbeat bot comments (e.g. "review in progress").

Tag each remaining comment with its source so the triage list reads clearly: `codex`, `claude[bot]`, `cursor`, or the human's login.

### 3c. Preview deploy (only if the repo has one)

Only when the PR has a preview deployment (a GitHub deployment / environment on the head commit, or a preview URL the repo's CLAUDE.md documents). Get the URL from the latest deployment status:

```bash
SHA=$(gh pr view "$PR_NUMBER" --json headRefOid -q .headRefOid)
DEP=$(gh api "repos/$REPO/deployments?sha=$SHA" --jq '.[0].id')
PREVIEW_URL=$(gh api "repos/$REPO/deployments/$DEP/statuses" --jq '.[0].environment_url')
```

Readiness: the preview deploy usually shows up as a PR check (watch it via `gh pr checks`), and once live the host answers HTTP. Confirm it's actually up before claiming so:

```bash
curl -s -o /dev/null -w '%{http_code}' --max-time 10 "$PREVIEW_URL" 2>/dev/null
```

A 2xx/3xx/401 means the env is serving (401 just means auth-gated — still up). Connection failure / 5xx means it's still deploying.

## Step 4: Triage new comments with the user

When a round surfaces new comments, present them as a numbered list — one line each, with the source, the file:line, a one-sentence summary, and a **recommended action**. The recommendation is your engineering read: `fix` (clear, correct finding), `skip` (false positive / not worth it — say why in a few words), or `discuss` (needs the user's call). Example shape:

```
New comments on PR #10559:
1. [codex] facade.py:212 — retry on 403 should cap attempts. → recommend FIX
2. [cursor] SettingsForm.tsx:88 — client regex is partial-match vs backend fullmatch. → recommend FIX
3. [claude[bot]] tools.py:140 — consider extracting helper. → recommend SKIP (cosmetic, not worth churn)
4. [alex] facade.py:60 — are we sure currency is in metadata? → recommend DISCUSS

Which to fix? (e.g. "1 fix, 2 fix, 3 skip, 4 leave")
```

Then **wait for the user's picks**. They reply in the terse form they always use (`1 fix, 2 skip, 3 fix`). Honor it exactly — including "skip" / "don't fix now" / "leave it". Don't relitigate a skip.

Skip this step entirely under `--auto-fix` (fix everything with judgment, note any you skip and why).

## Step 5: Apply the picked fixes

For each comment the user chose to fix:
1. Read the file at the path:line.
2. Apply the fix. If the comment contains a ` ```suggestion ` block, apply that diff directly.
3. Track `(comment_id, source, thread_node_id, status)` for the reply step.

If a fix turns out wrong or already-done on inspection, don't force it — track it as skipped with a reason and tell the user rather than committing a no-op.

## Step 6: Commit, push, reply, resolve

Stage only what you changed and push (guard against no-op — see mechanics reference). Then for each addressed **review-thread** comment:
- **Fixed:** reply `Fixed in <short-sha>` and resolve the thread (`resolveReviewThread` mutation).
- **Skipped:** reply with the reason, but **don't** resolve — leave it open so the reviewer can confirm or push back.

Codex's summary is an issue comment, not a thread — nothing to resolve there; it refreshes in place when CI re-runs.

Match the repo's git workflow: if the repo ships its own commit/push skill or script, prefer it. Otherwise a plain `git add … && git commit && git push` is fine.

## Step 7: Keep watching (default mode)

After acting, don't exit — go back to Step 3 and poll again on the interval. Update the watermark so handled comments don't reappear. Keep the user posted with short status lines ("CI still running, no new comments, deploy not up yet — checking again in 60s"), not walls of text.

**Stop the loop when** CI is green, there are no unresolved threads, and (if there's a preview and the user asked to verify) the preview is up and verification is done — or when the user says to stop. Report a short final summary: CI state, comments handled vs skipped, deploy URL.

## Step 8: Verify on the preview (when asked)

When the user wants the flow checked on the preview env ("check it on the preview", "do e2e"), and `PREVIEW_URL` is up: drive the actual flow, in the browser for UI changes, or curl the relevant `$PREVIEW_URL/api/...` endpoints the change touches. Report what you saw, with the concrete URL so the user can re-check.

## Notes

- This skill is repo-agnostic; the preview steps simply no-op when the repo has no preview deploys.
- It deliberately asks before fixing — that's the difference from `fix-codex-review`. If the user is clearly in "just clean it up" mode, suggest `--auto-fix` or that skill instead.
- If `resolveReviewThread` returns 403, the GH token needs `Contents: Read and Write` on the repo.
- Keep polite poll intervals; `gh pr checks --watch --interval 30` is the efficient way to block on CI rather than busy-looping.
