#!/bin/bash
export PYTHONUTF8=1
REPO_DIR="$(cd -- "$(dirname -- "$0")" && pwd)"
cd "$REPO_DIR" || exit 1
if [ ! -x "$REPO_DIR/.venv/bin/python" ]; then
  echo "Run scripts/setup_mac.sh first, then double-click this file again."
  read -r -p "Press Enter to close."
  exit 1
fi
"$REPO_DIR/.venv/bin/python" -m guideforge.launcher
LAUNCH_STATUS=$?
if [ "$LAUNCH_STATUS" -ne 0 ]; then
  read -r -p "Press Enter to close."
fi
exit "$LAUNCH_STATUS"
