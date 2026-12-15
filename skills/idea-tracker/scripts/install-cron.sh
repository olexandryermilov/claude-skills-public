#!/usr/bin/env bash
# register the hourly idea backfill in the user crontab (idempotent).
# runs at :30 so it lands after session-index's :00 build.
set -euo pipefail

SCRIPT="$HOME/.claude/skills/idea-tracker/scripts/backfill.py"
LOG="$HOME/ideas/backfill.log"
MARKER="# claude idea backfill"

if [ ! -e "$SCRIPT" ]; then
  echo "backfill.py not found at $SCRIPT — run claude-skills/install.sh first" >&2
  exit 1
fi

# cron has a minimal PATH where `python3` resolves to macOS system python (3.9),
# which is too old. pin to the real interpreter this shell uses.
PYBIN="$(python3 -c 'import sys; print(sys.executable)' 2>/dev/null || echo /usr/bin/python3)"
LINE="30 * * * * $PYBIN $SCRIPT >> $LOG 2>&1 $MARKER"

current="$(crontab -l 2>/dev/null || true)"
if printf '%s\n' "$current" | grep -qF "$MARKER"; then
  # replace existing line
  updated="$(printf '%s\n' "$current" | grep -vF "$MARKER")"
  printf '%s\n%s\n' "$updated" "$LINE" | grep -v '^$' | crontab -
  echo "updated existing idea-backfill cron entry"
else
  printf '%s\n%s\n' "$current" "$LINE" | grep -v '^$' | crontab -
  echo "installed idea-backfill cron entry (hourly at :30)"
fi

crontab -l | grep -F "$MARKER"
