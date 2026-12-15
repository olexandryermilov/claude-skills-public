#!/usr/bin/env python3
"""
append a dated log entry to an idea.

usage:
  log.py <slug> "what happened / where you left off"
"""
import argparse
import lib


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("text", nargs="+")
    args = ap.parse_args()

    slug = lib.resolve_slug(args.slug)
    rec = lib.load_idea(slug)
    text = " ".join(args.text)
    rec["log"].append({"at": lib.today(), "text": text})
    lib.save_idea(rec)
    lib.commit(f"idea: log {slug}")
    print(f"{slug}: logged")


if __name__ == "__main__":
    main()
