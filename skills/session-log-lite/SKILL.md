---
name: session-log-lite
description: >-
  Write a short decision log for the current Claude Code session: the intent, the decisions and
  why, the rejected alternatives, and what is still open, in about 25 lines. Optionally post it as a
  comment on the pull request. Use for "session log", "what did we decide", "write up this session",
  "log the decisions", or when a PR should carry the reasoning that the diff cannot show.
argument-hint: "[--pr <number>] [--session-id <uuid>]"
allowed-tools: Bash, Read
---

# session-log-lite

a diff shows what the code became. it cannot show what it almost became, or why the obvious
approach was wrong. that reasoning lives in the conversation and disappears when the session ends,
so reviewers re-argue settled questions and the next session rediscovers dead ends.

this skill turns the session into about 25 lines that travel with the PR.

## 0. ask before posting

if the log is meant for a PR, ask first: post it, show it to me first, or skip. honour the answer
and do not ask twice. skip the question when the user only wants it printed in chat.

## 1. find the session id

the scratchpad directory in your system prompt ends in the session uuid:
`/private/tmp/.../<session-uuid>/scratchpad`. pass it as `--session-id`. without it the script
falls back to the newest transcript of the project, which is wrong when two windows are open.
`python3 <skill-dir>/extract.py --list` lists candidates.

## 2. extract the digest

```bash
DIGEST=$(mktemp -t session-digest)
python3 <skill-dir>/extract.py --session-id <uuid> > "$DIGEST"
```

the digest holds what the user asked, what the assistant said, and which files and commands it
touched. tool output is dropped. a long session keeps its start and its end.

## 3. write the log

read the digest and write exactly these four sections, plain and short, newest decision last:

- **intent:** what was asked and why, two lines
- **decisions:** one line each: the choice, then the reason that forced it
- **rejected:** each alternative that was considered or tried and dropped, with the reason
- **open:** what was not verified or not done, stated as a fact

rules: only things that are in the digest. no praise, no recap of the code, no step-by-step history.
a decision without a reason does not belong in the log. keep it under 25 lines.

## 4. deliver

print the log. if the user chose to post it:

```bash
gh pr comment <number> --body-file <log-file>
```

never post without the answer from step 0.
