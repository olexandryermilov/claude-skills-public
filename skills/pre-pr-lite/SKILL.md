---
name: pre-pr-lite
description: >-
  Pre-flight gate before opening a PR in a small repo: a deterministic diff scan against the
  repo's own written rules, the repo's real gates (lint, types, unit) run in parallel, three
  narrow reviewer subagents (project rules, privacy/auth, concurrency/idempotency), then a
  browser triage page where the user rules on every finding (Fix / Accept risk / Not an issue)
  before anything is pushed. A PreToolUse hook blocks the first push and `gh pr create` until
  the skill has left a receipt. Triggers on "pre-pr-lite", "is this ready for a PR", "open a
  PR", "ready to push", or a push blocked by the pre-pr-lite guard. Needs `.pre-pr-lite.json`
  in the repo root; without it, say so and stop.
argument-hint: "[--quick] [--skip-slow]"
allowed-tools: Bash, Read, Edit, Glob, Grep, Agent, AskUserQuestion
---

# pre-pr-lite

catch defects before the push, so they cost no CI wait, no bot comment, no second round.
generic version of a gate used on a work repo: same shape, no company specifics.

## the idea in four lines

1. a script reads the diff against rules the repo wrote down (no model, instant)
2. the repo's own gates run in parallel (lint, types, unit)
3. three narrow reviewers read the diff, one lens each
4. you rule on what is left in a browser page. nothing is pushed before that.

## setup

```bash
SKILL=<this skill dir>             # e.g. ~/.claude/skills/pre-pr-lite
TRIAGE=${TRIAGE:-$(dirname "$SKILL")/triage-ui}   # sibling skill
REPO=$(git rev-parse --show-toplevel)
[ -f "$REPO/.pre-pr-lite.json" ] || { echo "no .pre-pr-lite.json: copy an example from $SKILL"; exit 1; }
SLUG=$(basename "$(bash $SKILL/scripts/receipt.sh path $REPO)" .json)
WORK="${TMPDIR:-/tmp}/pre-pr-lite/$SLUG"; mkdir -p "$WORK"
```

## 1. collect

```bash
bash $SKILL/scripts/collect.sh "$WORK" "$REPO"
```

if `dirty: true`, the reviewers only see committed work. tell the user what is uncommitted and
ask before committing. never commit unasked. if `behind_base > 0`, say so: reviewing a stale
branch wastes the pass.

## 2. scan + 3. checks (same message, background)

```bash
python3 -I $SKILL/scripts/scan.py "$WORK"
bash $SKILL/scripts/checks.sh "$WORK" [--skip-slow]      # --skip-slow when running live
```

## 4. reviewers, parallel

spawn the three briefs in `references/reviewers.md` as subagents in ONE message. each writes
`$WORK/review-<name>.json`. skip with `--quick`.

if a reviewer cannot write its file (background subagents can lack write permission), it must
return the JSON array as its final message. save that text verbatim. the orchestrator never
authors or edits findings itself: a finding nobody independently produced is not a review.

## 5. merge + triage

```bash
python3 -I $SKILL/scripts/merge.py "$WORK"
python3 $TRIAGE/scripts/group.py "$WORK"
python3 $TRIAGE/scripts/server.py "$WORK"          # BACKGROUND, prints REVIEW_URL
open "http://127.0.0.1:$(cat $WORK/server_port.txt)/"
```

skip the page when there are no findings. wait until the user clicks Finish and says done, then
read `$WORK/decisions.json`. `block` findings start preset to Fix.

fix everything marked Fix as one coherent change, then re-run steps 2-3. Accept-risk notes go
into the PR description so reviewers see the call was deliberate.

## 6. receipt

```bash
bash $SKILL/scripts/receipt.sh write "$WORK"
```

only after triage is really done: the receipt is what unblocks the push hook. then ask before
pushing or creating the PR.

## the guard hook

`scripts/guard.sh` is a `PreToolUse` hook on `Bash`. it denies `gh pr create`, `gh pr ready` and
the first push of a branch until a valid receipt exists. later pushes pass (that is babysit-pr
territory). it is opt-in per repo through `.pre-pr-lite.json`.

why a hook and not a line in CLAUDE.md: an instruction can be forgotten mid-session, a hook
cannot. it is a reminder gate, not a security boundary. escape hatches: `touch
/tmp/pre-pr-lite-allow-next` (one shot), `touch ~/.pre-pr-lite/off` (pause).

settings.json:

```json
{"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "<skill dir>/scripts/guard.sh"}]}]}}
```

## writing rules for a repo

`.pre-pr-lite.json` has `checks` (name, cmd, slow?) and `rules` (see `scripts/scan.py` header for
`line_regex` and `companion`). copy rules out of the repo's AGENTS.md: if a rule is written
down and greppable, it belongs in the scan, not in a reviewer's attention. see
`example.pre-pr-lite.json` (from a small nutrition-tracker demo app).

## report

close with: counts per source, what you fixed, what the user accepted risk on, checks that failed.
