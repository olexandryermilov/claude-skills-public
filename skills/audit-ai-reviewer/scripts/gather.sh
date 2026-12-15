#!/bin/bash
# Discover the PRs that triggered a CI AI reviewer, then extract its findings into units.
# Usage: gather.sh <dir> [workflow-file] [repo] [bot-login] [since-ISO-date]
#   defaults: workflow=migration-ai-review.yml  repo=current  bot=github-actions[bot]  since=(none)
# Writes <dir>/units.json + <dir>/ui.json (then run triage-ui/scripts/group.py + server.py).
set -euo pipefail
DIR="$1"
WF="${2:-migration-ai-review.yml}"
REPO="${3:-$(gh repo view --json nameWithOwner -q .nameWithOwner)}"
BOT="${4:-github-actions[bot]}"
SINCE="${5:-}"
mkdir -p "$DIR"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "discovering PRs that triggered '$WF' in $REPO ..."
# every run of the workflow that actually executed (conclusion=success); optionally since a date
FILTER='.[] | select(.conclusion=="success")'
[ -n "$SINCE" ] && FILTER="$FILTER | select(.createdAt >= \"$SINCE\")"
# portable (macOS bash 3.2 has no mapfile): read newline-delimited branches into an array
BRANCHES=()
while IFS= read -r br; do [ -n "$br" ] && BRANCHES+=("$br"); done < <(
  gh run list --repo "$REPO" --workflow "$WF" --limit 300 \
    --json headBranch,conclusion,createdAt -q "[$FILTER | .headBranch] | unique | .[]")

if [ "${#BRANCHES[@]}" -eq 0 ]; then
  echo "no successful runs of '$WF' found (is the workflow file name right? try the .yml file name)"; exit 1
fi

# map each branch to its newest PR (any state)
PRS=()
for br in "${BRANCHES[@]}"; do
  n=$(gh pr list --repo "$REPO" --state all --head "$br" --json number,createdAt \
        -q 'sort_by(.createdAt) | last | .number' 2>/dev/null || true)
  [ -n "$n" ] && [ "$n" != "null" ] && PRS+=("$n")
done
# dedup
PRS=($(printf '%s\n' "${PRS[@]}" | sort -un))
echo "triggering PRs: ${PRS[*]}"
[ "${#PRS[@]}" -eq 0 ] && { echo "no PRs resolved from the triggering branches"; exit 1; }

python3 "$HERE/gather_comments.py" "$DIR" "$REPO" "$BOT" "${PRS[@]}"
