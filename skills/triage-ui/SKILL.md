---
name: triage-ui
description: >-
  Shared building blocks for interactive human-in-the-loop triage skills: a local
  same-origin web server that renders a list of items with configurable decision buttons
  (Fix/Ignore, Approve/Decline, Keep/Drop, …) + per-item notes and autosaves choices to
  disk, plus a theme-clustering helper. This is INTERNAL plumbing used by other skills
  (e.g. pr-comment-triage, audit-ai-reviewer) — it is not usually invoked on its own.
  Reach for it when building a new skill that needs "show the user a batch of things, let
  them rule on each one in a browser, then act on the saved decisions."
---

# triage-ui (shared core)

Two scripts and one data contract that any "let the user rule on a batch of items in a
browser, then act on it" skill can reuse. The design goal: a calling skill only has to
(1) produce `units.json` describing the things to triage and what the buttons mean, and
(2) read back `decisions.json` to act — never re-implement the server, persistence, or
clustering.

## Why a local server (not a static HTML file)

A `file://` page can't write the user's choices anywhere. By serving the page FROM the
server, the page and its `/save` endpoint are same-origin, so the browser's `fetch` needs
no CORS or auth. Saves are atomic (`.tmp`+rename), and every `GET /` re-injects the saved
decisions, so reloads — and resuming in a later turn — restore exactly where the user was.

## The data contract

A caller works in a scratch `<dir>` (use the session scratchpad, never the repo):

1. Write `<dir>/units.json` — the candidate items (see `scripts/group.py` header for the
   full schema). Each unit has a `label` (used for clustering + as the card title), an
   optional `kind`, optional `clusterable`/`badges`, and a `member` object that is passed
   through **verbatim** — put any data your action step needs (ids, paths, thread ids) on
   `member`; the server renders `member.heading`/`member.body`/`member.subnotes` and
   ignores the rest.
2. Optionally write `<dir>/ui.json` — `{title, link, intro, options, note_placeholder}`.
   `options` defines the decision buttons, e.g.
   `[{"id":"fix","label":"✓ Fix","color":"#1a7f37"},{"id":"ignore","label":"✕ Ignore","color":"#9a6700"}]`.
   Omit it to get default Approve/Decline.
3. Cluster + assemble: `python3 ~/.claude/skills/triage-ui/scripts/group.py <dir>`
   (add `--no-group` to keep one card per unit). Writes `<dir>/items.json`.
4. Serve (in the BACKGROUND so it survives across turns):
   `python3 ~/.claude/skills/triage-ui/scripts/server.py <dir>` — prints `REVIEW_URL=...`
   and writes `<dir>/server_port.txt`. Open it: `open "http://127.0.0.1:$(cat <dir>/server_port.txt)/"`.
5. Wait for the user to click **Finish** and say they're done, then read
   `<dir>/decisions.json` → `{ "decisions": {"<item id>": {"decision":"<option id>","note":"…"}}, "done": true }`
   and act. Map item ids back to `members` via `items.json`.

## Pre-seeding rulings

If a unit has a `preseed` field (`{"decision":"…","note":"…"}`) it is carried onto the
item and shown pre-filled; the user just confirms or changes it. Saved decisions always
win over preseed. Useful when a later run should start from an earlier pass's answers.

## Cleanup

Kill the background server (the PID bound to the port in `<dir>/server_port.txt`) when
done. Leave `<dir>` so a re-run can resume from the saved `decisions.json`.
