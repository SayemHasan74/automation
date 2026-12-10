# Run one bot, keep your work, and update deliberately

Use the Windows PC for the real bot. Use a **second BotFather token** on the Mac for live Telegram testing; `python run.py bot --dry-run` uses FakeMessenger when no token is set. `python run.py bot --selftest` is an offline scripted session using its own ignored dataset. Never run two polling copies with the same token: Telegram returns a 409 conflict and the app prints a plain instruction instead of sending repeated error messages.

## Windows autostart

1. Run the Windows setup script, configure the bot, and make one successful manual run first.
2. From the repository, run `powershell -ExecutionPolicy Bypass -File scripts/install_autostart_windows.ps1`.
3. The **GuideForge Bot** Scheduled Task starts at your next user logon, hidden, with the repository as its working directory. It uses the virtual environment's pythonw, can run on battery, starts when available, and retries failures every minute up to 99 times.
4. To start immediately, run `Start-ScheduledTask -TaskName 'GuideForge Bot'`. To remove it, run `powershell -ExecutionPolicy Bypass -File scripts/uninstall_autostart_windows.ps1`.

## Mac development autostart

Run `bash scripts/install_autostart_mac.sh` only when you want the Mac bot to start at login. It writes `~/Library/LaunchAgents/com.guideforge.bot.plist`, loads it and places stdout/stderr logs in the configured data logs folder. Remove it with `bash scripts/uninstall_autostart_mac.sh`. Both scripts can be run again safely. Installing autostart was left as an OWNER action; no login tasks were installed during development.

## Sleep and power

During a job or queued operation, the app temporarily requests system wakefulness. Windows uses SetThreadExecutionState and clears it afterwards; macOS runs a bounded `caffeinate -i -w PID` child through the subprocess gateway and terminates it at the end. This does not permanently change your power plan.

Optionally run `powershell -ExecutionPolicy Bypass -File scripts/keep_awake_windows.ps1`. It reads the current plugged-in timeouts, asks for YES, sets plugged-in standby and hibernation to never, and prints exact commands restoring the previous values. Battery settings are unchanged. If permissions are insufficient, open PowerShell as administrator and try again. No power settings were changed during implementation.

## Updates from the Mac through GitHub

1. Make and test changes on the Mac. Commit only source, config defaults, style and assets; keep `.env`, `data/` and local machine config ignored.
2. Push to your GitHub repository. The PC must be a clone with the correct remote and upstream branch.
3. While no job is running, send `/version`, then `/update` in Telegram and press Confirm. The app checks for local changes, runs the platform update script, reports the result and last five commits, starts a detached new bot and exits the old process.
4. For a manual CLI update, **stop the existing bot first** so the restart does not conflict, run `python run.py update`, and type YES. It updates and starts the bot again.

Updates only use fast-forward pull. They never stash, reset, force or silently discard local changes. The bot periodically fetches and notifies about available commits, but applies nothing automatically. Resolve local changes yourself before retrying. This supplied workspace currently has no Git repository or remote; real pull/update testing therefore remains an OWNER step after it is connected to GitHub.

## Backups and cleanup

`python run.py backup` uses SQLite's backup API for a consistent database copy and copies `config/local.json` if present into `data/backups/YYYYMMDD/`. The newest seven date folders are retained. `.env`, OAuth tokens, style and assets are not part of this backup. Style/assets are meant to be committed to Git; configure that repository before relying on it to protect them. Keep separate secure backups of credentials if you need them.

The bot makes the daily backup at 03:00 local time, or on the next maintenance tick after 03:00 when it was offline. `python run.py cleanup --dry-run` shows old sources, uploads and stylefrom caches eligible for deletion; `python run.py cleanup` removes them using `cleanup.keep_source_days`.

## Interrupted jobs and logs

On startup, one interrupted running job is queued for a resume. A second interruption marks it failed and asks for manual Retry. Completed stage versions remain intact. The worker runs one job at a time; the process lock also blocks overlapping CLI pipelines. Pause stops new queue work; Cancel stops between steps.

Plain logs live in `data/logs/`, and each job has `job.log`. Telegram Details shows the last 25 job-log lines after secret redaction. Errors sent to the phone are brief; credentials are never intentionally printed. Long messages are split below Telegram's size limit.

On macOS, KeepAlive restarts failures rather than successful exits. This lets `/update` start exactly one detached replacement without launchd creating a second copy. A local `data/bot.lock` also prevents a duplicate local bot from touching the current queue; separate computers still require separate tokens.
