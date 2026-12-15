#!/usr/bin/env python3
"""Turn the audit decisions into an actionable summary for editing the reviewer's prompt.
Usage: synthesize.py <dir>
Reads <dir>/items.json + <dir>/decisions.json, prints Approved (keep) vs Declined (drop)
themes with the user's notes — the brief you use to edit the reviewer's prompt/config.
"""
import json, re, sys
from pathlib import Path

OUT = Path(sys.argv[1])
items = {it["id"]: it for it in json.loads((OUT / "items.json").read_text())["items"]}
dec = json.loads((OUT / "decisions.json").read_text()).get("decisions", {})

buckets = {}
for iid, d in dec.items():
    if not d.get("decision"): continue
    it = items.get(iid, {})
    prs = sorted({p for m in it.get("members", [])
                  for p in re.findall(r'#(\d+)', m.get("heading", ""))}, key=int)
    buckets.setdefault(d["decision"], []).append(
        {"label": it.get("label", iid), "count": it.get("count", 1),
         "prs": prs, "note": (d.get("note") or "").strip()})

order = ["approve", "keep", "keep_soft", "decline", "drop"]
for k in sorted(buckets, key=lambda x: order.index(x) if x in order else 99):
    rows = buckets[k]
    print(f"\n{'='*70}\n{k.upper()}  ({len(rows)} theme(s), {sum(r['count'] for r in rows)} findings)\n{'='*70}")
    for r in rows:
        prs = (" · PRs " + ", ".join("#" + p for p in r["prs"])) if r["prs"] else ""
        print(f"\n• {r['label']}  (×{r['count']}{prs})")
        if r["note"]: print(f"    note: {r['note']}")

undec = [i for i in items if i not in dec or not dec[i].get("decision")]
if undec:
    print(f"\n[!] {len(undec)} item(s) left undecided")
print("\n--- use the notes above to edit the reviewer's prompt: keep/approve = reinforce; "
      "decline/drop = stop raising; fold each note into the relevant rule. ---")
