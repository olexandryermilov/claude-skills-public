#!/usr/bin/env python3
"""deterministic diff scan. no model, instant.
usage: scan.py <WORK_DIR>
rules come from <repo>/.pre-pr-lite.json ("rules"), falling back to ../rules.default.json.
rule types:
  line_regex : flag added lines matching `pattern` in files matching `paths`
               optional `forbid_nearby` (regex): skip the hit when it appears in the next `window` lines
               optional `require_nearby` (regex): flag only when it does NOT appear in the next `window` lines
  companion  : when files matching `when_changed` changed, flag unless a file matching `unless_changed` also changed
"""
import fnmatch, json, re, subprocess, sys
from pathlib import Path

work = Path(sys.argv[1])
ctx = json.loads((work / "context.json").read_text())
repo = ctx["repo_root"]
cfg_path = Path(repo) / ".pre-pr-lite.json"
cfg = json.loads(cfg_path.read_text()) if cfg_path.exists() else {}
rules = cfg.get("rules") or json.loads((Path(__file__).parent.parent / "rules.default.json").read_text())

def match(path, globs):
    return any(fnmatch.fnmatch(path, g) for g in globs)

def added_lines(diff):
    out, cur, n = {}, None, 0
    for raw in diff.splitlines():
        if raw.startswith("+++ b/"):
            cur = raw[6:]; out.setdefault(cur, []); continue
        if raw.startswith("@@ "):
            m = re.search(r"\+(\d+)", raw); n = int(m.group(1)) if m else 0; continue
        if cur is None: continue
        if raw.startswith("+") and not raw.startswith("+++"):
            out[cur].append((n, raw[1:])); n += 1
        elif not raw.startswith("-"):
            n += 1
    return out

def file_lines(path):
    r = subprocess.run(["git", "-C", repo, "show", f"{ctx['head_sha']}:{path}"], capture_output=True, text=True)
    return r.stdout.splitlines() if r.returncode == 0 else []

diff = (work / "diff.patch").read_text()
added = added_lines(diff)
changed = [f["path"] for f in ctx["changed_files"] if f["status"] != "D"]
findings = []

for rule in rules:
    if rule["type"] == "line_regex":
        pat = re.compile(rule["pattern"])
        window = rule.get("window", 4)
        for path, lines in added.items():
            if not match(path, rule["paths"]) or match(path, rule.get("exclude_paths", [])):
                continue
            full = None
            for lineno, text in lines:
                if not pat.search(text): continue
                if "forbid_nearby" in rule or "require_nearby" in rule:
                    full = full if full is not None else file_lines(path)
                    near = "\n".join(full[lineno - 1: lineno - 1 + window])
                    if "forbid_nearby" in rule and re.search(rule["forbid_nearby"], near): continue
                    if "require_nearby" in rule and re.search(rule["require_nearby"], near): continue
                findings.append({
                    "id": f"scan:{rule['id']}:{path}:{lineno}", "source": "scan", "rule": rule["id"],
                    "severity": rule["severity"], "title": rule["title"], "detail": rule.get("detail", ""),
                    "file": path, "line": lineno, "evidence": text.strip()[:160],
                    "autofix": rule.get("autofix", False),
                })
    elif rule["type"] == "companion":
        triggers = [p for p in changed if match(p, rule["when_changed"]) and not match(p, rule.get("exclude_paths", []))]
        if triggers and not any(match(p, rule["unless_changed"]) for p in changed):
            findings.append({
                "id": f"scan:{rule['id']}", "source": "scan", "rule": rule["id"],
                "severity": rule["severity"], "title": rule["title"], "detail": rule.get("detail", ""),
                "file": triggers[0], "line": None, "evidence": "changed: " + ", ".join(triggers[:4]),
                "autofix": False,
            })

(work / "scan-findings.json").write_text(json.dumps(findings, indent=2, ensure_ascii=False))
print(f"SCAN: {len(findings)} findings")
