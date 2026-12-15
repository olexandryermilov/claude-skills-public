---
name: yagni-review
description: Review code for necessity — dead code, duplication of existing helpers, speculative abstractions, and defensive handling of edge cases that can't happen. Reports numbered, evidence-backed findings; only applies them when asked (--fix or "fix N,M"). Use when the user asks "is all this code needed", "review for over-engineering", "yagni review", "check for unnecessary code / dead code / duplication", "did I over-engineer this", or wants a necessity pass on a diff, PR, file, or directory. Distinct from /code-review (correctness bugs) and /simplify (auto-applies fixes) — this one only questions whether the code should exist, and never edits without an explicit go.
argument-hint: [PR number | file/dir path] [--fix]
user-invocable: true
---

# yagni-review

Find code that shouldn't exist. Report it. Only delete it when told to.

## workflow

1. **resolve the target** from the argument:
   - no argument → the working diff: `git diff HEAD` plus untracked files (`git status --porcelain`). If the working tree is clean, diff the current branch against the default branch (`git diff $(git merge-base HEAD origin/master 2>/dev/null || git merge-base HEAD origin/main)...HEAD`). If that's empty too, say there's nothing to review and stop.
   - a number or PR URL → `env -u GITHUB_TOKEN gh pr diff <n>` (check out the branch first if the review needs repo-wide grepping in that state; usually reviewing from the current checkout is fine since evidence lives on master too).
   - a file or directory path → review that code in full, not a diff.

2. **spawn the reviewer.** Launch the `yagni-reviewer` agent (Agent tool, `subagent_type: yagni-reviewer`) with:
   - the target description (diff content or paths — pass the diff inline if it's under ~400 lines, otherwise tell the agent the ref/PR to diff itself)
   - the repo root, and a reminder that it reviews the diff AGAINST the existing codebase, both directions: does the repo already have what the diff adds (reuse/extend instead), and does the diff obsolete existing code (flag it for deletion even in unchanged files)
   - a reminder that it must return findings in its numbered format with evidence and confidence

3. **present the findings** to the user as a numbered list, one line per finding with `file:line`, the claim, and the evidence in a short sentence. Keep the agent's confidence labels. End with the totals line. If the agent found nothing, say so and stop — don't invent findings to look useful.

4. **apply only on request:**
   - `--fix` was passed → apply all high-confidence findings, list medium ones as skipped, and show what changed.
   - user replies "fix 1,3" / "apply all" → apply those.
   - after applying, run the project's typecheck/build if one is obvious (package.json scripts, sbt, etc.) and report the result. Do not commit.

## rules

- never edit files in step 1–3. This skill's whole value over /simplify is the human gate.
- findings without evidence don't get shown — if the agent returns "unverified suspicion" items, put them in a separate short "suspicions (unverified)" section at the bottom or drop them if weak.
- when applying a deletion, also remove what it orphans (now-unused imports, the test that only tested the deleted branch).
