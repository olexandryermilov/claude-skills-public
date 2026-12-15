#!/usr/bin/env python3
"""Convert fetched PR threads into the triage-ui units.json + ui.json contract.
Usage: build_units.py <dir>
Reads <dir>/threads.json (from fetch_comments.sh), writes <dir>/units.json and <dir>/ui.json.
Then run: python3 ~/.claude/skills/triage-ui/scripts/group.py <dir>
"""
import json, re, sys
from pathlib import Path

OUT = Path(sys.argv[1])
data = json.loads((OUT / "threads.json").read_text())
PR, REPO = data["pr"], data["repo"]

def sev_badge(body):
    if re.search(r'\[P1\]', body) or '🛑' in body:
        return [{"text": "P1", "cls": "p1"}]
    return []

units = []
for t in data["threads"]:
    loc = (t.get("path") or "")
    if t.get("line"): loc += f":{t['line']}"
    units.append({
        "label": t.get("title") or t.get("body", "")[:90],
        "kind": "thread", "clusterable": True, "badges": sev_badge(t.get("body", "")),
        "member": {
            "heading": f'@{t.get("author","?")}' + (f' · {loc}' if loc else ""),
            "body": t.get("body", ""),
            "subnotes": [{"label": f'@{r["author"]}', "body": r["body"]} for r in t.get("replies", [])],
            # passthrough for post_actions.py:
            "threadId": t.get("threadId"), "firstCommentId": t.get("firstCommentId"),
            "path": t.get("path"), "line": t.get("line"), "resolvable": True,
        },
    })
for s in data["summaries"]:
    units.append({
        "label": s.get("title") or s.get("body", "")[:90],
        "kind": "summary", "clusterable": False,
        "badges": [{"text": "bot summary", "cls": "summary"}],
        "member": {"heading": f'@{s.get("author","?")} (bot summary)',
                   "body": s.get("body", ""), "resolvable": False},
    })

(OUT / "units.json").write_text(json.dumps(units, indent=2))
(OUT / "ui.json").write_text(json.dumps({
    "title": f"PR #{PR} — comment triage",
    "link": f"https://github.com/{REPO}/pull/{PR}",
    "repo": REPO, "pr": PR,
    "intro": ("For each review comment: **Fix** (the LLM will address it) or **Ignore**. "
              "Add a note in either case. Ignored items with a note get that note posted as a "
              "reply and the thread resolved; fixed items get a reply + resolve after you approve "
              "the push. Nothing touches the PR until you finish and confirm."),
    "options": [{"id": "fix", "label": "✓ Fix", "color": "#1a7f37"},
                {"id": "ignore", "label": "✕ Ignore", "color": "#9a6700"}],
    "note_placeholder": "optional note — guidance for the fix, or why you're ignoring it (posted as a reply on ignore)",
}, indent=2))
print(f"{len(units)} unit(s) -> units.json (threads: {len(data['threads'])}, summaries: {len(data['summaries'])})")
