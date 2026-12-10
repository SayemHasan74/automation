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
