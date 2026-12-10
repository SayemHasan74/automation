# Part 8 acceptance

Run on macOS, Python 3.12.16, Node 26.12.1, 2026-12-10. Part 9 was not started. No SDXL/image model was installed or downloaded.

## 1. Tests and locked dependencies

```sh
source .venv/bin/activate
python -m pytest -q
cd remotion
npm test
npm run typecheck
npm run check-vocab
npm ci --dry-run --ignore-scripts
npm audit --audit-level=moderate
cd ..
python -m pip check
```

242 Python tests pass, including the previous parts and the marked local three-second Node composition with text/captions and visible-pixel checks. Pure/process tests use synthetic data, bundled fonts and the local stub Node; they never call real Codex or external services. 208 Node tests pass, including both WOFF1 files, the requested counter glyphs, cache keys, caption chunks, every entrance/exit endpoint and pop overshoot, stack/wrap fitting and behind-subject Z ordering. Type checking and the extended vocabulary check pass. npm audit finds zero vulnerabilities; pip check finds no broken requirements; npm ci dry-run validates the lockfile.

opentype.js 2.0.0 and @types/opentype.js 1.3.10 are pinned exactly. fonttools is added to requirements.txt. The temporary @fontsource/anton and @fontsource/montserrat packages were uninstalled after the requested Latin WOFF files and their full OFL notices were copied. They are absent from the final package dependencies/lockfile.

## 2. Fonts list

```sh
python run.py fonts list
```

Exit 0. Default heading is default_heading.woff (Anton 400); body is default_body.woff (Montserrat 700). After the add/set acceptance it also lists optional acceptance_body.ttf. Both default files have the WOFF1 wOFF signature, parse with OpenType and fontTools, and have their sources/full SIL OFL notices in assets/fonts/LICENSES.md. The active heading was restored to the default.

## 3. Font and glyph test

```sh
python run.py fonts test
```

Exit 0. Output: data/previews/glyph_test.png, 1600x900, angle GL, 2.153 seconds on the final diagnostic run. The line OAB8 PQRD g@ 069 is angled about 25 degrees, with a supplementary lowercase a below it. O/0 have open oval counters, A has an open triangle, B/8 have two counters, P/Q/R/D/6/9 have their expected openings, and the small g/a counters and @ ring remain open. Anton's condensed counters are narrow; these are not filled blobs.

The installed Three r187 no longer accepts the older winding boolean. The implementation flips path Y and uses even-odd contour classification with toShapes(), verified by hole-count geometry tests for every requested character. Initial diagnostic depth could physically obscure narrow counters at the angle, so the font diagnostic uses shallow extrusion/bevel only; normal videos use the full configurable values. See docs/DECISIONS.md.

## 4. Motion demo with text, captions and subject occlusion

```sh
python run.py motion demo
python run.py motion demo --scene-seconds 0.3 --scale 0.25 --captions flat --out data/previews/captions_flat_smoke.mp4
python run.py motion demo --scene-seconds 0.3 --scale 0.25 --captions off --out data/previews/captions_off_smoke.mp4
```

The final main demo succeeds at data/previews/motion_demo.mp4: 25.000 seconds, 750 frames, 540x960 at 30 fps, angle GL, 14.533 render seconds. It includes three-item stacks at layers 0/1/3, a layer-2 item visibly covered in its middle by the yellow foreground subject, and 29 synthetic caption words with one emphasis word. All requested enters appear: fly_in, rise, drop, tilt_in, scale_pop, fade. All requested exits appear: fly_out, sink, tilt_out, scale_out, fade.

The flat and off smoke videos each last 3.000 seconds and succeeded in 4.450 and 4.356 seconds respectively using angle. Flat uses CSS FontFace loading and the same phrase timing; off hides captions while preserving scene text. Sample frames were visually inspected. A cropped synthetic-text holding issue exposed by the first smoke was corrected by fitting actual glyph bounds across the scene camera path; the final holding text stays within the view.

## 5. Full dry-run pipeline

```sh
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part8 python run.py make "https://www.instagram.com/reel/TEST123/" --dry-run --force
```

Job 20261210-154204-grtq2m reached awaiting_review. Stage 09 uses the real renderer with fake images, the fake voice timings and real bundled fonts. After the final phrase-overlap fix, `GUIDEFORGE__APP__DATA_DIR=data/acceptance_part8 python run.py jobs resume 20261210-154204-grtq2m --dry-run` reran only the changed render and downstream stages and reached awaiting_review again. Its stills and video contain text/captions; no source download, image model, real TTS or LLM call was used. Nothing was approved or published.

## 6. Real job with finished Parts 5–7 prerequisites

The original source-video job 20261209-221615-n9fhn9 remains blocked at Part 6 because the image service rejected a reference. Its rejected prompt was not retried or altered. Acceptance uses the completed owner-script job carried through Parts 5–7:

```sh
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part5_script_only python run.py jobs resume 20261210-030403-zavo8p --from-stage render --up-to render
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part5_script_only python run.py jobs show 20261210-030403-zavo8p --stage render
```

Final stage folder: data/acceptance_part5_script_only/jobs/20261210-030403-zavo8p/09_render/v7. Stage contract version 2 reran rendering while retaining earlier versions. The job is queued at the requested boundary. Its video_noaudio.mp4 has 437 frames, 14.567 seconds, 1080x1920, 30 fps, H.264 and no audio stream. Text stacks and global pop3d captions are already in the picture; Part 9 adds audio later.

Video path: data/acceptance_part5_script_only/jobs/20261210-030403-zavo8p/09_render/v7/video_noaudio.mp4.
Sheet path: data/acceptance_part5_script_only/jobs/20261210-030403-zavo8p/09_render/v7/render_sheet.jpg.

Final stage seconds (including stills/sheet): 25.806 GL: angle. No missing-glyph or text-fallback warnings occurred; the single existing no-edges limiter warning is listed in the summary below. All five scene stills and multiple actual video frames were inspected. Public assets were deleted after success; previews rebuild their own copied files.

### render.md

# Render

Frames: 437; duration: 14.567 seconds
Size: 1080x1920; fps: 30
GL: angle; render seconds: 25.806
Audio: muted (Part 9 adds mixing).
- Warning: [NO-EDGES] scene scene_2: intensity 0.500 -> 0.397; margin 1.350

## 7. Scene preview

```sh
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part5_script_only python run.py preview 20261210-030403-zavo8p --scene scene_1 --frame 40 --out data/previews/part8_default_font.png
```

Succeeded in 2.029 seconds with angle. Output: data/previews/part8_default_font.png, 540x960. The useful route stack appears in accent at the upper scene anchor with extruded sides/shadow, and the timed word useful appears in the fixed lower caption layer. The first scene has a single headline item; the separate synthetic demo demonstrates multi-line overlap and behind-subject occlusion.

## 8. Font add/set/restore

An OFL body WOFF was converted locally with fontTools to data/previews/acceptance_body.ttf and renamed in its name table to GuideForge Acceptance Bold. Its glyph metrics/outlines remain the bundled Montserrat Bold source, and the conversion is noted in LICENSES.md. Then ran exactly:

```sh
python run.py fonts add data/previews/acceptance_body.ttf --name acceptance_body.ttf
python run.py fonts set heading acceptance_body.ttf
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part5_script_only python run.py preview 20261210-030403-zavo8p --scene scene_1 --frame 40 --out data/previews/part8_changed_font.png
python run.py fonts set heading default
```

All commands exited 0. The changed-font preview took 1.938 seconds. Compared with the default Anton image, useful route and the caption visibly use wider, rounder letterforms. Pixel comparison confirms a mean absolute RGB difference of 4.095. The default heading was restored, verified as an empty source fonts.heading value. Optional acceptance_body.ttf remains in assets/fonts with its licence note; no machine font was copied.

## 9. Static checks and unavailable checks

```sh
rg -n 'Math[.]random|useFrame|Date[(]' remotion/src
rg -n --hidden -g '!.venv/**' -g '!data/**' -g '!**/node_modules/**' -g '!__pycache__/**' -g '!.pytest_cache/**' -e '[/]Users[/]' -e '[C]:[\\]' -e 'shell[[:space:]]*=[[:space:]]*True' .
```

No prohibited source matches. Font paths are copied public-relative paths, and all processes retain list arguments, UTF-8 capture, mandatory timeouts and process-tree termination. Windows execution was not available locally. The project folder has no Git repository, so package-lock.json changes were created/validated but could not be committed. The original source job's blocked visuals were not completed. No Part 9 audio mixing/QC/redo work was implemented.

## Files created and changed

The Part 8 section of docs/EXPLAINED.md lists each new file and the changed-file inventory. Main additions are Python font/scheduling/CLI helpers, the two default WOFF fonts and OFL notices, an optional acceptance TTF, OpenType geometry/font caches, text layout/motion/lighting/meshes/stacks, caption chunk/pop3d/flat/off components, glyph diagnostics and tests. Manifest/schema/defaults, stage 09 version, text slots, vocabulary checks, lockfile and documentation were extended.

Phrase-overlap regression: when the two-frame preroll/six-frame tail windows overlap, the newest phrase whose speech has begun takes over immediately. The previous tail never delays the next spoken word; the final video was regenerated after this correction.
