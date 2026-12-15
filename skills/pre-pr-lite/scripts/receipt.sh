#!/bin/bash
# receipt.sh path <REPO> | write <WORK_DIR> | check <REPO>
# the receipt proves a pre-pr-lite pass ran on this branch. the guard hook reads it.
set -euo pipefail
STATE=${PRE_PR_LITE_STATE:-$HOME/.pre-pr-lite}/receipts

slug() {
  local repo=$1 url branch
  url=$(git -C "$repo" remote get-url origin 2>/dev/null || basename "$repo")
  branch=$(git -C "$repo" rev-parse --abbrev-ref HEAD)
  printf '%s__%s' "$(printf '%s' "$url" | sed -E 's#(\.git)?/?$##; s#^.*[:/]([^/:]+/[^/:]+)$#\1#' | tr '/' '-')" "$(printf '%s' "$branch" | tr '/' '-')"
}

case "${1:-}" in
  path) echo "$STATE/$(slug "$2").json" ;;
  write)
    WORK=$2
    repo=$(python3 -I -c 'import json,sys;print(json.load(open(sys.argv[1]))["repo_root"])' "$WORK/context.json")
    mkdir -p "$STATE"
    python3 -I - "$WORK" "$STATE/$(slug "$repo").json" <<'PY'
import json, sys, datetime, os
work, out = sys.argv[1:3]
ctx = json.load(open(f"{work}/context.json"))
found = json.load(open(f"{work}/findings.json"))["findings"] if os.path.exists(f"{work}/findings.json") else []
triage = {"fix": 0, "accept_risk": 0, "not_issue": 0}
if os.path.exists(f"{work}/decisions.json"):
    for d in json.load(open(f"{work}/decisions.json")).get("decisions", {}).values():
        if d.get("decision") in triage: triage[d["decision"]] += 1
json.dump({
    "branch": ctx["branch"], "head_sha": ctx["head_sha"], "base_sha": ctx["base_sha"],
    "written_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
    "findings": len(found), "triage": triage,
}, open(out, "w"))
print("RECEIPT=" + out)
PY
    ;;
  check)
    r=$(bash "$0" path "$2")
    [ -f "$r" ] || { echo "RECEIPT: missing" >&2; exit 1; }
    sha=$(python3 -I -c 'import json,sys;print(json.load(open(sys.argv[1])).get("head_sha",""))' "$r")
    git -C "$2" merge-base --is-ancestor "$sha" HEAD && echo "RECEIPT: valid" || { echo "RECEIPT: stale" >&2; exit 1; }
    ;;
  *) echo "usage: receipt.sh path|write|check <arg>" >&2; exit 2 ;;
esac
