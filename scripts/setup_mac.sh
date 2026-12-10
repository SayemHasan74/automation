#!/usr/bin/env bash
set -euo pipefail
export PYTHONUTF8=1
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
PYTHON=""
for candidate in python3 python3.14 python3.13 python3.12 python3.11; do
  candidate_path="$(command -v "$candidate" || true)"
  if [[ -n "$candidate_path" ]] && "$candidate_path" -c 'import sys; sys.exit(sys.version_info < (3, 11))'; then
    PYTHON="$candidate_path"; break
  fi
done
if [[ -z "$PYTHON" ]]; then echo "Python 3.11+ required: brew install python@3.11"; exit 1; fi
missing=0
if ! command -v node >/dev/null || ! node -e 'process.exit(Number(process.versions.node.split(".")[0]) < 20 ? 1 : 0)'; then echo "brew install node@20"; missing=1; fi
if ! command -v ffmpeg >/dev/null; then echo "brew install ffmpeg"; missing=1; fi
if ! command -v git >/dev/null; then echo "brew install git"; missing=1; fi
if [[ "$missing" == 1 ]]; then exit 1; fi
"$PYTHON" -m venv .venv
VENV_PYTHON="$("$PYTHON" -c 'from guideforge.paths import venv_python; print(venv_python())')"
"$VENV_PYTHON" -m pip install -r requirements-dev.txt
"$VENV_PYTHON" -m pip install torch torchvision
"$VENV_PYTHON" -m pip install -r requirements-depth.txt
if [[ "${1:-}" == "--with-local-images" ]]; then
  "$VENV_PYTHON" -m pip install -r requirements-image.txt
else
  echo "Codex image generation is the default. Optional local images: scripts/setup_mac.sh --with-local-images"
fi
if [[ -f remotion/package.json ]]; then
  if [[ -f remotion/package-lock.json ]]; then (cd remotion && npm ci); else (cd remotion && npm install); fi
  REMOTION_CLI="$("$VENV_PYTHON" -c 'from guideforge.render import cli_path; print(cli_path())')"
  (cd remotion && node "$REMOTION_CLI" browser ensure)
fi
if [[ ! -f .env ]]; then cp .env.example .env; fi
if [[ ! -f config/local.json ]]; then cp config/local.example.json config/local.json; fi
"$VENV_PYTHON" run.py db migrate
"$VENV_PYTHON" run.py doctor
