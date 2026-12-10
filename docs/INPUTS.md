# Per-video inputs and style profiles

## Exact CLI

```sh
python run.py styles list
python run.py styles new calm --from default
python run.py voices set en-GB-SoniaNeural --style calm
python run.py voices set en-GB-RyanNeural
python run.py make VIDEO_OR_URL --style calm --notes "calm tone" --notes-file notes.txt --script-file owner.txt --up-to voice --force
python run.py make --script-file owner.txt --up-to voice
python run.py jobs notes JOB_ID "Use a calm tone"
python run.py jobs notes JOB_ID "Keep the closer short" --append
python run.py jobs script JOB_ID --file owner.txt
python run.py jobs resume JOB_ID --from-stage script --up-to voice
python run.py voices list --lang en --gender Male
python run.py voices preview en-GB-RyanNeural --text "Here is the secret spot most players miss in GTA six." --rate +0% --pitch +0Hz
python run.py jobs show JOB_ID --stage voice
```

Earlier make/model flags remain available. With no source, --script-file is required; the error is `A script-only job needs --script-file`. Existing source keys still require --force to create another job. A profile name is metadata and file selection, not a hard-coded writing personality: name a profile anything and edit its files to define its behavior.

## Profiles and precedence

`style/` is the default profile. Additional profiles live in `style/profiles/NAME/`. Each may override any subset of style_guide.md, visual.json, voice.json, feedback_rules.md, pronunciation.json and individual files inside examples/. Missing copies inherit the root file. The effective bundle is read at job creation and before every stage, and only its selected virtual file paths and contents are hashed. Unused profiles or a shadowed root file cannot invalidate the active profile.

config.style.active selects the default job profile. make --style overrides it for one job and stores the choice in the configuration snapshot and jobs.style_name. Unknown names report every available profile. styles new copies the chosen profile folder (default copies root files without recursively copying profiles); it refuses to overwrite an existing profile.

voice.json has voice/rate/pitch/volume strings. Nonempty values override config.tts values; empty/missing strings inherit config. pronunciation.json maps whole words/phrases to spoken forms; longest phrases win, uppercase keys are case sensitive. This transforms only synthesis input: captions and words.json retain the script's original tokens. The committed calm example was created by the acceptance command and selects the Sonia voice through its voice.json.

## Job-local files

| File | Meaning | Limit |
| --- | --- | --- |
| notes.txt | Trusted owner instructions for this video | 4000 characters |
| owner_script.txt | Owner-authoritative narration input | 6000 characters |
| owner_files/ | Extra references copied as-is, listed by relative path in job.json | 10 files, 2 MiB each |
| redo/script.txt | Feedback used when regenerating narration | Existing Part 4 behavior |
| redo/scene_plan.txt | Feedback used when regenerating scenes | Existing Part 4 behavior |

Notes and owner scripts are UTF-8 and normalize CRLF/CR to LF. Limits apply after newline normalization; append checks the combined notes. If both --notes-file and --notes are given, file content comes first followed by the inline text. Reference file content is copied unchanged; filenames use the shared portable sanitizer. References are not automatically read or injected into prompts: later parts must pass explicit variables.

Python entry points for the future Telegram bot are guideforge.inputs.add_notes, set_owner_script and add_owner_file. They take job_id plus text/file and optional config/root arguments. Notes changes print the next recommended command: jobs resume JOB_ID --from-stage script. No bot implementation is added here.

## What reruns

| Input change | Directly invalidated stages | Earlier stages |
| --- | --- | --- |
| notes.txt | script and scene_plan, then their consumers | ingest/transcribe/understand/factcheck reused |
| owner_script.txt content | script and scene_plan, then voice/consumers | Earlier stages reused when owner presence stays the same |
| Owner script first attached/removed | Owner-aware factcheck eligibility plus script/scene_plan | Source analysis remains reused |
| redo/STAGE.txt | Its named stage and consumers | Earlier stages reused |
| An effective profile file | Style-dependent stages and consumers | Source analysis and factcheck remain reused |
| An unused profile or shadowed root file | Nothing in the active profile | Everything reused |
| owner_files references | No current prompt reads them automatically | No stage invalidation until a later explicit reader is implemented |

When an owner script is attached to a job cancelled solely for too few verified tips, that specific cancellation is reopened as queued because the owner now supplies the facts. Risk and non-GTA cancellations remain intact. Normal generation still requires usable claim IDs, originality and configured length/tip counts.

## Owner mode

A nonempty owner_script.txt selects script_owner.md under the same script task/model/schema. The model only formats: split into beats, correct obvious typos, make symbols/numbers speakable and choose emphasis words. Code requires at least 85 percent SequenceMatcher similarity on normalized ordered word lists. It does not require claim IDs, check source originality or enforce normal tip counts. Standard owner scripts need one hook, one to eight tips and one closer; one/two-sentence input may instead use only a hook or hook plus closer.

Length outside the normal target is a warning. video.max_seconds remains a hard limit and the error states how many words to cut. Hook limits, speakability, unique IDs and emphasis rules remain enforced. At most one formatting repair is requested, then remaining problems raise ValidationFailure. script.json and result data identify mode=owner_script; ordinary output says mode=generated.

Source fact checking still runs as advice and writes factcheck.md when a video exists; the too-few-claims gate is bypassed. Existing blocked-risk and non-GTA rules are not bypassed. Because beats are indivisible, the owner formatter must split long passages at natural pauses to fit scenes.

## Script-only jobs

Their source_key is script: plus the first sixteen hex characters of SHA-256 of normalized script text. Stages 01-04 have committed skipped records and empty data, with the requested empty topic/context/claims/moments/risk bundle for understand. No source media, transcript, frames or network download is invented. The owner script is checked again on resume, so removing it causes the same clear required-script error.

Scene planning gets zero reference frames, so key_frame_restyle is invalid. Owner scripts with fewer beats than the normal minimum can use that smaller scene count, including one-scene scripts. For one/two-beat owner scripts only, the estimated-duration lower bound is advisory because lead-in and tail silence make real audio longer; the actual voice timeline still enforces scene_plan.min_scene_sec.

## Voice and cache

The voice stage creates one cached WAV per spoken beat, keyed by provider/voice/rate/pitch/volume/text. Changing one beat reuses the others. Cache WAV writes and metadata commits are atomic and malformed/incompatible-rate cache entries are regenerated. A transient failure retries the stage once, reusing beats already completed.

Provider word timings are preferred. Missing/less-than-60-percent matches use the configured transcriber when align_fallback is enabled, then estimated spacing if still insufficient. Method names and warnings are written per beat. Words retain original spelling and punctuation; pronunciation-expanded tokens share the corresponding original word's interval.

Silence trimming keeps 40 ms around audible 16-bit samples. All-silent fake clips keep their configured duration. Narration concatenation uses wave/PCM only: lead-in, half a beat gap after the hook, full other gaps, and tail. Actual timeline boundaries are derived from audio and gaps, never scene est_seconds. See SCENE_PLAN.md for the complete hand-editable output contract.

## Backgrounds, music and sound effects (Part 6)

Use only media you own or have licensed. Assets are committed normally so they sync between computers; keep large media reasonably small. Backgrounds accept png/jpg/jpeg/webp or mp4/mov/webm. Music accepts mp3/wav/m4a; SFX use the exact vocabulary stem, for example whoosh.wav, hit.mp3, ding.wav or riser.wav.

```sh
python run.py assets check
python run.py bg list
python run.py bg add path/to/background.png --name background.png
python run.py bg add path/to/background.png --name background.png --force
python run.py bg set background.png
python run.py bg set none --style calm
python run.py images setup
python run.py images test "a red sports car on a coastal highway at sunset" --style calm --seed 7
python run.py images test "a new stylized container yard" --reference path/to/reference.jpg --strength 0.8
python run.py jobs show JOB_ID --stage visuals
```

`bg set` writes the selected profile's visual.json (default is the root profile). Other fields are preserved, including inherited fields when the profile has no visual override yet. A background is used only for text_only layouts or abstract_background sources. Video backgrounds provide a first-frame preview and keep a relative background_video pointer for Part 7; this part does not render the video.

For music, assets/music/index.json optionally contains `[{"file":"track1.mp3","moods":["energetic","upbeat"]}]`. Unlisted tracks use their filename prefix before the first underscore as their mood. Matching tracks are selected deterministically per job. Missing requested music/SFX produces warnings and is omitted; `assets check` reports missing vocabulary choices and exits 0.

Editing effective style/background settings makes style-dependent stages stale under the existing style hash. Editing asset file contents or music index makes visuals stale and propagates to later stages; earlier narration/text stages are reused when their own inputs are unchanged. The Codex provider uses wording variants for references, while the optional local provider uses numeric --strength. images setup/test never downloads the optional SDXL model unless diffusers_local was explicitly configured.

The owner may replace scenes/SCENE_ID/image.png in a finished visuals version; keep the same final pixel size. visuals.json is the source of truth for all later visual stages. If replacing an image changes its composition, also review any existing depth/layer assets for that scene. Hand-edited words.json/timeline.json remain supported as documented above.
