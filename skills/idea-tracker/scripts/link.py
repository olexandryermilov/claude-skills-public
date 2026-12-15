#!/usr/bin/env python3
"""
stamp context onto an idea: the current claude session, a branch, a worktree,
or an artifact you produced.

usage:
  link.py <slug>                             link the current session (+ its branch/cwd)
  link.py <slug> --session <id> [--session <id2> ...]   link specific PAST sessions by id
  link.py <slug> --pr <url> [--pr <url2> ...] [--note "..."]   attach pull request(s)
  link.py <slug> --branch feature/x          add a branch
  link.py <slug> --worktree /abs/path        add a worktree path
  link.py <slug> --artifact path --kind doc [--note "..."]
  link.py <slug> --keyword term              add a backfill keyword
  link.py <slug> --status active|paused|parked|shipped|dropped
  link.py <slug> --no-session                skip auto-linking the current session

flags combine. with NO flags at all it links the current session. if you pass
explicit flags (--session/--pr/--artifact/--branch/...) the current session is
NOT auto-linked unless you also pass a bare --session-current.
"""
import argparse
import lib


def add_unique(lst, val):
    if val and val not in lst:
        lst.append(val)
        return True
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("--session", action="append", default=[], metavar="ID",
                    help="link a specific past session by id (repeatable)")
    ap.add_argument("--session-current", action="store_true",
                    help="also link the current session when other flags are given")
    ap.add_argument("--pr", action="append", default=[], metavar="URL",
                    help="attach a pull request url (repeatable)")
    ap.add_argument("--branch")
    ap.add_argument("--worktree")
    ap.add_argument("--artifact")
    ap.add_argument("--kind", default="doc",
                    choices=["doc", "deck", "draft", "code", "link", "note", "pr"])
    ap.add_argument("--note", default="")
    ap.add_argument("--keyword")
    ap.add_argument("--status", choices=lib.STATUSES)
    ap.add_argument("--no-session", action="store_true")
    args = ap.parse_args()

    slug = lib.resolve_slug(args.slug)
    rec = lib.load_idea(slug)
    changed = []

    explicit_op = any([args.session, args.pr, args.branch, args.worktree,
                       args.artifact, args.keyword, args.status])

    def add_session(sess, via):
        already = any(s.get("id") == sess["id"] for s in rec["sessions"])
        if not already:
            rec["sessions"].append({
                "id": sess["id"],
                "cwd": sess.get("cwd"),
                "branch": sess.get("branch"),
                "at": lib.now_iso(),
                "via": via,
            })
            changed.append(f"session {sess['id'][:8]}")
        if add_unique(rec["branches"], sess.get("branch")):
            changed.append(f"branch {sess.get('branch')}")

    # link current session when no explicit op was given, or when asked to.
    link_current = (not args.no_session) and (not explicit_op or args.session_current)
    if link_current:
        sess = lib.resolve_current_session()
        if sess.get("id"):
            add_session(sess, "explicit")
        else:
            changed.append("(no current session resolved)")

    # link specific past sessions by id
    for sid in args.session:
        meta = lib.session_meta(sid)
        add_session(meta, "explicit")
        if not meta.get("found"):
            changed.append(f"(warn: {sid[:8]} not found in transcripts/index — linked anyway)")

    # attach PRs as artifacts of kind 'pr'
    for url in args.pr:
        rec["artifacts"].append({
            "path": url, "kind": "pr", "note": args.note, "at": lib.today(),
        })
        changed.append(f"pr {url}")

    if args.branch and add_unique(rec["branches"], args.branch):
        changed.append(f"branch {args.branch}")
    if args.worktree and add_unique(rec["worktrees"], args.worktree):
        changed.append(f"worktree {args.worktree}")
    if args.keyword and add_unique(rec["keywords"], args.keyword.lower()):
        changed.append(f"keyword {args.keyword}")
    if args.status:
        rec["status"] = args.status
        changed.append(f"status={args.status}")
    if args.artifact:
        rec["artifacts"].append({
            "path": args.artifact,
            "kind": args.kind,
            "note": args.note,
            "at": lib.today(),
        })
        changed.append(f"artifact {args.artifact}")

    if not changed:
        print("nothing to link (already up to date)")
        return

    lib.save_idea(rec)
    lib.commit(f"idea: link {slug} — {', '.join(changed)}")
    print(f"{slug}: " + "; ".join(changed))


if __name__ == "__main__":
    main()
