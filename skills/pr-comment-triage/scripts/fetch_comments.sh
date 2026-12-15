#!/bin/bash
# Fetch a PR's UNRESOLVED review threads (human + bot) plus bot review-summary findings.
# Usage: fetch_comments.sh <pr-number> <out-dir> [owner/repo]
# Writes <out-dir>/threads.json  ->  { "pr":N, "repo":"o/r", "threads":[...], "summaries":[...] }
set -euo pipefail
PR="$1"; OUT="$2"; REPO="${3:-$(gh repo view --json nameWithOwner -q .nameWithOwner)}"
OWNER="${REPO%%/*}"; NAME="${REPO##*/}"
mkdir -p "$OUT"

# --- unresolved review threads (these are resolvable + replyable) ---
gh api graphql -f owner="$OWNER" -f name="$NAME" -F pr="$PR" -f query='
query($owner:String!,$name:String!,$pr:Int!){
  repository(owner:$owner,name:$name){
    pullRequest(number:$pr){
      reviewThreads(first:100){
        nodes{
          id isResolved isOutdated
          comments(first:30){ nodes{
            databaseId author{login} body path line originalLine diffHunk
          }}
        }
      }
    }
  }
}' > "$OUT/_threads_raw.json"

# keep only unresolved; flatten to {threadId, resolvable, path, line, author, title, body, comments[]}
jq '{
  threads: [ .data.repository.pullRequest.reviewThreads.nodes[]
    | select(.isResolved==false)
    | {
        threadId: .id, resolvable: true, outdated: .isOutdated,
        path: (.comments.nodes[0].path // null),
        line: (.comments.nodes[0].line // .comments.nodes[0].originalLine // null),
        author: (.comments.nodes[0].author.login // "unknown"),
        firstCommentId: (.comments.nodes[0].databaseId // null),
        title: ((.comments.nodes[0].body // "") | gsub("\n";" ") | .[0:90]),
        body: (.comments.nodes[0].body // ""),
        replies: [ .comments.nodes[1:][] | {author:(.author.login//"?"), body} ]
      } ]
}' "$OUT/_threads_raw.json" > "$OUT/_threads.json"

# --- bot review-summary findings (non-inline; e.g. Codex/Claude top-level reviews). Not resolvable. ---
BOTS='["github-actions[bot]","chatgpt-codex-connector","codex[bot]","cursor[bot]","claude[bot]"]'
gh api --paginate "repos/$REPO/pulls/$PR/reviews" 2>/dev/null | jq -s 'add' > "$OUT/_reviews.json" || echo '[]' > "$OUT/_reviews.json"
jq --argjson bots "$BOTS" '{
  summaries: [ .[]
    | select((.user.login) as $u | $bots | index($u))
    | select((.body // "") | length > 0)
    | select((.body // "") | test("Superseded by newer review")|not)
    | {resolvable:false, author:.user.login,
       title:((.body|gsub("\n";" "))[0:90]), body:.body, submittedAt:.submitted_at} ]
  | (group_by(.author) | map(sort_by(.submittedAt) | last))   # newest summary per bot
}' "$OUT/_reviews.json" > "$OUT/_summaries.json"

jq -n --argjson t "$(cat "$OUT/_threads.json")" --argjson s "$(cat "$OUT/_summaries.json")" \
      --arg pr "$PR" --arg repo "$REPO" \
  '{pr:($pr|tonumber), repo:$repo, threads:$t.threads, summaries:$s.summaries}' > "$OUT/threads.json"

rm -f "$OUT/_threads_raw.json" "$OUT/_threads.json" "$OUT/_reviews.json" "$OUT/_summaries.json"
echo "wrote $OUT/threads.json  (unresolved threads: $(jq '.threads|length' "$OUT/threads.json"), bot summaries: $(jq '.summaries|length' "$OUT/threads.json"))"
