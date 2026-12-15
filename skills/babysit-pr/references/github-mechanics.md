# GitHub PR mechanics for babysit-pr

The exact `gh` commands for fetching comments, mapping threads, replying, and resolving.
These are battle-tested (adapted from the `fix-codex-review` flow) — the GraphQL
placeholders below MUST be substituted with real values before running, or the query
silently returns nothing.

Throughout: substitute `{owner}`, `{repo}`, and `<PR_NUMBER>` with real values
(`REPO` from `gh repo view --json nameWithOwner` splits into owner/repo).

## Table of contents
1. Fetch issue comments (codex summary, top-level bot comments)
2. Fetch review comments (inline, bot + human)
3. Thread map + resolved status (GraphQL, paginated)
4. Filter to actionable + new
5. Reply and resolve
6. Commit/push guard
7. CI + deploy polling

---

## 1. Issue comments

Codex posts a single summary comment that updates in place; claude[bot]/cursor sometimes
post top-level summaries here too.

```bash
# All issue comments with author + type
gh api repos/{owner}/{repo}/issues/<PR_NUMBER>/comments --paginate \
  --jq '.[] | {id, body, user: .user.login, user_type: .user.type, updated_at}'

# Codex summary specifically (marker in body)
gh api repos/{owner}/{repo}/issues/<PR_NUMBER>/comments --paginate \
  --jq '[.[] | select(.body | contains("codex-cli-review-comment"))] | sort_by(.updated_at) | last'
```

If the codex summary says `No issues found.`, codex is clean.

## 2. Review comments (inline)

Human inline comments and most bot inline findings. These belong to review threads.

```bash
gh api repos/{owner}/{repo}/pulls/<PR_NUMBER>/comments --paginate \
  --jq '.[] | {id, path, line, start_line, body, user: .user.login, user_type: .user.type, in_reply_to_id, created_at, updated_at, subject_type}'
```

Author logins you'll see as bots: `claude[bot]`, `chatgpt-codex-connector[bot]` (codex),
`cursor` / `cursor[bot]`, `github-actions[bot]`. Everything else with `user_type == "User"`
is a human reviewer.

## 3. Thread map + resolved status (GraphQL, paginated)

Build `RESOLVED_IDS` (comment db ids in resolved threads → skip) and `THREAD_MAP`
(`databaseId:threadNodeId` for unresolved → used to resolve after fixing). PRs can exceed
100 threads, so paginate.

```bash
RESOLVED_IDS=""
THREAD_MAP=""
HAS_NEXT="true"
END_CURSOR=""

while [ "$HAS_NEXT" = "true" ]; do
  if [ -z "$END_CURSOR" ]; then CURSOR_ARG=""; else CURSOR_ARG=", after: \"$END_CURSOR\""; fi

  RESULT=$(gh api graphql -f query='
  {
    repository(owner: "{owner}", name: "{repo}") {
      pullRequest(number: <PR_NUMBER>) {
        reviewThreads(first: 100'"${CURSOR_ARG}"') {
          pageInfo { hasNextPage endCursor }
          nodes {
            id
            isResolved
            comments(first: 100) { nodes { databaseId } }
          }
        }
      }
    }
  }')

  PAGE_RESOLVED=$(echo "$RESULT" | jq -r '.data.repository.pullRequest.reviewThreads.nodes[] | select(.isResolved) | .comments.nodes[].databaseId')
  RESOLVED_IDS="$RESOLVED_IDS $PAGE_RESOLVED"

  PAGE_MAP=$(echo "$RESULT" | jq -r '.data.repository.pullRequest.reviewThreads.nodes[] | select(.isResolved | not) | .id as $tid | .comments.nodes[] | "\(.databaseId):\($tid)"')
  THREAD_MAP="$THREAD_MAP $PAGE_MAP"

  HAS_NEXT=$(echo "$RESULT" | jq -r '.data.repository.pullRequest.reviewThreads.pageInfo.hasNextPage')
  END_CURSOR=$(echo "$RESULT" | jq -r '.data.repository.pullRequest.reviewThreads.pageInfo.endCursor')
done
```

> Substitute `{owner}`, `{repo}`, `<PR_NUMBER>` literally into the query string above.
> Leaving them as placeholders is the #1 cause of "the query returns nothing".

## 4. Filter to actionable + new

Skip a review comment if any of:
- its db id is in `RESOLVED_IDS` (resolved thread — authoritative "handled")
- `in_reply_to_id` is set (it's a reply; triage the parent)
- its db id is in `SHOWN_IDS` (already triaged this session)
- `updated_at` <= `LAST_SEEN_TS` (already seen before the watermark)
- it's a pure status/heartbeat bot comment with nothing actionable

## 5. Reply and resolve

```bash
# Reply to a review-thread comment
gh api repos/{owner}/{repo}/pulls/<PR_NUMBER>/comments/<COMMENT_ID>/replies -f body="Fixed in ${COMMIT_SHA}"

# Resolve its thread (guard against a missing mapping)
THREAD_NODE_ID=$(echo "$THREAD_MAP" | tr ' ' '\n' | grep "^${COMMENT_ID}:" | cut -d: -f2)
if [ -n "$THREAD_NODE_ID" ]; then
  gh api graphql -f query='mutation { resolveReviewThread(input: {threadId: "'"$THREAD_NODE_ID"'"}) { thread { isResolved } } }'
fi
```

For **skipped** comments: reply with the reason, do NOT resolve — leave the thread open.

## 6. Commit/push guard

```bash
git add <file1> <file2> ...
if git diff --cached --quiet; then
  COMMIT_SHA=$(git rev-parse --short HEAD)   # nothing to commit; reuse current head for replies
else
  git commit -m "Address PR review feedback"
  git push
  COMMIT_SHA=$(git rev-parse --short HEAD)
fi
```

## 7. CI + deploy polling

```bash
# One-shot CI status
gh pr checks "$PR_NUMBER"

# Block on CI efficiently (don't busy-loop)
gh pr checks "$PR_NUMBER" --watch --interval 30

# preview readiness (PREVIEW_URL from the PR's deployment status, see SKILL.md 3c)
curl -s -o /dev/null -w '%{http_code}' --max-time 10 "$PREVIEW_URL"
# 2xx/3xx/401 → up (401 = auth-gated but serving). connection error/5xx → still deploying.
```
