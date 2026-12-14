#!/bin/zsh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
RUNTIME="$HOME/Library/Application Support/4Sight"
AGENT="$HOME/Library/LaunchAgents/com.foursight.morning.plist"
DOMAIN="gui/$(id -u)"

mkdir -p "$RUNTIME/data" "$RUNTIME/foursight" "$HOME/Library/LaunchAgents"
rsync -a --delete "$ROOT/foursight/" "$RUNTIME/foursight/"
cp "$ROOT/run_morning.py" "$RUNTIME/run_morning.py"
cp "$ROOT/data/demo_input.json" "$RUNTIME/data/demo_input.json"
if [[ ! -f "$RUNTIME/data/foursight.db" && -f "$ROOT/data/foursight.db" ]]; then
  cp "$ROOT/data/foursight.db" "$RUNTIME/data/foursight.db"
fi
python3 "$ROOT/scripts/render_launchagent.py" "$ROOT/ops/com.foursight.morning.plist" "$AGENT" "$RUNTIME"
plutil -lint "$AGENT"
launchctl bootout "$DOMAIN/com.foursight.morning" 2>/dev/null || true
launchctl bootstrap "$DOMAIN" "$AGENT"
echo "4Sight runtime deployed: $RUNTIME"
echo "Morning schedule installed: every day at 08:00"
