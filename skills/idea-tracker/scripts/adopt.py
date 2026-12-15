#!/usr/bin/env python3
"""
the easy button: adopt EXISTING work into an idea. finds your past claude
sessions for you (by keyword / branch / dir / recency) so you never hand-type
session ids. creates the idea if it doesn't exist yet.

two-step feel, one command:
  1. list candidates (no --pick): prints a numbered table, links nothing
  2. commit them (--pick 1,3,5  or  --all): links the chosen sessions

usage:
  adopt.py "idea title or slug" [--what "..."]
      [--grep TERM]        # match sessions whose prompts contain TERM (repeatable)
      [--branch B]         # match sessions on git branch B
      [--dir PATH]         # match sessions whose cwd contains PATH
      [--days N | --since YYYY-MM-DD]
      [--pick 1,3,5 | --all]
      [--pr URL] [--artifact PATH] [--kind KIND] [--note "..."]
      [--current]          # also link the session you're in right now

examples:
  adopt.py "search flow" --grep search --days 30            # show candidates
  adopt.py "search flow" --grep search --days 30 --pick 1,2 # link picks
  adopt.py PROJ-1234 --branch feature/PROJ-1234 --all       # link all on a branch
"""
import argparse
import lib


def matches(row, args) -> bool:
    if args.branch and (row.get("git_branch") or "") != args.branch:
        return False
    if args.dir and args.dir.lower() not in (row.get("project_dir") or "").lower():
        return False
    if args.since and (row.get("start") or "") < args.since:
        return False
    if args.grep:
        text = lib.session_text(row)
        if not all(g.lower() in text for g in args.grep):
            return False
    return True


def short(s, n):
    s = (s or "").replace("\n", " ")
    return s if len(s) <= n else s[: n - 1] + "…"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("idea")
    ap.add_argument("--what", default="")
    ap.add_argument("--grep", action="append", default=[])
    ap.add_argument("--branch")
    ap.add_argument("--dir")
    ap.add_argument("--days", type=int)
    ap.add_argument("--since")
    ap.add_argument("--pick")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--pr", action="append", default=[])
    ap.add_argument("--artifact", action="append", default=[])
    ap.add_argument("--kind", default="doc")
    ap.add_argument("--note", default="")
    ap.add_argument("--current", action="store_true")
    args = ap.parse_args()

    if args.days and not args.since:
        from datetime import datetime, timedelta
        args.since = (datetime.now() - timedelta(days=args.days)).strftime("%Y-%m-%d")

    # resolve or create the idea
    slug = lib.slugify(args.idea)
    if lib.idea_json_path(args.idea).exists():
        slug = args.idea
    created = False
    if not lib.idea_json_path(slug).exists():
        rec = lib.new_idea_record(args.idea, slug)
        rec["what"] = args.what
        rec["log"].append({"at": lib.today(), "text": "created (adopt)"})
        lib.ensure_repo()
        lib.save_idea(rec)
        created = True
    else:
        rec = lib.load_idea(slug)
    if created:
        print(f"created idea '{slug}'")

    linked_ids = {s.get("id") for s in rec.get("sessions", [])}

    # find candidate sessions (only when we have a filter or are picking)
    have_filter = any([args.grep, args.branch, args.dir, args.since])
    rows, source = lib.load_all_sessions()
    candidates = [r for r in rows
                  if r.get("session_id") not in linked_ids and matches(r, args)] if have_filter else []

    picked_rows = []
    if args.all:
        picked_rows = candidates
    elif args.pick:
        idxs = {int(x) for x in args.pick.replace(" ", "").split(",") if x}
        picked_rows = [c for i, c in enumerate(candidates, 1) if i in idxs]

    changed = []

    # link picked past sessions
    for row in picked_rows:
        meta = lib.session_meta(row["session_id"])
        rec["sessions"].append({
            "id": row["session_id"],
            "cwd": meta.get("cwd") or row.get("project_dir"),
            "branch": meta.get("branch") or row.get("git_branch"),
            "at": row.get("start") or lib.now_iso(),
            "via": "explicit",
        })
        if (row.get("git_branch")) and row["git_branch"] not in rec["branches"]:
            rec["branches"].append(row["git_branch"])
        changed.append(f"session {row['session_id'][:8]}")

    # current session
    if args.current:
        sess = lib.resolve_current_session()
        if sess.get("id") and sess["id"] not in {s.get("id") for s in rec["sessions"]}:
            rec["sessions"].append({
                "id": sess["id"], "cwd": sess.get("cwd"),
                "branch": sess.get("branch"), "at": lib.now_iso(), "via": "explicit",
            })
            changed.append(f"session {sess['id'][:8]} (current)")

    # prs + artifacts
    for url in args.pr:
        rec["artifacts"].append({"path": url, "kind": "pr", "note": args.note, "at": lib.today()})
        changed.append(f"pr {url}")
    for path in args.artifact:
        rec["artifacts"].append({"path": path, "kind": args.kind, "note": args.note, "at": lib.today()})
        changed.append(f"artifact {path}")

    if changed:
        lib.save_idea(rec)
        lib.commit(f"idea: adopt into {slug} — {', '.join(changed)}")
        print(f"{slug}: " + "; ".join(changed))
        return

    # nothing linked: this was a listing pass
    if created and not have_filter:
        print("idea created. add a filter to find sessions, e.g. --grep <term> --days 30")
        return
    if not have_filter:
        print("no filter given. use --grep/--branch/--dir/--days to find sessions, "
              "or link the current one with --current")
        return

    if not candidates:
        print(f"no matching sessions found (source: {source}).")
        return

    print(f"candidates for '{slug}' (source: {source}) — "
          f"rerun with --pick 1,3,5 or --all:\n")
    print(f"{'#':>3}  {'date':10}  {'branch':18}  {'dir':28}  prompt")
    for i, c in enumerate(candidates, 1):
        print(f"{i:>3}  {short(c.get('start'), 10):10}  "
              f"{short(c.get('git_branch'), 18):18}  "
              f"{short((c.get('project_dir') or '').split('/')[-1], 28):28}  "
              f"{short(c.get('first_prompt'), 60)}")


if __name__ == "__main__":
    main()
