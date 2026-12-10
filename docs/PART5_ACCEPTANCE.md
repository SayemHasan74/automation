# Part 5 acceptance results

Run on macOS, Python 3.12.16, 2026-12-10. Part 6 was not started. Windows execution and the remote Python 3.11 CI matrix were not available locally.

## 1. Offline tests

```sh
source .venv/bin/activate
python -m pytest -q
python -m pip check
```

Result: 191 passed, including all previous parts. Tests used fake Edge chunks/providers, the local Codex process stub and marked local ffmpeg integration; none used network or real Codex. The new tests cover style isolation, bounded owner inputs, skipped stages, owner authority, 85-percent order retention, actual timing math, pronunciation, fallback methods, PCM trimming, per-beat caches, retry reuse and offline voice listing.

## 2. Doctor

```sh
python run.py doctor
```

Exit 0. New row: edge_tts PASS, Imports successfully. Optional CUDA-unavailable, low-disk and empty-credential warnings remain; CPU and saved Codex login work.

## 3. Styles

```sh
python run.py styles list
```

Exit 0. Initially showed default with the root style files, including voice.json and pronunciation.json. After the requested profile creation it also shows calm and its copied overrides. The default profile hash excludes profiles/, so adding calm does not change the effective default bundle.

## 4. Real Edge preview

```sh
python run.py voices preview en-GB-RyanNeural
python run.py voices list --lang en --gender Male
```

Both exited 0. Preview: data/previews/voice_en-GB-RyanNeural.wav; duration 4.416 seconds; mono 16-bit PCM, 48000 Hz. It was synthesized by the real Edge service and converted with ffmpeg. Filtered live voice discovery returned English male voices including Ryan. This file is real speech, not the silent fake provider.

## 5. Both full dry-run paths

```sh
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part5 GUIDEFORGE__LIMITS__MAX_VIDEOS_PER_DAY=20 python run.py make "https://www.instagram.com/reel/TEST123/" --dry-run --force
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part5 python run.py make --script-file data/acceptance_part5/uploads/owner_script.txt --notes "calm tone" --dry-run
```

The URL job 20261210-030325-v0cz1n reached awaiting_review. Script-only dry job 20261210-030154-5xlixa also reached awaiting_review; its first four stages are skipped and stage 07 writes real silent WAV/timing artifacts. An initial offline owner-screen-keyword punctuation issue was fixed, and resuming reused the completed earlier versions.

The process-local data/quota overrides isolate these checks and do not edit committed defaults or config/local.json. A previously created script-only key is still detected as a duplicate; use --force when deliberately repeating the same input in the same dataset.

## 6. Real continuation of the Part 4 job

```sh
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part4 python run.py jobs resume 20261209-221615-n9fhn9 --up-to voice
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part4 python run.py jobs show 20261209-221615-n9fhn9 --stage voice
```

Exit 0, status queued at the requested boundary. Its old unimplemented fake-TTS placeholder was migrated to the current Edge setting without changing its creation snapshot. New writing-style defaults regenerated the script/scene plan. Actual narration duration: 41.475 seconds; voice en-GB-RyanNeural; all seven beats used provider alignment. Its output path is:

```text
data/acceptance_part4/jobs/20261209-221615-n9fhn9/07_voice/v1/narration.wav
```

### voice.md

# Voice

Duration: 41.475 seconds
Voice: en-GB-RyanNeural (edge_tts)
Cache hits: 0

- b1: 300–4571 ms [provider] An orange container holds a revolver in this unconfirmed GTA six footage.
- b2: 4696–10047 ms [provider] To find the container yard, use the marked map destination on the port peninsula as your starting point.
- b3: 10297–17111 ms [provider] To reach the orange container, climb the stacked shipping containers. Follow that route until you reach the orange doors.
- b4: 17361–24546 ms [provider] To get inside, cut the orange container's door lock, then open it. Opening it brings crime reporting and police.
- b5: 24796–31336 ms [provider] To locate the revolver, look on the crate inside the opened container. You can also collect loot from inside.
- b6: 31586–37774 ms [provider] To finish the pickup, collect the revolver from the crate. You can then aim it outside the container entrance.
- b7: 38024–40775 ms [provider] Watch the next video for another GTA find.


### First twelve words.json entries

```json
[
  {
    "word": "An",
    "start_ms": 300,
    "end_ms": 396,
    "beat_id": "b1",
    "scene_id": "s1",
    "emphasis": false
  },
  {
    "word": "orange",
    "start_ms": 409,
    "end_ms": 721,
    "beat_id": "b1",
    "scene_id": "s1",
    "emphasis": true
  },
  {
    "word": "container",
    "start_ms": 733,
    "end_ms": 1183,
    "beat_id": "b1",
    "scene_id": "s1",
    "emphasis": false
  },
  {
    "word": "holds",
    "start_ms": 1196,
    "end_ms": 1484,
    "beat_id": "b1",
    "scene_id": "s1",
    "emphasis": false
  },
  {
    "word": "a",
    "start_ms": 1496,
    "end_ms": 1546,
    "beat_id": "b1",
    "scene_id": "s1",
    "emphasis": false
  },
  {
    "word": "revolver",
    "start_ms": 1559,
    "end_ms": 2009,
    "beat_id": "b1",
    "scene_id": "s1",
    "emphasis": true
  },
  {
    "word": "in",
    "start_ms": 2021,
    "end_ms": 2121,
    "beat_id": "b1",
    "scene_id": "s1",
    "emphasis": false
  },
  {
    "word": "this",
    "start_ms": 2133,
    "end_ms": 2321,
    "beat_id": "b1",
    "scene_id": "s1",
    "emphasis": false
  },
  {
    "word": "unconfirmed",
    "start_ms": 2333,
    "end_ms": 2983,
    "beat_id": "b1",
    "scene_id": "s1",
    "emphasis": true
  },
  {
    "word": "GTA",
    "start_ms": 2996,
    "end_ms": 3645,
    "beat_id": "b1",
    "scene_id": "s1",
    "emphasis": false
  },
  {
    "word": "six",
    "start_ms": 3659,
    "end_ms": 3971,
    "beat_id": "b1",
    "scene_id": "s1",
    "emphasis": false
  },
  {
    "word": "footage.",
    "start_ms": 3983,
    "end_ms": 4508,
    "beat_id": "b1",
    "scene_id": "s1",
    "emphasis": false
  }
]
```

## 7. Real owner mode with a source video

Created this exact 40-word UTF-8 file at data/acceptance_part5/uploads/owner_script.txt:

```text
There may be a useful route beside these containers. You start near the water and climb carefully toward the orange doors. Check your position before moving forward. Keep your approach calm and deliberate. Next time, explore another route with me.
```

Then ran:

```sh
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part5 GUIDEFORGE__LIMITS__MAX_VIDEOS_PER_DAY=20 python run.py make data/acceptance_part4/downloads/instagram_Dgj0vwWzeDN/source.mp4 --script-file data/acceptance_part5/uploads/owner_script.txt --notes "calm tone" --up-to voice --force
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part5 python run.py script check 20261210-030403-soyw02
```

Exit 0, status queued. script check prints the expected owner-length warning then PASS. Narration duration: 14.575 seconds; Ryan voice; all five beats provider-aligned. Source fact checking was retained as advice and did not impose minimum usable claims on owner narration.

### script.md

# A Useful Route Beside the Containers

Mode: owner_script
Warning: Owner script length 40 is outside 100..134 words; the owner decides
Words: 40; estimated seconds: 15.38

## Hook alternatives

- You start near the water and climb carefully toward the orange doors.
- Check your position before moving forward.
- Keep your approach calm and deliberate.

## 1 — hook

There may be a useful route beside these containers.

Claims: none; words: 9; estimated seconds: 3.46

## 2 — tip

You start near the water and climb carefully toward the orange doors.

Claims: none; words: 12; estimated seconds: 4.62

## 3 — tip

Check your position before moving forward.

Claims: none; words: 6; estimated seconds: 2.31

## 4 — tip

Keep your approach calm and deliberate.

Claims: none; words: 6; estimated seconds: 2.31

## 5 — closer

Next time, explore another route with me.

Claims: none; words: 7; estimated seconds: 2.69

### voice.md

# Voice

Duration: 14.575 seconds
Voice: en-GB-RyanNeural (edge_tts)
Cache hits: 0

- 1: 300–3131 ms [provider] There may be a useful route beside these containers.
- 2: 3256–6764 ms [provider] You start near the water and climb carefully toward the orange doors.
- 3: 7014–9160 ms [provider] Check your position before moving forward.
- 4: 9410–11289 ms [provider] Keep your approach calm and deliberate.
- 5: 11539–13875 ms [provider] Next time, explore another route with me.


## 8. Script-only real run

```sh
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part5_script_only python run.py make --script-file data/acceptance_part5/uploads/owner_script.txt --up-to voice
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part5_script_only python run.py script check 20261210-030403-zavo8p
```

A separate dataset avoids conflicting with the deliberately identical dry-run source key. Exit 0; job 20261210-030403-zavo8p is queued at voice. Direct DB inspection confirms ingest, transcribe, understand and research_factcheck are all skipped; script, scene_plan and voice are done. There are no source reference frames. script check warns about the intentionally short owner target and prints PASS. Real narration exists, is 14.560 seconds, and every beat uses provider timings.

### voice.md

# Voice

Duration: 14.560 seconds
Voice: en-GB-RyanNeural (edge_tts)
Cache hits: 0

- hook: 300–3131 ms [provider] There may be a useful route beside these containers.
- tip_1: 3256–6764 ms [provider] You start near the water and climb carefully toward the orange doors.
- tip_2: 7014–9160 ms [provider] Check your position before moving forward.
- tip_3: 9410–11289 ms [provider] Keep your approach calm and deliberate.
- closer: 11539–13860 ms [provider] Next time, explore another route with me.


## 9. Calm profile / Sonia

```sh
python run.py styles new calm --from default
python run.py voices set en-GB-SoniaNeural --style calm
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part5 GUIDEFORGE__LIMITS__MAX_VIDEOS_PER_DAY=20 python run.py make data/acceptance_part4/downloads/instagram_Dgj0vwWzeDN/source.mp4 --style calm --up-to voice --force
```

All exited 0. Job 20261210-030735-kfck9b is queued at voice and used the actual Sonia profile voice, as confirmed in voice.json and voice.md. Duration: 41.563 seconds; seven provider-aligned beats. The new profile remains in the source tree as an editable acceptance example. Repeating styles new with the same name correctly refuses to overwrite its existing files; use voices set to update it.

### voice.md

# Voice

Duration: 41.563 seconds
Voice: en-GB-SoniaNeural (edge_tts)
Cache hits: 0

- b1: 300–4510 ms [provider] Cash and a revolver wait inside an orange GTA shipping container.
- b2: 4635–11143 ms [provider] The GTA game and mode are unknown. To find this loot spot, head to the waterfront container yard.
- b3: 11393–18090 ms [provider] To reach the orange container, climb the neighboring containers. Cross their roofs until you reach the orange one.
- b4: 18340–24473 ms [provider] Expect police attention when you break into the container. The break in also gives you a wanted level.
- b5: 24723–31036 ms [provider] To get inside, you need to open the locked doors. Use a cutting tool on the orange container's lock.
- b6: 31286–37545 ms [provider] Once the doors are open, you can collect the loot. Pick up the cash and revolver inside the container.
- b7: 37795–40863 ms [provider] Watch the next guide for another GTA find.


## 10. Source checks

```sh
rg -n --hidden -g '!.venv/**' -g '!data/**' -g '!__pycache__/**' -g '!.pytest_cache/**' -e '[/]Users[/]' -e '[C]:[\\]' -e 'shell[[:space:]]*=[[:space:]]*True' .
```

No prohibited matches (rg exit 1 means no match). Committed LLM model names remain empty/free-text; new voice names are the explicitly requested configuration/profile choices, not hard-coded LLM models. All GuideForge process calls still use subprocess_utils, and platform-specific file replacement remains in platform_utils.

## Files created or changed

The Part 5 EXPLAINED.md section lists every new file with its role: styles/input/owner modules, PCM and alignment helpers, real Edge provider and voice stage, voice CLI, owner prompt, editable voice/pronunciation files, calm profile copies, new tests and INPUTS.md. This acceptance report is also new.

Changed files include requirements/default config/Pydantic/protocols, fake TTS and provider registry, source-less job creation and skipped-stage pipeline logic, owner-aware script/factcheck/scene handling, input hashes/profile refresh, CLI/doctor/job inspection, atomic binary helper, style defaults and documentation. Existing schema/protocol behavior remains backward compatible; no Part 6 implementation was added.
