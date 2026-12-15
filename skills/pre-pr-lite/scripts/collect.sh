#!/bin/bash
# collect.sh <WORK_DIR> [REPO_ROOT]
# writes context.json, diff.patch, name-status.txt for base..HEAD
set -euo pipefail
WORK=$1
REPO=${2:-$(git rev-parse --show-toplevel)}
REPO=$(cd "$REPO" && pwd)
mkdir -p "$WORK"
WORK=$(cd "$WORK" && pwd)

base_ref=""
for ref in origin/main origin/master main master; do
  if git -C "$REPO" rev-parse --verify --quiet "$ref^{commit}" >/dev/null; then base_ref=$ref; break; fi
done
[ -n "$base_ref" ] || { echo "collect: no main/master to diff against" >&2; exit 2; }

base_sha=$(git -C "$REPO" merge-base "$base_ref" HEAD)
head_sha=$(git -C "$REPO" rev-parse HEAD)
git -C "$REPO" diff --name-status "$base_sha" "$head_sha" > "$WORK/name-status.txt"
git -C "$REPO" diff "$base_sha" "$head_sha" > "$WORK/diff.patch"

python3 -I - "$REPO" "$WORK" "$base_ref" "$base_sha" "$head_sha" <<'PY'
import json, subprocess, sys
repo, work, base_ref, base_sha, head_sha = sys.argv[1:6]
def git(*a): return subprocess.run(["git", "-C", repo, *a], capture_output=True, text=True).stdout.strip()
ctx = {
    "repo_root": repo,
    "branch": git("rev-parse", "--abbrev-ref", "HEAD"),
    "base_ref": base_ref, "base_sha": base_sha, "head_sha": head_sha,
    "behind_base": int(git("rev-list", "--count", f"HEAD..{base_ref}") or 0),
    "dirty": bool(git("status", "--porcelain", "--untracked-files=all")),
    "changed_files": [
        {"status": l.split("\t")[0][0], "path": l.split("\t")[-1]}
        for l in open(f"{work}/name-status.txt").read().splitlines() if l
    ],
}
json.dump(ctx, open(f"{work}/context.json", "w"), indent=2)
print(f"COLLECTED: {len(ctx['changed_files'])} files, branch {ctx['branch']}, dirty={ctx['dirty']}, behind_base={ctx['behind_base']}")
PY
