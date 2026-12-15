#!/usr/bin/env python3
"""merge scan / checks / review-*.json into findings.json + triage-ui units.json + ui.json.
usage: merge.py <WORK_DIR>
every input is a JSON array (or {"findings": [...]}) of
  {id?, severity: block|warn|info, title, detail, file?, line?, evidence?, autofix?, rule?}
"""
import json, re, sys
from pathlib import Path

work = Path(sys.argv[1])
ctx = json.loads((work / "context.json").read_text())

def load(p):
    try: d = json.loads(p.read_text())
    except Exception: return []
    return d.get("findings", []) if isinstance(d, dict) else d

inputs = [("scan", work / "scan-findings.json"), ("checks", work / "checks-findings.json")]
inputs += [(p.stem.removeprefix("review-"), p) for p in sorted(work.glob("review-*.json"))]

sev = {"block": "block", "high": "block", "p0": "block", "p1": "block", "warn": "warn", "medium": "warn", "low": "info", "info": "info"}
findings = []
for source, path in inputs:
    for i, f in enumerate(load(path)):
        if not isinstance(f, dict): continue
        f = dict(f)
        f["source"] = f.get("source") or source
        f["severity"] = sev.get(str(f.get("severity", "warn")).lower(), "warn")
        f["id"] = str(f.get("id") or f"{source}:{i}")
        f["title"] = str(f.get("title", "untitled"))[:100]
        findings.append(f)

cfg_path = Path(ctx["repo_root"]) / ".pre-pr-lite.json"
GROUPS = json.loads(cfg_path.read_text()).get("groups", {}) if cfg_path.exists() else {}
def concept(f):
    text = f"{f['title']} {f.get('rule') or ''}"
    return next((k for k, rx in GROUPS.items() if re.search(rx, text, re.I)), None)

def toks(t): return {w for w in re.findall(r"[a-z0-9]+", t.lower()) if len(w) >= 4}
merged = []
for f in findings:
    hit = next((m for m in merged if m.get("file") == f.get("file") and m.get("file")
                and abs((m.get("line") or 0) - (f.get("line") or 0)) <= 3
                and len(toks(m["title"]) & toks(f["title"])) >= 2), None)
    if hit:
        hit.setdefault("also_reported_by", []).append(f["source"])
        if f["severity"] == "block": hit["severity"] = "block"
    else:
        merged.append(f)

order = {"block": 0, "warn": 1, "info": 2}
merged.sort(key=lambda f: (order[f["severity"]], f["source"], f.get("file") or "", f.get("line") or 0))
(work / "findings.json").write_text(json.dumps({"findings": merged}, indent=2, ensure_ascii=False))

units = []
for f in merged:
    loc = f.get("file") and (f"{f['file']}:{f['line']}" if f.get("line") else f["file"])
    sub = [loc, f.get("evidence"), ("also reported by: " + ", ".join(f["also_reported_by"])) if f.get("also_reported_by") else None]
    g = concept(f)
    u = {
        "label": f["title"], "kind": g or f.get("rule") or f["source"], "clusterable": True,
        "badges": [{"text": f["severity"], "cls": "p1" if f["severity"] == "block" else ""},
                   {"text": f["source"], "cls": "summary"}],
        "member": {"heading": f["title"], "body": f.get("detail", ""),
                   "subnotes": [str(s) for s in sub if s], "finding_id": f["id"],
                   "file": f.get("file"), "line": f.get("line"), "severity": f["severity"],
                   "autofix": bool(f.get("autofix"))},
    }
    if g: u["group_key"] = g; u["group_label"] = g
    if f["severity"] == "block": u["preseed"] = {"decision": "fix", "note": ""}
    units.append(u)
(work / "units.json").write_text(json.dumps(units, indent=2, ensure_ascii=False))
(work / "ui.json").write_text(json.dumps({
    "title": f"pre-pr-lite: {ctx['branch']}",
    "intro": "rule on each finding before anything is pushed. block findings start as Fix.",
    "note_placeholder": "why?",
    "options": [{"id": "fix", "label": "✓ Fix", "color": "#1a7f37"},
                {"id": "accept_risk", "label": "⚠ Accept risk", "color": "#9a6700"},
                {"id": "not_issue", "label": "✕ Not an issue", "color": "#6e7781"}],
}, indent=2, ensure_ascii=False))
c = {k: sum(f["severity"] == k for f in merged) for k in order}
print(f"MERGED: {len(merged)} findings ({c['block']} block, {c['warn']} warn, {c['info']} info)")
