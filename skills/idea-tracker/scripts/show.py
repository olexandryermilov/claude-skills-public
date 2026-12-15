#!/usr/bin/env python3
"""
dump one idea for resuming work: description, log, linked sessions, branches,
artifacts (with existence check).

usage:
  show.py <slug> [--json]
"""
import argparse
from pathlib import Path
import lib


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    slug = lib.resolve_slug(args.slug)
    rec = lib.load_idea(slug)

    if args.json:
        import json
        print(json.dumps(rec, indent=2, ensure_ascii=False))
        return

    print(f"# {rec['name']}  [{rec['status']}]")
    print(f"slug: {rec['slug']}   created: {rec['created']}   updated: {rec['updated']}")
    if rec.get("tags"):
        print(f"tags: {', '.join(rec['tags'])}")
    print()
    print("## what")
    print(rec.get("what") or "(no description)")
    print()

    if rec.get("branches"):
        print("## branches")
        for b in rec["branches"]:
            print(f"  - {b}")
        print()
    if rec.get("worktrees"):
        print("## worktrees")
        for wt in rec["worktrees"]:
            exists = "ok" if Path(wt).exists() else "MISSING"
            print(f"  - {wt} [{exists}]")
        print()

    if rec.get("sessions"):
        print("## sessions")
        for s in rec["sessions"]:
            print(f"  - {s.get('id')}  {s.get('branch') or '-'}  "
                  f"{s.get('cwd') or '-'}  {s.get('at', '')} [{s.get('via', '')}]")
        print()

    if rec.get("artifacts"):
        print("## artifacts")
        for a in rec["artifacts"]:
            p = a.get("path", "")
            kind = a.get("kind", "doc")
            note = f" — {a['note']}" if a.get("note") else ""
            if kind in ("pr", "link") or p.startswith(("http://", "https://")):
                print(f"  - [{kind}] {p}{note}")
            else:
                fp = p if p.startswith("/") else str(lib.IDEAS_DIR / p)
                exists = "ok" if Path(fp).exists() else "MISSING"
                print(f"  - [{kind}] {p}{note}  [{exists}]")
        print()

    print("## log")
    for e in rec.get("log", []):
        print(f"  - {e.get('at')}: {e.get('text')}")


if __name__ == "__main__":
    main()
