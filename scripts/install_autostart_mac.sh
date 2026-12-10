#!/usr/bin/env bash
set -euo pipefail
export PYTHONUTF8=1
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
PY="$ROOT/.venv/bin/python"
if [[ ! -x "$PY" ]]; then echo "Run bash scripts/setup_mac.sh first."; exit 1; fi
"$PY" - <<'PY'
from pathlib import Path
import plistlib
from guideforge.paths import repo_root,ensure_data
from guideforge.config import get_config
from guideforge.platform_utils import venv_executable
root=repo_root();data=ensure_data(get_config(),root);folder=Path.home()/'Library/LaunchAgents';folder.mkdir(parents=True,exist_ok=True)
payload={'Label':'com.guideforge.bot','ProgramArguments':[str(venv_executable(root)),str(root/'run.py'),'bot'],'WorkingDirectory':str(root),'RunAtLoad':True,'KeepAlive':{'SuccessfulExit':False},'EnvironmentVariables':{'PYTHONUTF8':'1'},'StandardOutPath':str(data/'logs/bot-out.log'),'StandardErrorPath':str(data/'logs/bot-error.log')}
with (folder/'com.guideforge.bot.plist').open('wb') as stream:plistlib.dump(payload,stream)
PY
PLIST="$HOME/Library/LaunchAgents/com.guideforge.bot.plist"
launchctl unload "$PLIST" 2>/dev/null || true
launchctl load "$PLIST"
echo "Installed and started GuideForge Bot. Logs are in data/logs."
