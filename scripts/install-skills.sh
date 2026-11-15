#!/usr/bin/env bash
# Install the ytlab skills as symlinks in an agent skills directory.
# Usage: scripts/install-skills.sh [destination]
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEST="${1:-$HOME/.agents/skills}"
if [ "$DEST" = "--claude" ]; then
  DEST="$HOME/.claude/skills"
fi
mkdir -p "$DEST"
count=0
for dir in "$ROOT"/skills/*/; do
  [ -f "$dir/SKILL.md" ] || continue
  name="$(basename "$dir")"
  ln -sfn "$dir" "$DEST/$name"
  count=$((count + 1))
done
echo "Installed $count skills into $DEST"
