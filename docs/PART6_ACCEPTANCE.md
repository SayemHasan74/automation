# Part 6 acceptance

Run on macOS, Python 3.12.16, 2026-12-10. Both the original Part 6 spec and its amendment were implemented; the amendment selects Codex image generation. No optional SDXL/Diffusers image model was downloaded. Part 7 was not started.

## Offline tests and dependency checks

```sh
source .venv/bin/activate
python -m pytest -q
python -m pip check
bash -n scripts/setup_mac.sh
```

Result: 221 tests passed, including every previous-part test. pip check reports no broken requirements. The shell setup script passes syntax checking. Tests use synthetic images, fake providers and the existing local Codex subprocess stub; none contacts the real network, Codex or image/depth models. Actual local service/hardware acceptance is listed separately below.

New tests cover image hashes/cropping, prompts, seeds, cache-key inputs, layer masks/inpainting, near-white normalization, fallback depth, asset moods and SFX, backgrounds/profiles, reference retries and text fallback, raw/depth cache reuse, GPU lifetime callbacks, Codex output discovery/validation, reference variants, stale-output rejection, secret scrubbing, daily/per-video quotas across resumes, timeout cleanup, optional Diffusers argument construction/float32/OOM recovery, and script-only offline completion.

## Doctor

```sh
python run.py doctor
```

Exit 0. torch imports, device is mps with shared/unified memory, Codex image provider is active and the saved login is ready. Diffusers is explicitly optional and not installed. Asset counts after the background check are backgrounds=2, music=0, sfx=0. Existing optional CUDA-unavailable, low-disk and empty external-service-credential warnings remain.

The current Codex CLI is 0.174.0-alpha.17. Setup dependencies were installed with `python -m pip install numpy opencv-python-headless` and `python -m pip install torch torchvision -r requirements-depth.txt`, using normal PyPI wheels. No requirements-image.txt installation or local image-model load was performed.

## Codex image setup and red-car test

```sh
python run.py images setup
python run.py images test "a red sports car on a coastal highway at sunset"
```

Both exited 0 using the real saved login and imagegen tool. Setup took 35.751 seconds and charged one image call; the red-car test took 35.783 seconds and charged one image call. Outputs are data/previews/image_setup.png and data/previews/image_test.png. Both are real generated portrait PNGs; the red-car image was visually inspected. The exact editable prompt is prompts/image_gen.md, and each expanded prompt/audit record is in data/logs/image_calls/.

The successful invocation was `codex exec --skip-git-repo-check --sandbox workspace-write -`, with the prompt on stdin and no model flag. Each result was copied to ./out.png in its isolated work directory before the provider validated and persisted it. docs/CODEX_IMAGEGEN.md records setup and reference results.

## Full URL and script-only dry runs

```sh
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part6 python run.py make "https://www.instagram.com/reel/TEST123/" --dry-run --force
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part6 python run.py make --script-file data/acceptance_part6/owner_script.txt --dry-run --force
```

URL job 20261210-034241-wxc6sc and script-only job 20261210-034250-z5v4up both reached awaiting_review. They used fake image/depth/TTS providers, real layer extraction, and no external tools or models for visuals. Their manifests and sheets are under their respective data/acceptance_part6/jobs/JOB_ID/08_visuals/v1 folders. The 40-word owner file is the same route narration used by Part 5, copied into the acceptance dataset.

## Background and asset commands

Created two small synthetic owner-controlled gradients, then ran:

```sh
python run.py bg add data/acceptance_part6/background_one.png --name test_one.png
python run.py bg add data/acceptance_part6/background_two.png --name test_two.png
python run.py bg set test_one.png
python run.py assets check
python run.py bg list
python run.py bg set none
```

Every command exited 0. The listing marked test_one.png active; assets check listed both images and warned about the intentionally empty music/SFX folders. The active background was cleared afterwards and original default visual.json bytes restored (the content was identical) so this test does not change the owner's style or invalidate the existing real narration. The two small fixture images remain in assets/backgrounds/ for review.

## Original Part 4–5 job: real visuals and service rejection

```sh
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part4 python run.py jobs resume 20261209-221615-n9fhn9 --up-to visuals
```

The run reused ingest v1, transcribe v1, understand v1, factcheck v2, script v3, scene_plan v3 and voice v1. Stage 08 ran for 240.514 seconds, producing four completed scenes before the fifth image call was rejected by the image service. Completed scenes: s1 generated; s2/s3/s4 restyled on the first attempt with dHash distance 32 each. All four were fresh raw images, with no text fallbacks. Depth succeeded where requested, and s1/s4 have fg.png/bg.png layers. The first foreground scene folder contains image.png, depth.png, fg.png, bg.png and meta.json.

The fifth call referenced a weapon inside an opened container. The upstream image tool returned HTTP 400, `moderation_blocked`, category `illicit`. The Codex subprocess returned exit 0 while reporting no produced image, so the provider correctly raised ImageError, marked visuals/job failed, and left no .done marker or complete visuals manifest. This is not a missing login or a local model problem. The rejected prompt was not altered or retried to get around the service decision.

The video used five charged image calls: four produced images and one was rejected. All four completed raw cache keys were verified against current inputs and exist. Their final scene files remain in data/acceptance_part4/jobs/20261209-221615-n9fhn9/08_visuals/v1/scenes/. A diagnostic contact sheet of completed scenes is data/previews/part6_partial_sheet.jpg; it is explicitly partial, not a completed stage artifact.

The requested original-job visuals.md/sheet.jpg and second full resume cannot be reported as passed because this stage did not finish. The ordinary resume path would reuse the four raw caches, but it was not invoked again on the rejected reference. An independent owner-script-only real job is used below to verify full stage output and completed-stage reuse without changing the blocked video's content.

## Windows and optional local-image hardware checks

Windows setup execution, NVIDIA VRAM measurements and optional SDXL generation were not available on this Mac. The default Windows setup path uses PyPI torch and depth dependencies; only -WithLocalImages installs the optional image stack/CUDA wheel. On the PC the GPU check is:

```powershell
nvidia-smi --query-gpu=memory.used --format=csv,noheader
python run.py jobs resume JOB_ID --up-to visuals
nvidia-smi --query-gpu=memory.used --format=csv,noheader
```

GPU release callbacks are verified in offline tests on success/failure boundaries. The macOS setup script was syntax checked; its dependency commands, migration and doctor were run separately. No hardware claim is made for the Windows PC.

## Static checks

```sh
rg -n --hidden -g '!.venv/**' -g '!data/**' -g '!__pycache__/**' -g '!.pytest_cache/**' -e '[/]Users[/]' -e '[C]:[\\]' -e 'shell[[:space:]]*=[[:space:]]*True' .
rg -n -g '!config/default.json' -g '!.venv/**' -g '!data/**' -e 'stabilityai[/]' -e 'depth-anything[/]' .
```

No prohibited matches. Configured local image/depth model identifiers occur only in config/default.json. Committed LLM model choices and task/default model strings remain empty. All application subprocesses still pass through subprocess_utils and operating-system behavior stays in platform_utils.

## Files

See the Part 6 section in docs/EXPLAINED.md for every new file (two to four plain sentences each) and the complete changed-file inventory. Main additions are the shared Codex runner/image provider, optional local provider, depth providers, GPU lifetime helper, assets/visual/layer helpers, stage 08, image CLI/prompt, dependency lists, offline tests, two small background fixtures, and documentation. Config, protocols, registry, pipeline/quotas, Whisper releaser, CLI/doctor, setup scripts and earlier compatibility modules were updated. The Part 1 visuals stub was removed; later rendering/QC stubs remain unchanged.


## Complete real owner-script visuals and cache verification

The existing owner-written script-only job has no source references. This independent job verifies full real visual preparation without changing or retrying the rejected source-video scene.

```sh
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part5_script_only python run.py jobs resume 20261210-030403-zavo8p --up-to visuals
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part5_script_only python run.py jobs show 20261210-030403-zavo8p --stage visuals
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part5_script_only python run.py jobs resume 20261210-030403-zavo8p --up-to visuals
```

Initial real stage completion: 172.097 seconds, five generated scenes, zero restyles, zero text fallbacks, zero initial raw cache hits. Exactly five charged image calls produced the five images, with real Depth Anything maps and foreground layers where requested. The job is queued at the requested visuals boundary; rendering/review have not run. A second identical resume reused the completed visuals v1 and made zero image calls.

To also exercise actual per-image cache reads through run_job (rather than only the completed-stage shortcut), the optional music toggle was temporarily disabled, then restored with the same commands. This changes the stage selection metadata while keeping every image input unchanged:

```sh
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part5_script_only GUIDEFORGE__MUSIC__ENABLED=false python run.py jobs resume 20261210-030403-zavo8p --up-to visuals
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part5_script_only python run.py jobs resume 20261210-030403-zavo8p --up-to visuals
```

Both completed: v2 in 2.845 seconds, v3 in 2.766 seconds. Each reports cached_count=5 and all five scenes cached=true. The image_calls directory still contains exactly five records, confirming zero new generations or quota charges. The final v3 has the original music setting restored; no local.json/default config was changed. Earlier versions remain intact.

Final sheet: data/acceptance_part5_script_only/jobs/20261210-030403-zavo8p/08_visuals/v3/sheet.jpg. It was visually inspected. Every final image is 1080x1920; each depth/layer output matches that size, depth is 8-bit L, foreground is RGBA, and the stage has a committed .done marker. Foreground scene_2 contains image.png, depth.png, fg.png, bg.png and meta.json.

### visuals.md

# Visuals

Narration length for music: 14.560 seconds

| Scene | Kind | Prompt | Strength | Distance | Depth/layers | Warnings |
| --- | --- | --- | --- | --- | --- | --- |
| scene_1 | generated | Vertical view of a narrow passage beside bold orange shippin | None | None | yes/no |  |
| scene_2 | generated | Vertical side view of a casually dressed character carefully | None | None | yes/yes |  |
| scene_3 | generated | Vertical view from behind a character pausing beside orange  | None | None | yes/yes |  |
| scene_4 | generated | Vertical side view of a character taking a measured step alo | None | None | yes/yes |  |
| scene_5 | generated | Vertical wide view of waterfront containers with a character | None | None | yes/no |  |

- Warning: No music file for mood calm
- Warning: scene_1: missing SFX whoosh
