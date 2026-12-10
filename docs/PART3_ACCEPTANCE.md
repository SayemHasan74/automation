# Part 3 acceptance results

Executed on macOS, Python 3.12.16, 2026-12-09. Windows execution and the remote Python 3.11 CI matrix could not be run from this machine.

## Environment and exact commands

From the repository root, activate the virtual environment, install requirements, and isolate the live checks from existing development jobs:

```sh
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
export GUIDEFORGE__APP__DATA_DIR=data/acceptance_part3
export GUIDEFORGE__LIMITS__MAX_VIDEOS_PER_DAY=10
```

The quota override is process-local and allows the requested acceptance sources plus reruns. Committed defaults retain three videos per day. On PowerShell use `$env:GUIDEFORGE__APP__DATA_DIR = "data/acceptance_part3"` and `$env:GUIDEFORGE__LIMITS__MAX_VIDEOS_PER_DAY = "10"` after activating `.venv/Scripts/Activate.ps1`.

### 1. Offline suite

```sh
python -m pytest -q
```

Result: 87 passed. The ffmpeg integration ran locally rather than skipping; no test used the network or real Codex. `python -m pip check` also reported `No broken requirements found.`

### 2. Doctor

```sh
python run.py doctor
```

Result: exit 0. yt-dlp 2026.12.06, faster_whisper import PASS, CUDA WARN (unavailable), Whisper auto PASS (`model=small; device=cpu; compute_type=int8`). Optional low-disk and empty-credential warnings remain. The actual forced-CUDA fallback result is recorded in GPU.md.

### 3. Full fake pipeline

```sh
python run.py make "https://www.instagram.com/reel/TEST123/" --dry-run --force
```

Result: exit 0; job `20261209-175006-twr8kt` reached `awaiting_review`. It produced the real Part 3 artifact formats using fake providers and two fake contact sheets without running media tools or accessing the network.

### 4. Public YouTube Short

```sh
python run.py make "https://www.youtube.com/shorts/YlOqrFVF3Og" --up-to understand --force
python run.py jobs show 20261209-174222-1wir8a
python run.py jobs show 20261209-174222-1wir8a --stage understand
```

The actual YouTube download succeeded without cookies. The source probed at 108.974 seconds and transcription returned 483 words. The first transcription exposed the upstream PyAV 19 incompatibility; after installing the committed av<19 fix, `run_job("20261209-174222-1wir8a", up_to="understand")` reused ingest v1 and completed transcription v2 plus understanding v1. Analysis produced 23 claims and cancelled the job without an exception because Codex marked the claimed GTA setting/mechanics unsuitable. The exact reason was: `Not a GTA guide: It demonstrates a gameplay walkthrough, but its claimed GTA 6 setting and mechanics are not established by the footage.`

The saved understand.md explains the claimed reservoir-draining route and marks unsupported game claims low confidence. This is an intentional suitability decision rather than an ingest/transcription/LLM execution failure. The clean CLI rerun after the fix also completed with exit 0: `20261209-175006-irpvcp: cancelled`. It reused the network download cache, performed real Whisper/Codex analysis, and respected the same suitability gate.

### 5. Local MP4

The local acceptance file was copied from the successfully downloaded Instagram source using pathlib and shutil to `data/acceptance_part3/uploads/local_guide.mp4`.

```sh
python run.py make data/acceptance_part3/uploads/local_guide.mp4 --up-to understand --force
python run.py jobs show 20261209-174854-pg9hfu
python run.py jobs show 20261209-174854-pg9hfu --stage understand
```

Result: exit 0; `20261209-174854-pg9hfu: queued`, intentionally paused after understand. Localfile was selected automatically despite providers.download=ytdlp. Real probing, Whisper and Codex completed; the Markdown describes a route through shipping containers and identifies six separate observed claims.

### 6. Public Instagram reel

```sh
python run.py make "https://www.instagram.com/reel/Dgj0vwWzeDN/" --up-to understand --force
python run.py jobs show 20261209-174750-8e2pzt
python run.py jobs show 20261209-174750-8e2pzt --stage understand
```

Result: exit 0; `20261209-174750-8e2pzt: queued`, intentionally paused after understand. The public reel downloaded anonymously: no cookies or login were needed, and no login-required error occurred. Its extractor omitted duration, exposing a handled case now covered by a regression test: the downloaded file is probed to obtain duration when metadata is absent. Final probe duration was 57.536 seconds, transcription returned 41 words and understanding contained five claims. It created contact sheets and full-resolution reference key frames.

### 7. Restricted cleanup inspection

```sh
python run.py cleanup --dry-run
python run.py cleanup --older-than-days 0 --dry-run
```

The default seven-day dry run reported `Would free 0 bytes (0.00 MB); 0 entries`. A zero-day dry run listed two download-cache entries and four stage-01 media files, reporting `Would free 68460226 bytes (65.29 MB); 6 entries` at that point. It deleted nothing; subsequent local analysis successfully read those source bytes. Counts grow as additional acceptance jobs are created. Cleanup takes the pipeline lock; an attempted inspection during a running job correctly refused after five seconds, then succeeded once that job finished.

### 8. Source checks

```sh
rg -n --hidden -g '!.venv/**' -g '!data/**' -g '!__pycache__/**' -g '!.pytest_cache/**' -e '[/]Users[/]' -e '[C]:[\\]' -e 'shell[[:space:]]*=[[:space:]]*True' .
bash -n scripts/setup_mac.sh scripts/update_mac.sh
```

The prohibited-pattern scan returned no matches (rg exit 1 means no match). Both shell launchers passed syntax checks. Absolute runtime paths appear only in ignored runtime artifacts and user-provided local source metadata, never as hard-coded application paths.

## Files created and changed

The Part 3 section in EXPLAINED.md lists all new files with their roles. New files are requirements-cuda.txt; media.py, contact_sheets.py, cleanup.py and job_display.py; the three real providers and shared download cache helper; stages s01_ingest.py through s03_understand.py; understand.json; GPU.md; this acceptance report; and the two Part 3 test modules.

Changed files are requirements.txt, config/default.json, configuration/error/platform/source helpers, provider contracts and registry, fake providers, job creation and pipeline wiring, the three legacy stage import modules, the understanding prompt, CLI, four setup/update scripts, pytest.ini, test fixtures and the existing prompt test, README, DECISIONS.md and EXPLAINED.md. No Part 4 implementation was added.
