# Part 11 acceptance — actual local run

Run on macOS with the repository's Python environment, Node, FFmpeg and Remotion. Providers were fake; rendering and frame/music measurements used installed tools. Windows was not available locally; the existing CI matrix covers macOS and Windows. No real publishing or new paid-model call was made.

## Verification

| Check | Actual result |
| --- | --- |
| `.venv/bin/python -m pytest -q` | 338 passed; the final post-edit log is `data/part11_release_tests.log` |
| `npm test` in remotion | 208 passed, 2 test files |
| `npm run typecheck` in remotion | Exit 0 |
| `npm run check-vocab` in remotion | Exit 0; vocabulary implementations match |
| Original seven redo regressions before the fix | 7 failed, saved in `data/part11_redo_before.log` |
| Same seven immediately after the fix | 7 passed, saved in `data/part11_redo_after.log` |
| Expanded feedback tests | All seven cases exercise plain Python, CLI and Telegram; pins, no-change and unchanged-content reuse are covered |
| `python run.py doctor` | Exit 0; OpenCV, Pillow and numpy import; built-in profiles pass. Existing tryout warns that it inherits two missing files; unconfigured publishing accounts remain warnings. |
| Static scan and `git diff --check` | No forbidden shell invocation, machine path literal, credential literal or whitespace errors. No new fixed model choice. Scan: `data/part11_static_scan.json`. |

The full Python test log is kept separately from the renderer checks: `data/part11_node_tests.log`, `data/part11_typecheck.log` and `data/part11_vocab.log`.

## CLI acceptance commands and their results

The driver selected `app.data_dir=data/part11_acceptance/runtime`, fake LLM/download/transcribe/image/depth/voice/discovery providers and export publishing through environment overrides. It used 320×568 output and 128×224 generated fixtures to keep this test quick. The machine's local settings and the owner's background selection were preserved. Music fixtures and local discovery edits were restored after testing.

The exact installed interpreter launched every `python` command below. File arguments are written relative to the repository here; the runtime command log includes the equivalent resolved local paths. Full records are in `data/part11_acceptance/commands.json`.

| Command | Exit | Output log |
| --- | --- | --- |
| `python run.py make https://www.instagram.com/reel/PART11ACCEPT/ --dry-run --force` | 0 | `data/part11_acceptance/01.log` |
| `python run.py redo 20261211-141952-c2xeu8 --feedback "make the hook punchier" --explain` | 0 | `data/part11_acceptance/02.log` |
| `python run.py redo 20261211-141952-c2xeu8 --feedback "make the voice slower" --explain` | 0 | `data/part11_acceptance/03.log` |
| `python run.py redo 20261211-141952-c2xeu8 --feedback "make the visuals darker" --explain` | 0 | `data/part11_acceptance/04.log` |
| `python run.py styles list` | 0 | `data/part11_acceptance/05.log` |
| `python run.py styles show car-guide` | 0 | `data/part11_acceptance/06.log` |
| `python run.py stylefrom tryout-images data/part11_acceptance/fixtures/image1.png data/part11_acceptance/fixtures/image2.png --overwrite` | 0 | `data/part11_acceptance/07.log` |
| `python run.py media add 20261211-141952-c2xeu8 data/part11_acceptance/fixtures/image1.png --scene 1` | 0 | `data/part11_acceptance/08.log` |
| `python run.py media frames 20261211-141952-c2xeu8 data/part11_acceptance/fixtures/test.mp4 --count 3 --pick auto` | 0 | `data/part11_acceptance/09.log` |
| `python run.py jobs resume 20261211-141952-c2xeu8 --from-stage visuals --dry-run` | 0 | `data/part11_acceptance/10.log` |
| `python run.py music analyze energetic_part11_0.wav` | 0 | `data/part11_acceptance/11.log` |
| `python run.py sources add https://example.test/creator car-guide` | 0 | `data/part11_acceptance/12.log` |
| `python run.py sources list` | 0 | `data/part11_acceptance/13.log` |
| `python run.py discover --dry-run --show-dropped` | 0 | `data/part11_acceptance/14.log` |
| `python run.py bot --selftest` | 0 | `data/part11_acceptance/15.log` |

The accepted job is `20261211-141952-c2xeu8`. Its latest video is `data/part11_acceptance/runtime/jobs/20261211-141952-c2xeu8/09_render/v5/final.mp4`, and it stops at awaiting_review.

The hook redo changed two script fields. The slower-voice redo changed speech rate and duration, which changed the final frame count. The darker-visuals redo changed three generated scene images; scenes already using a fixed background are not falsely reported as changed. Each command printed routing before running and saved before/after reports alongside the new stage versions.

`styles list` showed default, calm, car-guide and update-news, plus existing experimental profiles. `styles show car-guide` printed its topic and effective files. Screenshot extraction created tryout-images with two references, a swatch and reports. A final palette-only rerun after correcting compression measurement is recorded in `data/part11_acceptance/stylefrom_measured.log`: primary source colours include #AE395C, #267795 and #DCAC31.

The media run used scene 1 as_is, scene 2 as a restyled extracted frame, and the remaining planned scene modes. The source test pattern yielded only one sufficiently distinct usable frame out of three requested; the tool printed that warning rather than inventing two more. Image usage stayed at zero with fake providers (`image_quota.json`); an additional unit test forbids any image-provider call for as_is scenes.

The generated three-second tone measured -21.8 LUFS, an estimated 166.67 BPM and high energy. The selection service then chose three different tracks for three jobs: energetic_part11_0.wav, energetic_part11_2.wav and energetic_part11_1.wav. See `music_choices.json`; the temporary installed tracks were removed afterward.

Discovery showed all ten fake candidates dropped because the known topic “GTA guide” matched. The source list showed the test creator with car-guide style. Separate tests cover model-pass failure, invalid IDs, the seventy-percent guard and flat own-channel sync without network.

The bot selftest exited zero and printed 65 messenger events. It exercised source saving, make, review, explicit export approval, redo with real before/after messages, style buttons, a draft photo, background/music choices, frame extraction and media listing. The full printed transcript is `data/part11_acceptance/15.log`; a portable readable copy follows in PART11_TELEGRAM_TRANSCRIPT.md.

## Blocked real job

`GUIDEFORGE__APP__DATA_DIR=data/acceptance_part4 python run.py jobs resume 20261209-221615-n9fhn9 --from-stage visuals` was actually attempted. It exited 1 with ImageSafetyError: the job contains a previous explicit image safety rejection. It stopped before another image-generation request, rather than removing references to get around moderation. Full error: `data/part11_old_job_resume.log`.

Technical reference-capability failures do use the tested unique fallback sequence and single logical quota charge. That support does not remove this job's provider safety rejection.

## Limits of this run

Live Telegram delivery, own-channel network sync, real Codex style/image calls and platform uploads were not exercised. They were tested through fake boundaries. The pre-existing real safety-blocked job remains blocked. No Windows machine was used, no optional large image model was downloaded, and no Part 12 dashboard or Part 13 server was started.

The previously requested exact map sequence, source-detail preservation and centered gameplay/caption layout remain saved in OWNER_VIDEO_REQUIREMENTS.md for the next task.
