# Part 7 acceptance

Run on macOS with Python 3.12.16 and Node 26.12.1 on 2026-12-10. Remotion 4.0.549, React 19.3.1, Fiber 9.8.2, Three 0.187.0, TypeScript 5.9.3 and Vitest 4.1.12 are pinned exactly. All 30 locked @remotion packages use the same 4.0.549 version. No SDXL image model was installed or downloaded, and Part 8 was not started.

## 1. Tests, types and vocabulary

```sh
source .venv/bin/activate
python -m pytest -q
cd remotion
npm test
npm run typecheck
npm run check-vocab
npm ci --dry-run --ignore-scripts
cd ..
python -m pip check
bash -n scripts/setup_mac.sh
bash -n scripts/update_mac.sh
```

234 Python tests passed, including all previous parts and a real local three-second 270x480 render. The marked Node integration uses already-installed packages/browser, generates local synthetic files, and checks visible image pixels as well as video metadata. Other process tests use the repository's local stub Node, never real Codex or the network. The Part 5 skipped-count assertion is scoped to its four source stages to allow Part 7's intentional Node-free render skip.

189 Node tests passed. They cover every move/focus at intensities 0, 0.5 and 1 for portrait/landscape aspects, all sampled frustum corners, endpoint motion, determinism, easing, transitions, overlap caps and contiguity. Type checking and vocabulary synchronization passed. npm ci dry-run validates the lockfile; npm audit reports zero vulnerabilities. pip check reports no broken requirements; both shell scripts pass syntax checks.

## 2. Doctor and browser setup

```sh
python run.py doctor
cd remotion
node node_modules/@remotion/cli/remotion-cli.js browser --help
node node_modules/@remotion/cli/remotion-cli.js browser ensure
node scripts/browser-status.mjs
```

Doctor exits 0 and shows node, installed Remotion packages, the package-bin CLI and ensured Chrome Headless Shell as PASS. CLI help confirms `browser ensure`. The renderer's selected browser version is 158.0.8127.2-remotion-v3 for this installed release. Status checking is read-only and does not download. Existing optional low-disk, missing external-service credentials and unavailable CUDA warnings remain.

Python resolves the actual CLI entry from @remotion/cli/package.json bin.remotion and invokes it with shutil.which('node'). No .cmd or shell wrapper is used for application rendering.

## 3. Motion demo

```sh
python run.py motion demo
```

Succeeded. Output: data/previews/motion_demo.mp4. Duration 25.000 seconds, 750 frames at 30 fps, 540x960 output from scale 0.5. Final render time: 19.992 seconds; GL: angle; no fallback or no-edges limiter warnings. The demo covers all five cameras in both full_image and split layouts, and cycles depth_wipe, whip, fade and cut. Sample frames were visually inspected.

An initial three-second smoke command also passed: `python run.py motion demo --scene-seconds 0.3 --scale 0.25 --out data/previews/motion_smoke.mp4`. Its first cold invocation took 60.424 seconds including browser availability/setup overhead; it is not the final full demo timing.

## 4. Full dry-run pipeline with the real renderer

```sh
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part7 python run.py make "https://www.instagram.com/reel/TEST123/" --dry-run --force
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part7 python run.py jobs resume 20261210-150212-8ybn3k --dry-run
```

Job 20261210-150212-8ybn3k reached awaiting_review with a real silent render from fake images. After the large-texture fix, resume reused stages 01–08, created render v2, and reached awaiting_review again. No GPU model, image service or external source download was used. Nodes without the project record render as skipped with an explicit warning; the offline tests verify that path and fake-export compatibility.

## 5. Real job render and contact sheet

The original source-video job 20261209-221615-n9fhn9 still lacks a finished visuals stage because of Part 6's image-service moderation rejection. Its rejected prompt was not retried or altered. It cannot honestly be reported as passing the requested source-job render command.

For the completed real owner-script job from Parts 5–6, ran:

```sh
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part5_script_only python run.py render 20261210-030403-zavo8p
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part5_script_only python run.py jobs show 20261210-030403-zavo8p --stage render
```

The render command uses run_job with from_stage=render and up_to=render. Finished scene/voice/visual files are read without restarting generation. Final accepted version: 09_render/v3. Output is queued at the requested render boundary; it has not been approved or published.

Video: data/acceptance_part5_script_only/jobs/20261210-030403-zavo8p/09_render/v3/video_noaudio.mp4.

Sheet: data/acceptance_part5_script_only/jobs/20261210-030403-zavo8p/09_render/v3/render_sheet.jpg.

ffprobe confirms 437 frames, 14.567 seconds, 1080x1920, 30 fps, H.264 and no audio stream. Total stage time, including per-scene stills and sheet: 28.262 seconds. GL: angle. All five stills and sampled video frames at 0, 0.5, 4, 8 and 13.5 seconds were checked for visible pictures, and the contact sheet was visually inspected. Public assets were deleted after successful verification; the manifest, video, stills and sheet remain.

The first experimental renders passed metadata checks but visual inspection revealed late-loaded textures could produce black frames. Those experimental v1/v2 outputs are superseded, not accepted deliverables. SceneAssets now preloads every image/depth/layer/shadow before mounting ThreeCanvas. The regression test uses large uncompressed textures and checks actual rendered pixels, and the final v3 video/stills were regenerated and inspected.

### render.md

# Render

Frames: 437; duration: 14.567 seconds
Size: 1080x1920; fps: 30
GL: angle; render seconds: 28.262
Audio: muted (Part 9 adds mixing).
- Warning: [NO-EDGES] scene scene_2: intensity 0.500 -> 0.397; margin 1.350

## 6. Real scene preview

```sh
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part5_script_only python run.py preview 20261210-030403-zavo8p --scene scene_1 --frame 30
```

Succeeded, final invocation 1.910 seconds with angle. The visually inspected PNG is data/acceptance_part5_script_only/previews/20261210-030403-zavo8p_frame_30.png (540x960). Its temporary public directory was rebuilt from finished source artifacts and removed afterwards. This demonstrates preview works after the stage public directory has been cleaned.

## 7. No-edges warnings

The real job log and render.json contain exactly one unique limiter warning:

```text
[NO-EDGES] scene scene_2: intensity 0.500 -> 0.397; margin 1.350
```

This is an automatic amplitude reduction, not a render failure. The full demo emitted no limiter warnings. Unit tests verify the final margins and frustum corner coverage within tolerance for all requested move/focus/intensity/aspect combinations.

## 8. Static checks and portability

```sh
rg -n 'Math[.]random|useFrame|Date[(]' remotion/src
rg -n --hidden -g '!.venv/**' -g '!data/**' -g '!**/node_modules/**' -g '!__pycache__/**' -g '!.pytest_cache/**' -e '[/]Users[/]' -e '[C]:[\\]' -e 'shell[[:space:]]*=[[:space:]]*True' .
```

No prohibited source matches; dependency/generated directories are excluded. Windows-style command arguments are constructed from the temporary test root, without embedding machine-specific absolute paths. All process calls use subprocess_utils, UTF-8 and mandatory timeouts; timeouts kill process trees. The Node integration skips cleanly when packages/browser are absent.

Windows setup/render execution was not available on this Mac. This folder has no Git repository, so package-lock.json was created and validated as a source file but no Git commit could be made. Setup/update scripts use npm ci when the lockfile is present, with npm install only as the specified missing-lock fallback, then ensure the browser. No Remotion 5 upgrade, text/captions, audio mix, QC or redo implementation was added.

## Files created and changed

The Part 7 section of docs/EXPLAINED.md lists every new file with its role and the full changed-file inventory. Main additions are the pinned Remotion project/lock, reusable motion components, Python render assets/manifest/schema/process layer, stage 09, demo/preview CLI helpers, local Node fixtures, tests, MOTION.md and this report. Config/style defaults, setup/update scripts, doctor/CLI, pipeline cache inputs and documentation were updated.
