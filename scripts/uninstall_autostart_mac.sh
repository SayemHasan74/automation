#!/usr/bin/env bash
set -euo pipefail
export PYTHONUTF8=1
PLIST="$HOME/Library/LaunchAgents/com.guideforge.bot.plist"
if [[ -f "$PLIST" ]]; then launchctl unload "$PLIST" 2>/dev/null || true; rm "$PLIST"; fi
echo "Removed GuideForge Bot autostart."
