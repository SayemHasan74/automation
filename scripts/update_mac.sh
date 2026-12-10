#!/usr/bin/env bash
set -euo pipefail
export PYTHONUTF8=1
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
if ! git pull --ff-only; then echo "Update stopped. Resolve local changes or branch divergence, then retry. No files were stashed, reset or forced."; exit 1; fi
if [[ ! -f "$ROOT/.venv/bin/python" ]]; then echo "Run bash scripts/setup_mac.sh first."; exit 1; fi
VENV_PYTHON="$("$ROOT/.venv/bin/python" -c 'from guideforge.paths import venv_python; print(venv_python())')"
if [[ ! -f "$VENV_PYTHON" ]]; then echo "Run bash scripts/setup_mac.sh first."; exit 1; fi
"$VENV_PYTHON" -m pip install -r requirements.txt
"$VENV_PYTHON" -m pip install -U yt-dlp
if [[ -f remotion/package.json ]]; then
  if [[ -f remotion/package-lock.json ]]; then (cd remotion && npm ci); else (cd remotion && npm install); fi
  REMOTION_CLI="$("$VENV_PYTHON" -c 'from guideforge.render import cli_path; print(cli_path())')"
  (cd remotion && node "$REMOTION_CLI" browser ensure)
fi
"$VENV_PYTHON" run.py db migrate
"$VENV_PYTHON" run.py doctor
git log -5 --oneline
