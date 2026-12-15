# reviewer briefs

three narrow reviewers beat one broad one: each has one lens, so none dilutes the others.
run them as parallel subagents in one message. each gets: the repo root, `$WORK/diff.patch`,
`$WORK/context.json`, the repo's AGENTS.md / CLAUDE.md, and its brief below. each writes one file
and returns only a count.

## contract (all reviewers)

write `$WORK/review-<name>.json`, a JSON array. empty array if nothing real.

```json
[{"severity": "block|warn|info", "title": "<=90 chars, the defect", "detail": "why it is wrong and what input triggers it",
  "file": "src/...", "line": 42, "evidence": "the exact line or call", "rule": "<short slug>"}]
```

rules for every reviewer:
- report only defects introduced by this diff. read the changed files in full, not just the hunks.
- every finding needs a concrete trigger: an input, a state or a sequence of calls. no "might", no style.
- `block` = wrong data, leaked data, duplicated writes. `warn` = wrong in an edge case. `info` = worth a comment.
- at most 6 findings. quality over count.
- do not edit any file.

## 1. project-rules

lens: the repo's own written rules (AGENTS.md, CLAUDE.md, docs/). read them first.
check every rule against the diff. typical ones: arithmetic type (Decimal vs number), null meaning
unknown, where mutations must happen (locks, versions), docs that must be updated, test layers required.

## 2. privacy-and-auth

lens: who can see or change what. in a multi-account app, every read and write must be scoped to
the caller. check: lookups by id without an owner filter, ids taken from the request body, shared vs
private data crossing, csrf/auth on new routes, secrets in code or logs, PII in logs.

## 3. concurrency-and-idempotency

lens: what happens when the same request arrives twice or two requests interleave.
check: double submit from the UI, retries after a lost response, read-then-write without a lock or
version check, loops that write one row at a time without a transaction, missing replay keys on
endpoints that the codebase already protects elsewhere. compare with how sibling endpoints do it.
