# GuideForge

GuideForge turns a short video link, local clip or your own script into a new animated GTA guide. It understands the source, checks claims, writes narration and a scene plan, creates original visuals and AI voiceover, renders 3D motion/text with word captions, mixes audio, checks the finished video and writes posting text for YouTube, Facebook, Instagram and TikTok.

**You review and approve every video. All four platforms default to local export.** The daily schedule finds ideas and queues videos; it never approves or publishes them for you.

## Set up once

Install Python 3.11 or newer, Node 20 or newer, ffmpeg (including ffprobe), and Git. Install the Codex CLI with `npm install -g @openai/codex` and run `codex login`. Use your existing Codex login; an OpenAI API key is not required for the default provider. Then run the setup script for the computer:

```sh
# Mac, from the repository
bash scripts/setup_mac.sh
```

```powershell
# Windows PowerShell, from the repository
powershell -ExecutionPolicy Bypass -File scripts/setup_windows.ps1
```

The scripts check tools, print install commands when something is missing, create `.venv`, install dependencies, initialize the database and run doctor. They copy `.env.example` and `config/local.example.json` only when the local files do not exist. They are safe to run again.

The five setup tasks are Python, Node, ffmpeg, Codex login, and the platform setup script. Git is also needed for cloning and updates. Install only the image provider you choose: the default uses Codex image generation through the saved login. **The optional multi-gigabyte local image model is not downloaded automatically.** See [GPU](docs/GPU.md), [visuals](docs/CODEX_IMAGEGEN.md) and the existing provider docs for optional hardware choices.

Activate the virtual environment before using the short `python` commands below:

```sh
source .venv/bin/activate
```

```powershell
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, use `.venv\Scripts\python.exe` in place of `python`; activation is optional. On the Mac you can use `.venv/bin/python` the same way.

## First-run checklist

1. Run `python run.py doctor`. PASS means ready, WARN gives an optional setup fix, and FAIL must be fixed before continuing.
2. Run `python run.py make "https://www.instagram.com/reel/TEST123/" --dry-run --force`. It uses fake providers and stops at awaiting_review. Missing optional tools produce explicit skip warnings.
3. Inspect `python run.py jobs show JOB --stage qc` and `python run.py jobs show JOB --stage packaging` using the printed job ID.
4. Run `python run.py jobs approve JOB`, then `python run.py jobs resume JOB --dry-run`. Open `data/exports/JOB/`; each platform has final.mp4, cover.jpg, post.json and paste-ready post.txt.
5. Run `python run.py bot --selftest` for an offline phone-workflow transcript. Then create a bot with [BotFather](https://t.me/BotFather), run `python run.py bot setup` and start `python run.py bot`.

Keep secrets in `.env` only. Store machine settings in ignored `config/local.json`; committed defaults live in `config/default.json`. OAuth token files live in ignored `data/secrets/`. Never commit those local credentials.

## Use it every day

Send a link to the Telegram bot to save an idea, then press Make now. You can also send `/make LINK notes`, or upload a small video. The PC runs the stages while the phone remains usable. When ready, the bot sends a video, cover and QC summary. Read the texts, approve the platform targets, or press Redo and describe the change. After a revision, review again.

For a carefully prepared job, send `/new`, a source link, `/notes ...`, optional `/script ...`, `/style ...`, and `/go`. Your own script can be used without a source. A text file with caption `/script` works too. Owner scripts retain their wording within the existing owner checks.

For manual work on either computer:

```sh
python run.py make "VIDEO_URL" --up-to review_gate
python run.py make "clip.mp4" --up-to review_gate
python run.py make --script-file owner_script.txt --up-to review_gate
python run.py jobs list
python run.py jobs show JOB --stage script
python run.py jobs show JOB --stage qc
python run.py redo JOB --feedback "Make the hook punchier and slow the voice a little"
python run.py redo JOB packaging --feedback "Use a clearer title"
python run.py post JOB --platform youtube --mode export
```

Normal redo retains the Part 9 default stop at QC. Telegram requests packaging too before sending a complete new review; from the CLI use `--through packaging` when you want refreshed posting texts. `redo JOB packaging` automatically stops after packaging. Saved stage versions and image/voice/video caches prevent repeating completed work unnecessarily. See [redo and versions](docs/REDO.md).

## Change how videos look and sound

Edit `style/style_guide.md`, `style/visual.json`, pronunciation and feedback rules, or choose a profile. Styles are read again for every job. `python run.py stylefrom clip.mp4 --name tryout` creates a new profile and explains effects the motion library cannot reproduce. It copies measured style, not source footage, audio, scripts or fonts.

```sh
python run.py styles list
python run.py voices list --lang en
python run.py voices set "p237"
python run.py bg add background.mp4 --name waterfront
python run.py bg set waterfront.mp4
python run.py music add music.mp3 --mood calm
python run.py sfx add whoosh.wav --name whoosh
python run.py fonts add my_font.ttf
python run.py fonts set heading my_font.ttf
python run.py assets check
python run.py remember "Keep hooks under 10 words."
```

Telegram asset captions and equivalent commands are in the table below. Music and SFX gains are config settings; mixing and QC are described in [AUDIO](docs/AUDIO.md) and [QC](docs/QC.md).

## Daily schedule, publishing and updates

Add sources first with `/source add URL` or `/search add QUERY`, then `/schedule time 19:00` and `/schedule on`. The timezone defaults to Asia/Dhaka. Daily discovery is capped and runs only once per day, with the configured catch-up window. Every generated video still waits for review. See [discovery](docs/DISCOVERY.md).

Use export until you deliberately configure the platform accounts. [Publishing setup](docs/PUBLISHING.md) explains Google OAuth, Facebook Page tokens, Instagram professional accounts and TikTok inbox drafts. Public publishing needs an enabled policy switch and a second typed YES. YouTube may remain private until Google audits the app; TikTok posting is finished in its own app. Instagram's current resumable-login restriction is documented there.

Develop and test on the Mac, commit and push to GitHub, then use `/update` on the PC while no job is running. Updates are never applied automatically. This supplied checkout needs a real Git repository/remote before pull-based updates work. See [operations](docs/OPERATIONS.md) for autostart, keeping awake, backups and running only one bot token per computer.

## Telegram command reference

| Commands | Use |
| --- | --- |
| `/start`, `/help` | Show help |
| Send link/video, `/make LINK [notes]`, `/make N [notes]` | Save an idea or queue a job |
| `/ideas`, `/dismiss N` | Manage saved ideas |
| `/new`, `/notes TEXT`, `/script TEXT`, `/jobmodel NAME` | Prepare a draft |
| `/draft`, `/go`, `/dropdraft` | Inspect, run or discard it |
| `/status`, `/queue`, `/limits` | Current work, queue and daily caps |
| `/pause`, `/resume`, `/stop` | Control the queue or cancel current work |
| Review buttons: Approve, Redo, Texts, Versions, Cancel job | Review and choose what happens next |
| `/redo JOB FEEDBACK`, `/cancelredo`, `/remember RULE` | Revise or remember a preference |
| `/versions JOB`, `/use JOB STAGE VERSION` | Inspect or pin versions |
| `/models`, `/models set TASK NAME`, `/models choices` | Select any user-entered Codex model |
| `/style`, `/style NAME`, `/style default NAME` | List, choose a draft style or save a default |
| `/stylefrom LINK` | Extract a new style and send its report |
| `/preview JOB [SCENE]` | Five-second preview or scene still |
| `/bg`, `/bg set FILE`, `/bg set none` | Background choices |
| Upload captions: `/bgadd [NAME]`, `/musicadd MOOD`, `/sfxadd NAME`, `/fontadd` | Add background, music, SFX or font |
| `/font heading|body FILE|default`, `/assets` | Font selection and asset checks |
| `/schedule`, `/schedule on|off`, `/schedule time HH:MM`, `/schedule now` | Daily discovery and queueing |
| `/sources`, `/source add URL`, `/source remove N` | Profile sources |
| `/search add QUERY`, `/search remove N`, `/discover` | Searches and current candidates |
| `/version`, `/update` | Check updates or confirm an update/restart |

See [TELEGRAM](docs/TELEGRAM.md) for an example of every command and the approval flow.

## Troubleshooting

| Problem | What to do |
| --- | --- |
| Bot silent | Check the PC is awake, run doctor, confirm the token/user ID using bot setup, and run only one copy with that token. Pending Telegram messages are retained for roughly 24 hours. |
| Codex not logged in | Run `codex login`, then doctor. Leave model fields empty to use Codex's own default. |
| GPU or memory problem | Read [GPU](docs/GPU.md); use the supported CPU/provider fallback. Do not install the optional image model unless you choose that provider. |
| Instagram download blocked | Send the local clip instead, or configure the existing yt-dlp cookie settings in local config. |
| Rendering slow | Lower the preview scale for previews, check GPU/GL settings, and reuse unchanged image/voice/video caches. First renders take longer. |
| Upload rejected | Run auth status and inspect the account permissions. Use export while resolving API/account approval. Never force a retry before inspecting an uncertain remote upload. |
| Job failed | Use Retry; successful stages remain. Read the per-job log or Details. |
| Daily quota reached | Wait for the next local day or deliberately edit limits. Force does not bypass quotas. |
| Update refused | Finish work first, resolve local changes, and ensure this is a Git clone with a remote. |

## Where files live

`data/jobs/JOB/` holds the snapshot, owner inputs, versioned stage folders, final video, posting packages, covers, review sheets and logs. `data/exports/` holds files ready to upload manually. `data/uploads/`, `downloads/` and `cache/` are ignored runtime media. `data/guideforge.db` tracks ideas, jobs, usage and approvals. `data/backups/` holds the latest seven daily database/local-config backups. Style and assets belong in Git; secrets and runtime data do not.

For implementation details, see [EXPLAINED](docs/EXPLAINED.md), [DECISIONS](docs/DECISIONS.md) and the Part 1–10 acceptance documents. Tests use `python -m pytest`; Remotion checks are `npm test`, `npm run typecheck` and `npm run check-vocab` inside `remotion/`.

## Part 11 engine commands

| Task | Command |
| --- | --- |
| Redo and explain routing | `python run.py redo JOB --feedback "make the voice slower" --explain` |
| Compare versions | `python run.py jobs diff JOB script 1 2` |
| Browse/change styles | `python run.py styles list`, `styles show car-guide`, `styles use JOB NAME` |
| Learn a visual look | `python run.py stylefrom NAME IMAGE_OR_VIDEO...` |
| Attach pictures | `python run.py media add JOB FILE... --mode as_is` |
| Extract frames | `python run.py media frames JOB VIDEO --count 8` |
| Inspect/tag music | `python run.py music list`, `music analyze`, `music mood FILE MOOD` |
| Own-channel titles | `python run.py mychannel add URL`, `mychannel sync` |
| Discovery reasons | `python run.py discover --dry-run --show-dropped` |
| Per-video choices | `python run.py make SOURCE --voice VOICE --bg FILE --music MOOD --font-heading FILE --font-body FILE --media IMAGE` |

See [styles](docs/STYLES.md), [media](docs/MEDIA.md), [music](docs/MUSIC.md), [redo](docs/REDO.md), [discovery](docs/DISCOVERY.md) and the [dashboard function list](guideforge/api_surface.md). The earlier [owner video corrections](docs/OWNER_VIDEO_REQUIREMENTS.md) are saved for the next task. Part 11 adds engine functions and Telegram/CLI controls; it does not add a web interface or log server.

## Part 12: live logs and local server

Start `python run.py serve` and open http://127.0.0.1:8765/live. Use `serve --dry-run` for fake providers or `serve --open` to open the page automatically. This is the small diagnostic page; the complete dashboard screens belong to Part 13.

| Task | Command |
| --- | --- |
| Run the local service without Telegram | `python run.py serve` |
| Queue a video while the app runs | `python run.py make LINK --queue` |
| Read/follow human activity | `python run.py events JOB [--follow]` |
| Read/follow raw tool output | `python run.py terminal JOB [--follow] [--plain]` |
| Read/follow app output | `python run.py logs app [--follow]` |

Telegram `/dashboard` gives the address, and `/status` includes recent human messages. The server and bot share the runner and draft. See [server setup](docs/DASHBOARD.md), [activity engine](docs/ACTIVITY.md), [API contract](docs/API.md) and [actual acceptance results](docs/PART12_ACCEPTANCE.md). Your earlier video correction requirements remain saved separately. No video publishes without your approval.


## The dashboard

Run `python run.py serve` and open the printed address. Home, New video, Jobs and the full Job page now use the real engine: upload sources and images, watch both logs, edit scripts and posting texts, request changes, compare versions, inspect files and approve exports. `serve --dry-run` uses fake content providers with the real local renderer. The six next-step pages clearly say they are coming later.

The dark, lime-accent interface follows the supplied demo and adapts to phones. Remote browsers can log in with an HttpOnly session cookie; the token is never embedded in the page. Nothing posts without approval. See [dashboard usage and tests](docs/UI.md), [Part 13A results](docs/PART13A_ACCEPTANCE.md) and [screenshots](docs/ui_screens/).


## Double-click startup

On macOS, double-click `Start GuideForge.command` in the project folder. On Windows, double-click `Start GuideForge.bat`. These use this checkout and its virtual environment, start the app in the background if needed, and open Home; closing the launcher does not stop the app. A second launch reuses the running server. Run the platform setup script first on a fresh clone. The launcher does not pull Git updates or start a video.

Desktop launchers use optional `app.tool_search_paths` from ignored `config/local.json` to find tools installed outside the normal desktop PATH. Set this to your installed tools' directories; executable discovery still uses `shutil.which`. These machine paths are never committed.


Local narration setup: on Mac run `.venv/bin/python -m pip install -r requirements.txt`.
On Windows run `.venv\Scripts\python.exe -m pip install -r requirements.txt`.
Install ffmpeg using `brew install ffmpeg` (Mac) or `winget install Gyan.FFmpeg` (Windows).
Run `python run.py voices prepare` once while online to download and warm-load voice models.
Piper VCTK p237 is stored under data/voice-models/piper.
Run `python run.py voices prepare` to download it on a fresh installation.
Select it with `python run.py voices set "p237" --style car-guide`.
Configure `tts.speed` for narration speed. Generated pieces are cached locally.
Generation loads local files only. Prepare models and the transcription model before disconnecting.
