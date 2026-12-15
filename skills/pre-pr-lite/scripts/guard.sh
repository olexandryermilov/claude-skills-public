#!/usr/bin/env bash
# PreToolUse hook (matcher: Bash). blocks `gh pr create`, `gh pr ready` and the FIRST push of a
# branch until pre-pr-lite left a receipt. opt-in per repo: only repos with .pre-pr-lite.json.
# a hook, not an instruction: the model can forget a rule, the harness cannot.
# escape hatches: `touch /tmp/pre-pr-lite-allow-next` (one shot), `touch ~/.pre-pr-lite/off` (pause).
set -euo pipefail
input=$(cat)
cmd=$(printf '%s' "$input" | jq -r '.tool_input.command // ""')
cwd=$(printf '%s' "$input" | jq -r '.cwd // ""')
allow() { exit 0; }
deny() { jq -cn --arg r "$1" '{hookSpecificOutput:{hookEventName:"PreToolUse",permissionDecision:"deny",permissionDecisionReason:$r}}'; exit 0; }

[ "$(printf '%s' "$input" | jq -r '.tool_name // ""')" = Bash ] || allow
[ -n "$cmd" ] || allow
[ -f "$HOME/.pre-pr-lite/off" ] && allow
if [ -f /tmp/pre-pr-lite-allow-next ]; then rm -f /tmp/pre-pr-lite-allow-next; allow; fi

# heredoc bodies are text, not commands: strip them, then look for a push in what is left.
# (exempting any command that contains a heredoc would let `cat <<EOF ... EOF && git push` through)
cmd=$(printf '%s' "$cmd" | python3 -I -c '
import re, sys
out, tag = [], None
for line in sys.stdin.read().split("\n"):
    if tag is not None:
        if line.strip() == tag: tag = None
        continue
    out.append(line)
    m = re.search(r"<<-?\s*[\x27\"]?(\w+)[\x27\"]?", line)
    if m: tag = m.group(1)
print("\n".join(out))')
case "$cmd" in *--dry-run*|*--help*) allow ;; esac

# match only at a command position, so `grep "git push"` does not trip the gate
kind=$(printf '%s' "$cmd" | awk '
  BEGIN { RS = "[;\n]|&&|\\|\\||\\|" }
  { seg=$0; sub(/^[[:space:]]*/, "", seg); sub(/^\(+[[:space:]]*/, "", seg)
    if (seg ~ /^gh[[:space:]]+pr[[:space:]]+(create|ready)([^a-zA-Z0-9_-]|$)/) { print "pr"; exit }
    if (seg ~ /^git([[:space:]]+(-[Cc][[:space:]]+[^[:space:]]+|--[a-z-]+=[^[:space:]]+|--[a-z-]+|-[a-zA-Z]))*[[:space:]]+push([^a-zA-Z0-9_-]|$)/) { print "push"; exit } }')
[ -n "$kind" ] || allow

cwd=${cwd:-${CLAUDE_PROJECT_DIR:-$PWD}}
repo=$(git -C "$cwd" rev-parse --show-toplevel 2>/dev/null) || allow
[ -f "$repo/.pre-pr-lite.json" ] || allow            # opt-in per repo
branch=$(git -C "$repo" rev-parse --abbrev-ref HEAD)
case "$branch" in HEAD|main|master) allow ;; esac
# later pushes to a branch that already has an upstream are babysit-pr's job
# (only an upstream with the branch's own name counts: `git checkout -b feat/x origin/main` sets
# upstream origin/main, which is not a pushed branch)
if [ "$kind" = push ]; then
  up=$(git -C "$repo" rev-parse --abbrev-ref '@{upstream}' 2>/dev/null || true)
  [ -n "$up" ] && [ "${up#*/}" = "$branch" ] && allow
fi

here=$(cd "$(dirname "$0")" && pwd)
if bash "$here/receipt.sh" check "$repo" >/dev/null 2>&1; then allow; fi
deny "pre-pr-lite: no valid review receipt for \`$branch\`. run /pre-pr-lite first (scan, checks, reviewers, triage), then retry. one-shot bypass: touch /tmp/pre-pr-lite-allow-next"
