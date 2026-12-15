# Modify a video

Use `python run.py redo JOB --feedback "make the hook punchier and slow the voice a little"`. The app classifies the request into the smallest script, overall plan, individual scene or voice changes. It applies all actions, runs once from the earliest affected stage through QC, and waits for human review again. Suggested lasting rules are printed and never saved automatically. `--through STAGE` can stop earlier.

Direct commands skip classification:

- `python run.py redo JOB script --feedback "Shorten the opening"`
- `python run.py redo JOB scene_plan --feedback "Use calmer camera moves"`
- `python run.py redo JOB scene scene_1 --feedback "Use a faster whip transition and a bigger headline"`
- `python run.py redo JOB scene scene_1 --reroll`
- `python run.py redo JOB voice --rate -10% --voice en-GB-RyanNeural`
- `python run.py redo JOB --from-stage render`

Script feedback writes `redo/script.txt` and reruns from script. Overall plan feedback writes `redo/scene_plan.txt` and reruns from scene plan. A scene patch preserves its id and beat ids, validates the whole resulting plan, creates a patched plan version, and reruns visuals, render and QC. Other scene images reuse their cache entries; a transition/text-only change may reuse the target image too. A reroll increments only that scene's seed attempt and composition variant in `rerolls.json`, generating a new picture for that scene. Voice overrides live in `voice_override.json` and win over profile and config settings; beat speech caches reuse unchanged settings/text.

If script and scene changes arrive together, instructions for the scene are passed to the new overall plan instead of patching a plan that the new script will replace. Combined overall-plan and single-scene changes use the same approach. Owner-script jobs continue to preserve the owner's wording: feedback can change formatting and emphasis within those rules, rather than inventing facts or discarding content.

Every attempt records text, actions, previous feedback, rerun stages, created versions and any failure in `redo/history.jsonl`. Existing versions remain intact. Inspect them with `python run.py jobs versions JOB`. Pin one using `python run.py jobs use JOB script 1`; later stages are reported stale and the next run reads the pinned output. `python run.py jobs unpin JOB script` restores the highest finished version. A pin explicitly holds that stage until removed.

You may hand-edit a current version's `script.json` or `scene_plan.json` and resume. Validation runs again and derived text/Markdown is refreshed; every listed file is freshly hashed so downstream changes propagate. For an immutable edit use the Python `versions.write_patched_version` function, which commits the current input hash and writes `.done` last. Patched versions are up to date until their inputs change.

Remember a lasting preference with `python run.py remember "Keep hooks under 10 words."`, optionally `--style NAME`. Empty, multiline and oversized rules are rejected; duplicates ignore case. When the configured bullet limit is reached, delete old rules yourself before adding more.

Use `python run.py stylefrom short.mp4 --name tryout` or give it a URL. The app measures only the configured initial segment, sends contact sheets and measurements to style extraction, and creates a unique new profile. It does not alter root style files or copy fonts. Read `STYLEFROM_REPORT.md` for measurements and effects that the current motion library cannot express, then use `python run.py make URL --style tryout`. Temporary analysis source media is ignored and removed by the normal age-based cleanup command. To run all editing services offline, create the job with the fake configuration providers (the `--dry-run` make flag itself applies only to that execution).

The Telegram bot in Part 10 calls these same plain Python functions; no bot or automatic publishing is implemented here.

## Part 11: verify the change

`python run.py redo JOB --feedback "make the voice slower" --explain` prints the classifier's choice, keyword cross-check and reason before work starts. `redo JOB script --feedback TEXT` selects a stage directly. `jobs diff JOB script 1 2` compares finished versions.

Hook, wording, length and tone target script; voice, speed and pitch target speech settings. Music, sound, volume and SFX target the audio mix. Images, backgrounds, colors and style target visuals. On-screen text, subtitles and fonts target scene-plan text. Titles, descriptions, keywords, hashtags and a platform's post caption target packaging. Several matches can select several targets. Vague feedback defaults to script and openly says that it guessed.

One invalidation function clears affected pins and approval, then marks the first affected stage and every later stage for a new version. Old versions are kept. Normal resume uses primary content hashes, not version numbers, file locations or timestamps; identical useful content can be reused. Redo is an explicit request to rebuild the affected stages even when their inputs match.

Feedback is included in the input hash and an OWNER FEEDBACK block in the model prompt. Voice and audio adjustments are code-only: rate steps of 8 percent, pitch steps of 2 Hz, and gain steps of 3 dB. Their limits are editable in config. A script must change by more than five percent of normalized text; a real model gets one repair attempt when it does not.

Every completed comparison writes `changes.json` and `changes.md` alongside the new version. Reports show before and after values for the script, plan, voice, pictures, audio, render and posts. Telegram sends short before/after items from the same report. If nothing useful changed, the tool says “Nothing changed because…” and suggests rephrasing or selecting a scene or stage. A successful process exit alone is not treated as evidence of a successful edit.
