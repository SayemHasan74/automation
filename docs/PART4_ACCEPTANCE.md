# Part 4 acceptance and supplied-video check

Executed on macOS with Python 3.12.16 on 2026-12-09. Part 5 was not started. Windows execution and the remote Python 3.11 CI matrix were not available locally.

## Setup for these checks

From the repository root:

```sh
source .venv/bin/activate
export GUIDEFORGE__APP__DATA_DIR=data/acceptance_part4
export GUIDEFORGE__LIMITS__MAX_VIDEOS_PER_DAY=10
```

These process-local overrides isolate acceptance jobs and allow multiple samples without changing the committed limits or config/local.json. The previously downloaded small Whisper model was copied into the isolated model cache rather than downloading the same weights again. No new credentials or cookies were needed.

## 1. Tests

```sh
python -m pytest -q
python -m pip check
```

Final suite: 167 passed. This includes all earlier parts, every requested script/scene rule, real ffmpeg integration and the Part 2 subprocess stub for repair testing. No test used a real Codex call or network access. pip check reported `No broken requirements found.`

## 2. Vocabulary

```sh
python run.py vocab show
```

Exit 0. It printed all twelve requested lists with the exact committed values. Scene-schema injection and vocabulary validation passed their unit tests.

## 3. Full fake pipeline

```sh
python run.py make "https://www.instagram.com/reel/TEST123/" --dry-run --force
python run.py jobs show 20261209-222233-6p2spd --stage scene_plan
python run.py script check 20261209-222233-6p2spd
```

Exit 0: `20261209-222233-6p2spd: awaiting_review`. The plan printed a five-scene table using only generated_background and abstract_background, and script check printed `PASS`. The fixed narration contains 44 words and uses the documented small fake-only validation target. Stages 04-06 made no provider calls. The compatibility fake-packaging rerun also retained awaiting_review and kept its hook equal to the spoken hook.

## 4. Live Part 3 source through scene_plan

```sh
python run.py make "https://www.instagram.com/reel/Dgj0vwWzeDN/" --up-to scene_plan --force
python run.py jobs show 20261209-221615-n9fhn9 --stage research_factcheck
python run.py jobs show 20261209-221615-n9fhn9 --stage script
python run.py jobs show 20261209-221615-n9fhn9 --stage scene_plan
```

Exit 0: `20261209-221615-n9fhn9: queued`, deliberately paused at scene_plan. The real download, Whisper, Codex understanding, search-enabled fact check, original script and scene planner all completed.

The fact check retained six usable claims: three confirmed by the model with independent source URLs and three explicitly unverified high-confidence visual claims. Its Markdown labels each status and includes notes. The script does not silently turn the unverified claims into settled facts.

Version 1 contained 105 spoken words, estimated at 40.38 seconds, with one hook, five tips and one closer. Its seven scenes passed every code validator. The full files remain under data/acceptance_part4/jobs/20261209-221615-n9fhn9/04_research_factcheck/v1/, 05_script/v1/ and 06_scene_plan/v1/.

## 5. Script check

```sh
python run.py script check 20261209-221615-n9fhn9
```

Printed `PASS`, exit 0, for both the original and regenerated live artifacts. Script JSON is authoritative; the command synchronizes derived narration and scene metadata after valid owner edits.

## 6. Style invalidation

Added this editable style bullet:

```text
- Keep each spoken beat to twenty words or fewer so it fits a short scene.
```

Then ran:

```sh
python run.py jobs resume 20261209-221615-n9fhn9 --up-to scene_plan
python run.py script check 20261209-221615-n9fhn9
```

The log explicitly reported `Reusing research_factcheck v1` along with ingest, transcribe and understand v1. Script and scene_plan generated new v2 directories and completed with exit 0. A database inspection confirmed exactly one factcheck version and two completed script/scene_plan versions.

Final live output: 112 words, estimated 43.08 seconds, seven scenes, no validation errors. The last script.md was opened and read. It follows the allowed container route but repeatedly emphasizes that the footage/game attribution is unverified; the caveat is appropriate to the source uncertainty, although the repetition makes the narration less natural and should be considered during human review.

Final artifact locations:

```text
data/acceptance_part4/jobs/20261209-221615-n9fhn9/04_research_factcheck/v1/factcheck.md
data/acceptance_part4/jobs/20261209-221615-n9fhn9/05_script/v2/script.md
data/acceptance_part4/jobs/20261209-221615-n9fhn9/06_scene_plan/v2/scene_plan.md
```

## 7. Source safety and model settings

```sh
rg -n --hidden -g '!.venv/**' -g '!data/**' -g '!__pycache__/**' -g '!.pytest_cache/**' -e '[/]Users[/]' -e '[C]:[\\]' -e 'shell[[:space:]]*=[[:space:]]*True' .
```

No matches; rg exit 1 means no prohibited matches. All committed llm.models values remain empty, model_choices remains empty, and model names continue to pass through as free text. The Part 2 Codex CLI provider was not changed. Every object in all committed output schemas was also checked for additionalProperties=false and complete required lists.

## Supplied video: requested post-implementation check

After the initial implementation and 165-test suite passed, the user's own local video was run exactly through the requested boundary:

```sh
python run.py make "$HOME/Downloads/Video by raw_fps [DgoQJzATtAa].mp4" --up-to scene_plan --force
python run.py jobs show 20261209-221341-uxjkf0 --stage understand
python run.py jobs show 20261209-221341-uxjkf0 --stage research_factcheck
```

The file exists and probes at 28.676644 seconds, 1440 by 2560, 60 fps, VP9 with audio. Its analysis described a Bugatti Divo vehicle-yard showcase rather than a demonstrated acquisition/driving method and produced only two claims. It was marked gameplay-based, but its risk list contained mod_or_cheat_tool and needs_verification.

The new factcheck gate cancelled the job with this exact error:

```text
Blocked by risk flag: mod_or_cheat_tool
```

It also had only two potentially usable claims, below the configured minimum of three. No script or scene plan was generated for this source; there was consequently no script.md from this particular clip to read. Neither the mod block nor the minimum was disabled. A replacement should be an unmodified GTA guide with at least three clear usable tips/steps. The separate live acceptance source above demonstrated that script.md generation and inspection work when the source passes the gates.

## Files created or changed

The full new-file inventory with two-sentence explanations is in the Part 4 section of EXPLAINED.md. Added files: motion_vocab.json; motion_vocab.py; factcheck.json, script.json and scene_plan.base.json; claim_checks.py, script_checks.py and scene_checks.py; part4_artifacts.py and part4_fake.py; s04_research_factcheck.py, s05_script.py and s06_scene_plan.py; script_inspect.py; test_part4.py; SCENE_PLAN.md and this report.

Changed: default/Pydantic configuration, visual style and the requested style-test bullet, the three exact prompt templates, schema loading, error types, pipeline hashes/owner-JSON synchronization, legacy stage registration imports and fake compatibility code, CLI/job display and documentation. Fake packaging retains the narration-hook invariant and bumps its implementation version; real Part 10 packaging is still unimplemented.
