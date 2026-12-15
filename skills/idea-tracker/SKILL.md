---
name: idea-tracker
description: Park ideas and keep them alive across days. Stores each idea as a folder in the local ~/ideas git repo (IDEA.md + any drafts/decks/design docs) and tracks everything tied to it — the claude session ids you worked in, git branches/worktrees, and artifacts you produced — plus a dated log so resuming is one command. Use whenever the user wants to save/park an idea, start or resume work on an idea, log where they left off, attach a branch or artifact to an idea, or list what they're tracking. Triggers: "new idea", "save this as an idea", "park this", "i'm working on <idea>", "resume <idea>", "log for <idea>", "attach this to <idea>", "what ideas am i tracking", "my ideas".
---

# idea tracker

a lightweight tracker for ideas you work on over multiple days. each idea is a
folder in the local git repo `~/ideas` with an `idea.json` (source of truth), a
rendered `IDEA.md` (human view), and any artifacts you make (drafts, decks,
design docs). git history is the durable record. **local only — never push.**

scripts live at `~/.claude/skills/idea-tracker/scripts/` and are plain stdlib
python3 (run them with `python3 <script>.py`). every mutating command commits
to `~/ideas` automatically.

## when to use which command

run scripts from the scripts dir (they import `lib.py` from there):

    cd ~/.claude/skills/idea-tracker/scripts

- **new idea** — user says "new idea: X" / "save this as an idea" / "park this":
  `python3 new.py "title" [--what "one-liner"] [--tags a,b] [--keywords x,y]`
  title words (>=4 chars) auto-seed keywords for backfill matching.

- **start / resume an idea** — "i'm working on X" / "resume X":
  first `python3 show.py <slug>` to reload the description, log, branches, and
  artifacts, then read that back to the user so they have context. then
  `python3 link.py <slug>` to stamp the current session onto it. keep working.

- **link context** — as you produce things during a work session:
  - link current session (auto): `python3 link.py <slug>`
  - a branch: `python3 link.py <slug> --branch feature/x`
  - a worktree: `python3 link.py <slug> --worktree /abs/path`
  - an artifact you wrote: `python3 link.py <slug> --artifact <path> --kind doc|deck|draft|code|link|note [--note "..."]`
    (put artifacts inside the idea folder `~/ideas/<slug>/` when you can, so they
    version together; a repo-relative or absolute path both work)
  - a pull request: `python3 link.py <slug> --pr <url> [--note "PR #123"]`
  - change status: `python3 link.py <slug> --status active|paused|parked|shipped|dropped`

- **add EXISTING work retroactively (easy path)** — user says "add my earlier
  sessions / this PR / these files to idea X". you don't have to have been using
  the tracker while you did the work. use `adopt.py` — it finds the sessions FOR
  you so nobody hand-types session ids:

      # 1. show candidate past sessions (prints a numbered table, links nothing)
      python3 adopt.py "idea title or slug" --grep <term> --days 30
      #    other filters: --branch <b>  --dir <path-substr>  --since YYYY-MM-DD
      # 2. link the ones the user wants
      python3 adopt.py "idea title or slug" --grep <term> --days 30 --pick 1,3,5
      #    or --all to take every candidate

  the recommended flow: run step 1, show the user the numbered list, let them say
  which numbers, then run step 2 with `--pick`. `adopt.py` creates the idea if it
  doesn't exist (`--what "..."` to set the description). it also takes
  `--pr <url>`, `--artifact <path> --kind <k>`, and `--current` (link the session
  you're in now) in the same call.

  lower-level alternative (when you already know exact ids): `link.py <slug>
  --session <id> [--session <id2> ...] --pr <url> --artifact <path>`. cwd/branch
  are pulled from each session's transcript, or session-index's archive if the
  transcript was pruned. passing explicit flags does NOT auto-link the current
  session unless you add `--session-current`.

- **log progress** — end of a work burst / "log for X: ...":
  `python3 log.py <slug> "what you did / where you left off"`
  do this before you stop so tomorrow's resume has a breadcrumb.

- **list** — "what am i tracking" / "my ideas":
  `python3 list.py [--status active]` — prints a table and regenerates
  `~/ideas/README.md`.

## slug resolution

commands accept an exact slug, a title (auto-slugified), or a unique substring
of a slug/name. ambiguous matches error out and list the candidates. get slugs
from `list.py`.

## hybrid tracking (explicit + automatic)

you tag things explicitly with `link.py` while working. separately, an hourly
cron (`backfill.py`) cross-references session-index data and auto-links sessions
you forgot to tag — matched by git branch or by keyword/slug appearing in the
session's prompts. auto-links are marked `via: auto` (explicit ones are
`via: explicit`) so you can tell them apart and prune. a session that matches
more than one idea is written to `~/ideas/backfill.log` for manual resolution,
never auto-linked.

- install the cron once: `bash install-cron.sh` (runs hourly at :30).
- run it by hand any time: `python3 backfill.py [--dry-run] [--since YYYY-MM-DD]`
- backfill prefers session-index's `sessions.jsonl`; if that hasn't been built
  yet it falls back to scanning `~/.claude/projects` transcripts directly.

## notes

- resolving "the current session": `lib.resolve_current_session()` keys on cwd —
  it picks the newest live transcript under `~/.claude/projects/<cwd-slug>/`,
  falling back to `~/.harbar/sessions/`. if it can't resolve (e.g. run outside a
  session), `link.py` still records branches/artifacts, just no session id.
- `IDEA.md` is generated from `idea.json` on every write — don't hand-edit it;
  edit via the commands.
- override the repo location with `IDEAS_DIR=/path` (defaults to `~/ideas`).
