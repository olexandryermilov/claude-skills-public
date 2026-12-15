#!/usr/bin/env bash
# install these skills into ~/.claude/skills/
#   ./install.sh          symlink each skill (default — repo stays the source of truth)
#   ./install.sh --copy   copy each skill instead of linking
#
# existing real dirs are backed up to <name>.bak.<ts>; existing symlinks are replaced.
#
# KEEP_LOCAL skills store runtime/personal data inside their own dir (e.g. session-index's
# transcript archive). those are never symlinked into the git working tree and never clobber
# existing local data — they're copied in only when missing.
set -euo pipefail

KEEP_LOCAL=" session-index "

MODE="link"
[ "${1:-}" = "--copy" ] && MODE="copy"

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/skills" && pwd)"
DEST="$HOME/.claude/skills"
mkdir -p "$DEST"

for d in "$SRC"/*/; do
  name=$(basename "$d")
  target="$DEST/$name"

  if [[ "$KEEP_LOCAL" == *" $name "* ]]; then
    if [ -e "$target" ] && [ ! -L "$target" ]; then
      echo "kept    $name (local data preserved, not touched)"
    else
      [ -L "$target" ] && rm "$target"
      cp -R "${d%/}" "$target"
      echo "copied  $name (keeps its data locally, outside the repo)"
    fi
    continue
  fi

  if [ -L "$target" ]; then
    rm "$target"
  elif [ -e "$target" ]; then
    mv "$target" "$target.bak.$(date +%s)"
    echo "backed up existing $name -> $name.bak.*"
  fi

  if [ "$MODE" = "link" ]; then
    ln -s "${d%/}" "$target"
    echo "linked  $name"
  else
    cp -R "${d%/}" "$target"
    echo "copied  $name"
  fi
done

# agents are single .md files in agents/, linked into ~/.claude/agents/
AGENTS_SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/agents"
AGENTS_DEST="$HOME/.claude/agents"
if [ -d "$AGENTS_SRC" ]; then
  mkdir -p "$AGENTS_DEST"
  for f in "$AGENTS_SRC"/*.md; do
    [ -e "$f" ] || continue
    name=$(basename "$f")
    target="$AGENTS_DEST/$name"

    if [ -L "$target" ]; then
      rm "$target"
    elif [ -e "$target" ]; then
      mv "$target" "$target.bak.$(date +%s)"
      echo "backed up existing $name -> $name.bak.*"
    fi

    if [ "$MODE" = "link" ]; then
      ln -s "$f" "$target"
      echo "linked  agents/$name"
    else
      cp "$f" "$target"
      echo "copied  agents/$name"
    fi
  done
fi

echo
echo "done. skills in $DEST, agents in $AGENTS_DEST"
