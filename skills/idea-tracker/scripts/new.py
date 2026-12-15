#!/usr/bin/env python3
"""
create a new idea.

usage:
  new.py "human title" [--slug custom-slug] [--what "one-line description"]
                       [--tags a,b] [--keywords x,y]
"""
import argparse
import lib


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--slug")
    ap.add_argument("--what", default="")
    ap.add_argument("--tags", default="")
    ap.add_argument("--keywords", default="")
    args = ap.parse_args()

    slug = args.slug or lib.slugify(args.name)
    if lib.idea_json_path(slug).exists():
        lib.die(f"idea '{slug}' already exists")

    rec = lib.new_idea_record(args.name, slug)
    rec["what"] = args.what
    rec["tags"] = [t.strip() for t in args.tags.split(",") if t.strip()]
    rec["keywords"] = [k.strip() for k in args.keywords.split(",") if k.strip()]
    # seed keywords from distinctive title words so backfill can match even with
    # no --keywords. skip short + generic words to avoid over-matching sessions.
    STOP = {
        "test", "idea", "ideas", "the", "and", "for", "with", "this", "that",
        "from", "into", "app", "new", "tool", "tools", "thing", "stuff", "work",
        "project", "todo", "note", "notes", "draft",
    }
    title_words = [w for w in lib.slugify(args.name).split("-")
                   if len(w) >= 4 and w not in STOP]
    for w in title_words:
        if w not in rec["keywords"]:
            rec["keywords"].append(w)
    rec["log"].append({"at": lib.today(), "text": "created"})

    lib.ensure_repo()
    lib.save_idea(rec)
    lib.commit(f"idea: create {slug}")
    print(f"created {lib.idea_dir(slug)}")
    print(f"  slug: {slug}")
    print(f"  keywords: {', '.join(rec['keywords']) or '(none)'}")


if __name__ == "__main__":
    main()
