#!/usr/bin/env python3
"""Reply to + resolve PR review threads per the triage decisions.
Usage: post_actions.py <out-dir> [--apply]
  (no flag) = DRY RUN: print the plan, change nothing. Use this to show the user.
  --apply   = actually post replies and resolve threads via gh.

Reads <out-dir>/items.json, <out-dir>/decisions.json, and optional <out-dir>/fixes.json
({item_id: "reply text for fixed item"}). For 'fix' items, the code change must already
be pushed before --apply (the reply says it's addressed). For 'ignore' items with a note,
the note is posted as a reply and the thread resolved; ignored items with no note are left.
"""
import json, subprocess, sys
from pathlib import Path

OUT = Path(sys.argv[1]); APPLY = "--apply" in sys.argv[1:]
data = json.loads((OUT / "items.json").read_text())
dec = json.loads((OUT / "decisions.json").read_text()).get("decisions", {})
fixes = {}
if (OUT / "fixes.json").exists():
    fixes = json.loads((OUT / "fixes.json").read_text())
REPO, PR = data["repo"], data["pr"]

def gh(args, **kw):
    return subprocess.run(["gh"] + args, capture_output=True, text=True, **kw)

def reply(comment_id, body):
    if not APPLY: return "PLAN reply"
    r = gh(["api", "-X", "POST", f"repos/{REPO}/pulls/{PR}/comments/{comment_id}/replies",
            "-f", f"body={body}"])
    return "replied" if r.returncode == 0 else f"reply FAILED: {r.stderr.strip()[:120]}"

def resolve(thread_id):
    if not APPLY: return "PLAN resolve"
    q = "mutation($t:ID!){resolveReviewThread(input:{threadId:$t}){thread{isResolved}}}"
    r = gh(["api", "graphql", "-f", f"t={thread_id}", "-f", f"query={q}"])
    return "resolved" if r.returncode == 0 else f"resolve FAILED: {r.stderr.strip()[:120]}"

mode = "APPLYING" if APPLY else "DRY RUN (nothing changed)"
print(f"== {mode} == repo={REPO} pr=#{PR}\n")
counts = {"fix": 0, "ignore-reply": 0, "ignore-skip": 0, "summary-skip": 0}
for it in data["items"]:
    d = dec.get(it["id"], {})
    decision, note = d.get("decision"), (d.get("note") or "").strip()
    if not decision:
        continue
    print(f"[{decision}] {it['label'][:72]}  (×{it['count']})")
    for m in it["members"]:
        if not m.get("resolvable"):
            print(f"    · bot summary — no thread to resolve, skipped"); counts["summary-skip"] += 1; continue
        cid, tid = m.get("firstCommentId"), m.get("threadId")
        if decision == "fix":
            body = fixes.get(it["id"]) or "Addressed in the latest push."
            print(f"    · {m['path']}: {reply(cid, body)} → {resolve(tid)}"); counts["fix"] += 1
        elif decision == "ignore":
            if note:
                print(f"    · {m['path']}: {reply(cid, note)} → {resolve(tid)}"); counts["ignore-reply"] += 1
            else:
                print(f"    · {m['path']}: ignored, no note → left untouched"); counts["ignore-skip"] += 1
print(f"\nsummary: {counts}")
if not APPLY:
    print("\nthis was a dry run. re-run with --apply to post + resolve.")
