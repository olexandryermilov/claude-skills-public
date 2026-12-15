#!/usr/bin/env python3
"""
auto-link claude sessions to ideas that you forgot to tag.

source of sessions (in priority order):
  1. session-index's sessions.jsonl (already produced hourly) — preferred, cheap
  2. fallback: scan ~/.claude/projects transcripts directly (if session-index
     hasn't run yet)

matching rules for a session not already linked to ANY idea:
  - its git_branch is in an idea's `branches`, OR
  - its first prompt / prompt sample contains an idea's slug / a keyword
    (case-insensitive, word-boundary)
only single-idea matches are auto-linked. a session matching >1 idea is written
to backfill.log for manual resolution — never auto-linked (avoids mislinks).

usage:
  backfill.py [--dry-run] [--since 2026-06-01]
runs from cron hourly; commits new links with via: auto.
"""
import argparse
import re
import lib

LOG = lib.IDEAS_DIR / "backfill.log"


def word_hit(needle: str, haystack: str) -> bool:
    return re.search(r"(?<![a-z0-9])" + re.escape(needle.lower()) + r"(?![a-z0-9])",
                     haystack) is not None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--since", help="only sessions starting on/after YYYY-MM-DD")
    args = ap.parse_args()

    ideas = lib.load_all()
    if not ideas:
        print("no ideas to backfill against")
        return

    linked_ids = set()
    for rec in ideas:
        for s in rec.get("sessions", []):
            if s.get("id"):
                linked_ids.add(s["id"])

    rows, source = lib.load_all_sessions()

    matched = {}      # slug -> list of session rows to add
    ambiguous = []    # (session_id, [slugs])

    for row in rows:
        sid = row.get("session_id")
        if not sid or sid in linked_ids:
            continue
        if args.since and (row.get("start") or "") < args.since:
            continue
        text = lib.session_text(row)
        branch = (row.get("git_branch") or "").strip()

        hits = []
        for rec in ideas:
            slug = rec["slug"]
            if branch and branch in rec.get("branches", []):
                hits.append(slug)
                continue
            terms = set(rec.get("keywords", [])) | {slug.replace("-", " "), slug}
            if any(word_hit(t, text) for t in terms if t):
                hits.append(slug)
        hits = list(dict.fromkeys(hits))

        if len(hits) == 1:
            matched.setdefault(hits[0], []).append(row)
        elif len(hits) > 1:
            ambiguous.append((sid, hits))

    # apply
    added = 0
    logbuf = [f"[{lib.now_iso()}] backfill via {source}: "
              f"{len(rows)} sessions, {len(linked_ids)} already linked"]
    for slug, sess_rows in matched.items():
        rec = next(r for r in ideas if r["slug"] == slug)
        for row in sess_rows:
            rec["sessions"].append({
                "id": row["session_id"],
                "cwd": row.get("project_dir"),
                "branch": row.get("git_branch"),
                "at": row.get("start") or lib.now_iso(),
                "via": "auto",
            })
            added += 1
            logbuf.append(f"  + {slug} <- {row['session_id'][:8]} "
                          f"(branch={row.get('git_branch')})")
        if not args.dry_run:
            lib.save_idea(rec)

    for sid, slugs in ambiguous:
        logbuf.append(f"  ? {sid[:8]} ambiguous: {', '.join(slugs)} (not linked)")

    print("\n".join(logbuf))
    if args.dry_run:
        print(f"[dry-run] would add {added} auto-links; {len(ambiguous)} ambiguous")
        return

    lib.ensure_repo()
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write("\n".join(logbuf) + "\n")
    if added:
        lib.commit(f"idea: backfill {added} auto-linked sessions")
    print(f"added {added} auto-links; {len(ambiguous)} ambiguous left for review")


if __name__ == "__main__":
    main()
