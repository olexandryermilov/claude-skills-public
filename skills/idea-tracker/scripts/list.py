#!/usr/bin/env python3
"""
list tracked ideas and regenerate ~/ideas/README.md.

usage:
  list.py [--status active] [--json]
"""
import argparse
import lib


def last_activity(rec: dict) -> str:
    cand = [rec.get("updated", "")]
    for s in rec.get("sessions", []):
        cand.append((s.get("at") or "")[:10])
    for e in rec.get("log", []):
        cand.append(e.get("at", ""))
    return max([c for c in cand if c] or [""])


def sort_key(rec):
    return last_activity(rec)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--status")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    ideas = lib.load_all()
    if args.status:
        ideas = [r for r in ideas if r.get("status") == args.status]
    ideas.sort(key=sort_key, reverse=True)

    if args.json:
        import json
        print(json.dumps(ideas, indent=2, ensure_ascii=False))
        return

    if not ideas:
        print("no ideas yet. create one with new.py \"title\"")
        write_readme([])
        return

    w = max((len(r["slug"]) for r in ideas), default=4)
    print(f"{'slug'.ljust(w)}  status    last        sess art  name")
    for r in ideas:
        print(
            f"{r['slug'].ljust(w)}  {r['status'].ljust(8)}  "
            f"{last_activity(r):10}  "
            f"{len(r.get('sessions', [])):>4} {len(r.get('artifacts', [])):>3}  "
            f"{r['name']}"
        )
    write_readme(ideas)


def write_readme(ideas):
    lib.ensure_repo()
    lines = ["# ideas", "", "local idea tracker. one folder per idea.", ""]
    if ideas:
        lines.append("| idea | status | last activity | sessions | artifacts |")
        lines.append("|------|--------|---------------|----------|-----------|")
        for r in ideas:
            lines.append(
                f"| [{r['name']}]({r['slug']}/IDEA.md) | {r['status']} | "
                f"{last_activity(r)} | {len(r.get('sessions', []))} | "
                f"{len(r.get('artifacts', []))} |"
            )
        lines.append("")
    (lib.IDEAS_DIR / "README.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
