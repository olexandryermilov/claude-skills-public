#!/usr/bin/env python3
"""Generic theme clustering for triage skills. Shared by triage skills.
Usage: group.py <dir> [--no-group]
Reads  <dir>/units.json  (the candidates) and optional <dir>/ui.json (top-level UI config),
writes <dir>/items.json  (consumed by triage-ui/scripts/server.py).

units.json: array of
  { "label": "text used for clustering AND as the card title",
    "kind":  "thread|summary|...",     # optional; units of different kind never merge
    "clusterable": true,               # optional (default true); false => always standalone
    "badges": [ {"text":"P1","cls":"p1"} ],   # optional chips for a standalone card
    "member": { ...arbitrary... } }    # passed through verbatim into items[].members[]

ui.json (optional): { "title", "link", "intro", "options", "note_placeholder" } — merged
into items.json's top level so the server can render buttons/intro. Anything absent gets
the server's defaults (Approve/Decline).

Near-duplicate labels (Jaccard over content words >= THRESH) within the same kind collapse
into one theme whose members are all the clustered units' `member` objects.
"""
import json, re, sys
from pathlib import Path

OUT = Path(sys.argv[1])
GROUP = "--no-group" not in sys.argv[1:]
THRESH = 0.5
units = json.loads((OUT / "units.json").read_text())
ui = {}
if (OUT / "ui.json").exists():
    ui = json.loads((OUT / "ui.json").read_text())

STOP = {"the","a","an","for","to","of","in","and","or","new","this","with","not","is",
        "are","be","on","that","it","as","if","we","you","should","add","missing","no"}
def toks(t):
    return set(w for w in re.sub(r'[^a-z0-9 ]', ' ', (t or "").lower()).split()
               if w not in STOP and len(w) > 2)
def jaccard(a, b):
    sa, sb = toks(a), toks(b)
    return (len(sa & sb) / len(sa | sb)) if (sa and sb) else 0.0

# A unit may carry an explicit "group_key" (and optional "group_label"): units sharing a
# key always merge, regardless of wording — use this for concept-level grouping where the
# titles vary lexically ("PR body missing checklist" vs "fill in migration size"). Units
# without a key fall back to label-Jaccard. Keyed and keyless clusters never cross.
clusters = []  # {label, kind, key, clusterable, units:[unit]}
for u in units:
    kind = u.get("kind", "")
    key = u.get("group_key") if GROUP else None
    if GROUP and u.get("clusterable", True):
        if key:
            hit = next((c for c in clusters if c.get("key") == key and c["kind"] == kind), None)
        else:
            hit = next((c for c in clusters if not c.get("key") and c["kind"] == kind
                        and c["clusterable"] and jaccard(u["label"], c["label"]) >= THRESH), None)
        if hit:
            hit["units"].append(u); continue
    clusters.append({"label": u.get("group_label") or u["label"], "kind": kind, "key": key,
                     "clusterable": GROUP and u.get("clusterable", True), "units": [u]})

items = []
for i, c in enumerate(clusters):
    n = len(c["units"])
    kind = c["kind"] if n == 1 else "theme"
    if c["kind"] == "summary":
        kind = "summary"
    badges = []
    if n > 1:
        badges.append({"text": f"theme ×{n}", "cls": "theme"})
    else:
        badges = c["units"][0].get("badges", [])
    # server.py reads preseed at item level, so carry the first unit's ruling up
    preseed = next((u["preseed"] for u in c["units"] if u.get("preseed")), None)
    items.append({
        "id": f"item{i}", "kind": kind, "label": c["label"], "count": n,
        "badges": badges,
        "members": [u["member"] for u in c["units"]],
        **({"preseed": preseed} if preseed else {}),
    })

out = {**ui, "items": items}
(OUT / "items.json").write_text(json.dumps(out, indent=2))
total = sum(it["count"] for it in items)
print(f"{len(items)} item(s) from {total} unit(s)" + ("" if GROUP else " (ungrouped)"))
for it in items:
    print(f"  [{it['kind']:<7}] ×{it['count']}  {it['label'][:68]}")
