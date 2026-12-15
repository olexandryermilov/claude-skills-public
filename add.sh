#!/usr/bin/env bash
# move a skill you made in ~/.claude/skills/<name> into this repo, symlink it back, push.
# usage: ./add.sh <skill-name>
set -euo pipefail

name="${1:-}"
[ -z "$name" ] && { echo "usage: ./add.sh <skill-name>"; exit 1; }

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LIVE="$HOME/.claude/skills/$name"
DEST="$REPO/skills/$name"

if [ -L "$LIVE" ]; then
  echo "$name is already symlinked into the repo — nothing to move. (edit + commit + push)"
  exit 0
fi
[ -d "$LIVE" ] || { echo "no skill dir at $LIVE"; exit 1; }
[ -e "$DEST" ] && { echo "$DEST already exists in the repo — resolve manually"; exit 1; }

# guard: a skill carrying big runtime/personal data shouldn't go into git.
size_k=$(du -sk "$LIVE" | cut -f1)
if [ "$size_k" -gt 5120 ]; then
  echo "warning: $name is $((size_k/1024))MB — looks like it has runtime/personal data."
  echo "if so, add ignore rules for it to .gitignore and move it in by hand. aborting."
  exit 1
fi

mv "$LIVE" "$DEST"
ln -s "$DEST" "$LIVE"
echo "moved $name into the repo and symlinked it back"

cd "$REPO"
git add "skills/$name"
git commit -q -m "Add skill: $name"
git push        # SSH remote — no GITHUB_TOKEN needed
echo "pushed."
