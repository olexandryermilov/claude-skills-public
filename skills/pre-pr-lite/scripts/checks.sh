#!/bin/bash
# checks.sh <WORK_DIR> [--skip-slow]
# runs the repo's gates (from .pre-pr-lite.json "checks") in parallel; failures become findings.
set -uo pipefail
WORK=$1; SKIP_SLOW=${2:-}
REPO=$(python3 -I -c 'import json,sys;print(json.load(open(sys.argv[1]))["repo_root"])' "$WORK/context.json")
mkdir -p "$WORK/logs"
python3 -I - "$REPO" "$WORK" "$SKIP_SLOW" <<'PY'
import json, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
repo, work, skip = sys.argv[1], Path(sys.argv[2]), sys.argv[3] == "--skip-slow"
cfg_path = Path(repo) / ".pre-pr-lite.json"
checks = json.loads(cfg_path.read_text()).get("checks", []) if cfg_path.exists() else []
checks = [c for c in checks if not (skip and c.get("slow"))]

def run(c):
    t = time.time()
    p = subprocess.run(c["cmd"], shell=True, cwd=repo, capture_output=True, text=True, timeout=c.get("timeout", 600))
    log = work / "logs" / f"{c['name']}.log"
    log.write_text(p.stdout + p.stderr)
    return c, p.returncode, time.time() - t, log

findings = []
with ThreadPoolExecutor(max_workers=4) as ex:
    for c, code, secs, log in ex.map(run, checks):
        print(f"CHECK {c['name']}: {'ok' if code == 0 else 'FAIL'} ({secs:.0f}s)")
        if code != 0:
            tail = "\n".join(log.read_text().splitlines()[-12:])
            findings.append({
                "id": f"checks:{c['name']}", "source": "checks", "severity": "block",
                "title": f"{c['name']} fails", "detail": f"`{c['cmd']}` exited {code}.\n{tail}",
                "file": None, "line": None, "evidence": str(log), "autofix": False,
            })
(work / "checks-findings.json").write_text(json.dumps(findings, indent=2, ensure_ascii=False))
PY
