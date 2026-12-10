# Part 9 acceptance — 10 December 2026

Run commands from the repository root using the virtual environment. The shell commands below are the exact macOS commands used here; application paths remain relative and the implementation uses pathlib. Windows is covered by the existing CI matrix but was not executed on this Mac. No Git repository exists in this checkout, so no commit was made.

## 1. Automated checks

```sh
.venv/bin/python -m pytest -q
cd remotion
npm test
npm run typecheck
npm run check-vocab
cd ..
.venv/bin/python run.py doctor
```

Results: **265 Python tests passed** in 51.58 seconds; **208 Node tests passed**; TypeScript and vocabulary checks exited 0. The final audio integration check also passed with a real three-second ffmpeg video, mono narration, looped/ducked music, delayed SFX, gain correction, covers and review frames. Doctor exited 0 and printed its table; optional missing assets/credentials remain warnings.

Evidence is in `data/part9_all_tests.log`, `data/part9_node_tests.log`, `data/part9_mix_integration.log` and `data/part9_doctor.log`. The existing Part 8 render-version assertion was changed from 2 to the explicitly required 3; other previous tests remain intact.

## 2. Full fake pipeline

```sh
.venv/bin/python run.py make https://www.instagram.com/reel/TEST123/ --dry-run --force
.venv/bin/python run.py jobs show 20261210-161505-gvphif --stage qc
```

Job **20261210-161505-gvphif** reached **awaiting_review**, including real rendering/mixing and QC with fake provider outputs. `jobs show --stage qc` printed the report; fake narration explicitly skipped loudness measurement. The outputs and logs are in `data/jobs/20261210-161505-gvphif/`, `data/part9_dry.log` and `data/part9_dry_qc.log`.

## 3. Real final file and QC

```sh
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part5_script_only .venv/bin/python run.py jobs resume 20261210-030403-zavo8p --from-stage voice --up-to qc
```

This reused the owner-script job completed in Parts 5–8. The original Part 4 source job remains blocked at its earlier image-provider safety refusal and was not retried. The explicit start at voice preserved stages 1–6 while adopting the required voice version 2 contract; an unqualified full resume of this legacy job was not run.

The initial Part 9 output was `data/acceptance_part5_script_only/jobs/20261210-030403-zavo8p/09_render/v8/final.mp4`: **14.566667 seconds**, 1080×1920, 30 fps, H.264/yuv420p, AAC stereo 48 kHz. Loudness before and after was **−13.9 LUFS**, true peak **−1.5 dBFS**, and **auto gain fix did not run**. QC status was **warn**, with no errors; warnings concerned missing optional music/SFX and an existing bounded camera adjustment. Stage execution from voice through QC took **32.133 seconds**.

Initial review outputs:

- `data/acceptance_part5_script_only/jobs/20261210-030403-zavo8p/10_qc/v1/qc.md`
- `data/acceptance_part5_script_only/jobs/20261210-030403-zavo8p/10_qc/v1/covers/cover_1.jpg` through `cover_3.jpg`
- `data/acceptance_part5_script_only/jobs/20261210-030403-zavo8p/10_qc/v1/review_sheet.jpg`

After the revisions below, the latest final video is `data/acceptance_part5_script_only/jobs/20261210-030403-zavo8p/09_render/v12/final.mp4`: **14.066667 seconds**, **−14.0 LUFS** before and after, true peak **−1.3 dBFS**, no gain fix. Its report is `10_qc/v5/qc.md`, covers are `10_qc/v5/covers/`, and the sheet is `10_qc/v5/review_sheet.jpg` under that same job directory. The latest job status is **awaiting_review**. Current warnings are missing music/SFX and two scenes without a clear separable foreground; all error checks pass.

## 4. Versions and pins

```sh
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part5_script_only .venv/bin/python run.py jobs versions 20261210-030403-zavo8p
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part5_script_only .venv/bin/python run.py jobs use 20261210-030403-zavo8p script 1
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part5_script_only .venv/bin/python run.py jobs unpin 20261210-030403-zavo8p script
```

The table printed all versions, creation times, completion markers, short hashes, pin and patch markers. Pinning script 1 reported scene_plan, voice, visuals, render, qc, packaging, review_gate and publish as stale. Unpinning restored selection of the highest finished script version. Evidence is in `data/part9_versions.log` and `data/part9_pin.log`.

## 5. Plain feedback

```sh
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part5_script_only .venv/bin/python run.py redo 20261210-030403-zavo8p --feedback 'make the hook punchier and slow the voice a little'
```

Parsed actions were a script action to replace only the hook with “Could this container route be useful?” and a voice action setting rate to **−5%**. Other beats were retained. Created versions were **script v2, scene_plan v2, voice v3, visuals v5, render v9, qc v2**. The final path was `09_render/v9/final.mp4` within the real job; QC was **warn** and human review was required again. Suggested rules were printed and not saved. Pipeline execution after classification took **355.626 seconds**, plus approximately 9.95 seconds for classification; five revised scene images were generated. See `data/part9_feedback.log` and the job's `redo/history.jsonl`.

## 6. One scene patch

```sh
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part5_script_only .venv/bin/python run.py redo 20261210-030403-zavo8p scene scene_1 --feedback 'use a faster whip transition and a bigger headline'
```

The patch created **scene_plan v3** with `patched: true`, then **visuals v6, render v10 and qc v3**. Voice did not rerun. Only scene_1's visual, text stack and transition changed; all four other scene objects remained identical. **One new image call** was used; all four other image caches hit. Fresh image-file hashes confirmed that only scene_1 changed. QC was **warn** and the pipeline portion took **81.875 seconds**, following the scene-patch call and its one repair. See `data/part9_scene_patch.log`.

## 7. Reroll and silent-video cache

```sh
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part5_script_only .venv/bin/python run.py redo 20261210-030403-zavo8p scene scene_1 --reroll
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part5_script_only .venv/bin/python run.py redo 20261210-030403-zavo8p --from-stage render
```

Reroll created **visuals v7, render v11, qc v4**, used **one image call**, and changed only scene_1's image bytes. Its seed changed from **1772182383** to **2821756526**; all other seeds and cached images remained unchanged. The reroll pipeline took **74.774 seconds** and QC was **warn**.

The additional render-only check created **render v12, qc v5**. `render.json` recorded `video_cached: true`, with **no Remotion render calls**; render stage time dropped from **24.488 seconds** to **3.559 seconds** and render-through-QC took **7.496 seconds**. See `data/part9_reroll.log`, `data/part9_cache_hit.log` and `data/part9_acceptance.json`.

## 8. Explicit remembered rule

```sh
.venv/bin/python run.py remember 'Keep hooks under 10 words.'
```

`style/feedback_rules.md` now contains:

```md
# Feedback rules
- Keep hooks under 10 words.
```

No suggested rule was saved automatically.

## 9. Style from a local video

```sh
.venv/bin/python run.py stylefrom data/acceptance_part5_script_only/jobs/20261210-030403-zavo8p/09_render/v8/final.mp4 --name tryout
.venv/bin/python run.py make https://www.instagram.com/reel/TEST123/ --dry-run --force --style tryout
```

The new profile is `style/profiles/tryout/`; its `STYLEFROM_REPORT.md` records the summary, colours, unsupported effects and legal rule. Measurements were **14.566667 seconds**, cuts at **6.9 and 11.4 seconds**, average shot **4.8556 seconds**, median **4.5 seconds**, **8.238 cuts/minute**, speech **164.76 words/minute**, loudness **−13.9 LUFS** and true peak **−1.5 dBFS**. Eight sampled frames were sent as two contact sheets. The extracted voice rate was **+10%**; root font settings were copied unchanged. The report lists the caption-reflection effect and the requested motion-library extension instructions.

Job **20261210-162545-v1ysoi** used tryout and reached **awaiting_review**. No root style file was modified by style extraction; the remembered rule above was a separate explicit acceptance command. Temporary source media remains only in the ignored age-cleaned stylefrom cache. A small speech-transcription model was used; **the optional 7 GB image model was not downloaded**.

## 10. Source scans

```sh
rg -n 'shell[[:space:]]*=[[:space:]]*True' guideforge run.py scripts tests config prompts style docs README.md
rg -n '/[U]sers/|[A-Za-z]:\\\\' guideforge run.py scripts config prompts style docs README.md
rg -n 'gpt-[0-9]|o[134]-|codex-[0-9]' guideforge config prompts style
```

Each scan returned no matches. User model names remain unrestricted config strings. Runtime logs may contain discovered local paths; they are ignored runtime data rather than hard-coded application paths.

## Files created or changed

New Python modules: `guideforge/audio_mix.py`, `qc.py`, `versions.py`, `feedback.py`, `redo.py`, `stylefrom.py`, `fixtures.py`, `job_runtime.py`, and `stages/s10_qc.py`. New schemas: `guideforge/schemas/feedback.json`, `scene_patch.json`, `style_extract.json`. New prompt: `prompts/scene_patch.md`; the feedback and style extraction placeholders were replaced with the architect's exact templates.

Changed runtime files: `guideforge/config.py`, `cli.py`, `cleanup.py`, `core/hashing.py`, `core/stage.py`, `core/pipeline.py`, `render_manifest.py`, `schemas/render_manifest.json`, `stages/s05_script.py`, `s07_voice.py`, `s08_visuals.py`, `s09_render.py`, and `stages/qc.py`; also `config/default.json`. These changes add settings, fresh fingerprints, pins, feedback/override hashes, final audio/video output and QC.

New tests: `tests/test_part9.py`. Updated the required contract-version assertion in `tests/test_part8.py`. New docs: `docs/AUDIO.md`, `QC.md`, `REDO.md`, `PART9_ACCEPTANCE.md`; extended `README.md`, `docs/DECISIONS.md`, `EXPLAINED.md`, and `SCENE_PLAN.md`. Acceptance also added the explicit rule in `style/feedback_rules.md` and the four generated files under `style/profiles/tryout/`.

No Part 10 code was built. Real packaging, the Telegram bot and automatic publishing remain outside this part. The remaining verification limits are Windows execution, the originally blocked source job, and an unqualified full resume of the legacy owner-script job; the actual staged resume and all requested modification commands succeeded on the existing real job.
