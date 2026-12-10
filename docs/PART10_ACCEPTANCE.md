# Part 10 delivery and acceptance

Implemented on 10 December 2026, following the Karpathy-inspired principles confirmed by the owner: state assumptions, use the simplest requested behavior, limit changes to the task, and verify outcomes. The product now includes the final posting packages, approved publishing services, Telegram control, discovery, scheduling, and operations scripts. Export remains the default for every platform.

## 1. Tests and build checks

Run from the repository root with the virtual environment:

```sh
.venv/bin/python -m pytest -q
cd remotion
npm test
npm run typecheck
npm run check-vocab
cd ..
```

Result: **292 Python tests passed**, including the Parts 1–9 regressions and **27 Part 10 tests**. **208 Remotion tests passed**, and TypeScript and vocabulary checks exited successfully. The YouTube test uses the real Google SDK with the production requests-backed transport against mocked HTTP endpoints. Facebook, Instagram and TikTok requests, headers and polling are also mocked; no real account or publishing network call is made by pytest. Bash syntax checks passed for setup/update and the new Mac autostart scripts.

Evidence: `data/part10_all_tests.log`, `part10_tests.log`, `part10_node_tests.log`, `part10_typecheck.log`, and `part10_vocab.log`. The migration-count assertion was updated to the required second migration; the previous fake export filename remains available for backward compatibility.

## 2. Complete fake make → review → approved export

```sh
.venv/bin/python run.py make https://www.instagram.com/reel/TEST123/ --dry-run --force
.venv/bin/python run.py jobs approve 20261210-202014-moo6ql
.venv/bin/python run.py jobs resume 20261210-202014-moo6ql --dry-run
```

Job **20261210-202014-moo6ql** reached **awaiting_review** through stage 11 packaging and stage 12. After the explicit approve command it reached **published**, meaning successful local exports. Each of youtube, facebook, instagram and tiktok under `data/exports/20261210-202014-moo6ql/` contains **final.mp4, cover.jpg, post.json and post.txt**. No remote publication took place. Evidence: `data/part10_make.log` and `data/part10_export.log`.

## 3. Discovery

```sh
.venv/bin/python run.py discover --dry-run
```

Result: ten sample GTA candidates printed with scores and normalized links, and no jobs were created. Committed real source lists remain empty. Evidence: `data/part10_discover.log`.

## 4. Bot dry start and scripted phone workflow

```sh
.venv/bin/python run.py bot --dry-run
.venv/bin/python run.py bot --selftest
```

Without a Telegram token, dry start selected FakeMessenger and exited cleanly with the selftest instruction. The selftest printed a **49-event transcript**: an unauthorized message produced no outgoing event; a link was saved as an idea; /make created a queued job; the worker produced a review video, cover, hook, title and buttons; Texts sent separately copyable fields; Approve/Export only wrote four local packages; Redo accepted feedback, refreshed packaging and returned to review with a suggested-rule button. Its job was **20261210-201422-5rrghl** in the separate ignored `data/part10_selftest/` dataset. The selftest consumed no real Codex, image or API upload calls.

Evidence: `data/part10_bot_selftest.log`, which is the requested printed transcript, and `data/part10_bot_dry.log`. Real long polling, BotFather setup and delivery to the owner's phone require the OWNER steps below.

## 5. Doctor and credential status

```sh
.venv/bin/python run.py doctor
.venv/bin/python run.py auth status
```

Doctor exited 0 and displayed python-telegram-bot **22.8**, per-platform credential presence and Git-remote status without printing values. Telegram, allowed user and publisher credentials are not configured on this checkout; they are warnings, as expected. Git is installed, but this folder has no Git repository/remote. Evidence: `data/part10_doctor.log` and `data/part10_auth_status.log`.

## 6. Backup

```sh
.venv/bin/python run.py backup
```

Result: `data/backups/20261210/guideforge.db` and `local.json` were created. SQLite's backup API is used; a test verifies retention of seven date folders. No .env or OAuth credentials are included. Evidence: `data/part10_backup.log`.

## 7. Schedule

```sh
.venv/bin/python run.py schedule status
.venv/bin/python run.py schedule time 19:00
```

Result: status showed **Asia/Dhaka, 19:00, one video per run, three-hour catch-up, all weekdays**. Saving the time succeeded in ignored local config; the schedule remains **disabled**. No system automation or automatic publication was enabled. Evidence: `data/part10_schedule.log`.

## Additional real packaging check

```sh
GUIDEFORGE__APP__DATA_DIR=data/acceptance_part5_script_only .venv/bin/python run.py jobs resume 20261210-030403-zavo8p --from-stage packaging --up-to review_gate
```

Codex looked at the existing finished video's **review sheet and first cover**, along with its narration. It wrote all four real posting packages and a pinned comment in `data/acceptance_part5_script_only/jobs/20261210-030403-zavo8p/11_packaging/v1/`. The exact spoken hook was retained, required disclosure was added, and source credit was omitted for this owner-script job. The job is **awaiting_review**, unapproved and not uploaded. Evidence: `data/part10_real_packaging.log` and that version's `packaging.md`/`packages.json`.

## Source and credential checks

```sh
rg -n 'shell[[:space:]]*=[[:space:]]*[T]rue' guideforge run.py scripts tests config prompts style
rg -n '/[U]sers/|[C]:\\\\' guideforge run.py scripts config prompts style
rg -n 'gpt-[0-9]|o[134]-|codex-[0-9]' guideforge config prompts style
```

No matches were found. A further source scan checked quoted machine-specific paths and common real-credential formats while excluding ignored runtime data, local config, dependencies and .env. It found no matches; results are in `data/part10_scans.json`. The optional multi-gigabyte local image model was **not downloaded**.

## Files added or completed

New service modules: `guideforge/packaging_checks.py`, `publishing.py`, `auth.py`, `settings.py`, `discovery.py`, `operations.py`, and `operations_cli.py`.

New bot package: `guideforge/bot/__init__.py`, `messenger.py`, `telegram_adapter.py`, `handlers.py`, `runner.py`, `scheduler.py`, `drafts.py`, `formatting.py`, and `app.py`. The top-level `bot/README.md` now points to the implementation.

New integrations/stages: `guideforge/providers/discovery/ytdlp_discovery.py`; `guideforge/providers/publish/http.py`, `youtube.py`, `facebook.py`, `instagram.py`, `tiktok.py`; `guideforge/stages/s11_packaging.py` and `s13_publish.py`. Existing stage compatibility entries `packaging.py` and `publish.py` now import them. The old `_fake.py` retains only the review gate, removing branches made obsolete by these implementations.

Config/schema/prompt changes: `config/default.json`, new `config/discovery.json`, `guideforge/config.py`, `guideforge/db/migrations/002_part10.sql`, `guideforge/schemas/packaging.json`, `schemas/feedback.json`, `prompts/packaging.md`, `prompts/feedback.md`, and new `prompts/discovery_pick.md`. Dependency and ignore updates are in `requirements.txt`, `requirements-dev.txt`, `.gitignore` and `.env.example`.

Shared runtime changes: `run.py` safely handles pythonw without stdout; `guideforge/cli.py`, `core/context.py`, `core/jobs.py`, `core/pipeline.py`, `core/quota.py`, `locking.py`, `subprocess_utils.py`, `platform_utils.py`, `providers/registry.py`, `providers/publish/export.py`, `assets.py`, `fonts.py`, `cleanup.py`, `fixtures.py` and `redo.py`. These changes support queue-safe creation, explicit targets, progress, current upload policy, asset limits, packaging redo, upload cleanup, safe wakefulness and restart behavior.

New scripts: `scripts/install_autostart_windows.ps1`, `uninstall_autostart_windows.ps1`, `install_autostart_mac.sh`, `uninstall_autostart_mac.sh`, and `keep_awake_windows.ps1`.

Tests/docs: new `tests/test_part10.py`; the required migration assertion update in `tests/test_foundation.py`; complete owner-facing `README.md`; new `docs/TELEGRAM.md`, `DISCOVERY.md`, `PUBLISHING.md`, `OPERATIONS.md` and this report; extended `docs/EXPLAINED.md` and `DECISIONS.md`. `config/local.json` was changed only by the explicit schedule-time acceptance command and remains ignored.

## Verification limits

No Telegram bot token or publisher credentials were supplied, so live Telegram, browser OAuth and real uploads are not claimed as tested. Facebook, Instagram and TikTok are marked untested with real credentials. Meta currently documents a resumable-upload limitation for Instagram Login; the provider refuses clearly if no upload URI is offered, and export remains the usable default. No unrequested hosting/login workaround was added.

Autostart installation and permanent Windows sleep settings were not executed; they are explicitly OWNER actions. Windows execution was not available on this Mac, though cross-platform tests and script construction are covered. Actual Git pull/update could not be exercised because this checkout has no Git repository/remote; update guards and command construction were tested. No Git commit, push, system logon task, real account approval or external post was created.

## OWNER TODO — do these when ready

1. **Create your Telegram bot.** Open BotFather in Telegram, send `/newbot`, follow its prompts and keep the token private. On the computer run `python run.py bot setup`, paste it into the hidden prompt, then send `/start` to the bot from your own private chat. Start it with `python run.py bot`.
2. **Enable PC autostart after a successful manual run.** From the project in PowerShell, run `powershell -ExecutionPolicy Bypass -File scripts/install_autostart_windows.ps1`. To start it immediately, use `Start-ScheduledTask -TaskName 'GuideForge Bot'`. Run only one copy for that token.
3. **Optionally prevent plugged-in sleep.** Run `powershell -ExecutionPolicy Bypass -File scripts/keep_awake_windows.ps1`, read the message and type YES only if wanted. Keep its printed undo commands.
4. **Optionally connect YouTube.** Follow the numbered Google Cloud desktop OAuth setup in `docs/PUBLISHING.md`, set `YOUTUBE_CLIENT_SECRETS_FILE` in .env, then run `python run.py auth youtube` and `python run.py auth status`. Begin with private uploads; do not assume Google permits public API uploads before audit.
5. **Make and review the first real phone job.** Send a short GTA link to your bot, press Make now, inspect its video/QC/texts, and use Approve → Export only first. Use Redo if anything is wrong. No API credentials are needed for this workflow.
6. **Add Facebook, Instagram and TikTok only when wanted.** Follow `docs/PUBLISHING.md`; put credentials in .env, verify account permissions and test the supported draft/private modes where available. Instagram API posting is immediate and needs the extra YES; TikTok finishes in its app inbox. Leave export selected if an API capability is unavailable.
7. **Connect the real source repository to GitHub before using updates.** Keep .env/data/local config ignored, commit style/assets/source, and clone that repository on the PC with a remote/upstream branch. Then use `/version` and confirmed `/update` while no job is running. Never run the same Telegram token on both the Mac and PC.

## Everyday commands

On the phone: send a link, press Make now, inspect the review, then Approve → Export only or Redo. Use `/status`, `/ideas`, `/make`, `/redo JOB feedback`, `/remember`, `/schedule` and `/update` as needed. For full control use `/new`, `/notes`, `/script`, `/style`, `/go`.

On the computer: `python run.py bot` runs the product; `doctor` checks setup; `make URL` makes a job; `jobs show JOB --stage qc` reads QC; `post JOB --platform youtube --mode export` creates a deliberate export; `backup` saves the database. All ten pipeline parts are now connected, with human approval preserved as the publication boundary.
