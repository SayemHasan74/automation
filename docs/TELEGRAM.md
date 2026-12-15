# GuideForge from your phone

Create your bot with BotFather, then run `python run.py bot setup` on the computer. Paste the token into the hidden prompt and send `/start` to the bot from your own private Telegram chat. The helper stores the bot token and that first private /start user's ID in `.env`. Start it with `python run.py bot`. Only that user is accepted; unauthorized messages and files are ignored before their content is processed.

Send a video link to save an idea. Text after the link becomes a note. Make now queues the video; Dismiss leaves it saved as dismissed so discovery does not keep suggesting it. Videos up to `bot.max_upload_mb` can be uploaded instead of linked. Larger Telegram downloads are refused: use a link or run `make` on the computer.

| Command or action | Example / meaning |
| --- | --- |
| `/start`, `/help` | Show the short command list |
| Send a link | `https://www.youtube.com/shorts/VIDEOID Check the route carefully` |
| `/make` | `/make https://youtu.be/VIDEOID Focus on the safe approach` or `/make 12 Add a shorter hook` |
| `/ideas` | Show saved idea numbers and notes |
| `/dismiss` | `/dismiss 12` |
| `/new` | Start a persistent draft |
| Send link/video in a draft | Set its source; it is not queued yet |
| `/notes` | `/notes Avoid claiming the route is guaranteed` appends draft notes |
| `/script` | `/script Check this route first. Move carefully.` sets the owner's draft script |
| Upload script | Send a UTF-8 `.txt` document with caption `/script` |
| `/style` | Lists profiles; `/style tryout` selects a draft's profile |
| `/style default` | `/style default tryout` saves the default for new jobs |
| `/jobmodel` | `/jobmodel YOUR_MODEL_NAME` chooses a model for the draft only |
| `/draft`, `/go`, `/dropdraft` | Inspect, queue or discard the draft; a script-only draft needs no source |
| `/status` | Current step, queue, daily usage and free disk |
| `/queue` | List queued job IDs |
| `/pause`, `/resume` | Stop or resume taking new queue work |
| `/stop` | Cancel the running job between stages |
| `/limits` | Show today's videos, Codex calls, image calls and API upload usage |
| `/redo` | `/redo JOB Make the hook punchier` |
| Redo button | The next plain message becomes feedback for that job |
| `/cancelredo` | Discard the pending feedback prompt |
| `/remember` | `/remember Keep hooks under 10 words.` saves an explicit lasting preference |
| Save rule button | Save that suggested rule; suggestions are never saved automatically |
| `/versions` | `/versions JOB` shows available versions and pins |
| `/use` | `/use JOB script 1` pins an old version; later stages become stale |
| `/models` | Show effective models per task |
| `/models set` | `/models set default YOUR_MODEL_NAME` or `/models set packaging YOUR_MODEL_NAME` |
| `/models choices` | Buttons from the editable model choices list; empty model settings use Codex's own default |
| `/stylefrom` | `/stylefrom https://youtu.be/REFERENCE` creates a new measured profile and sends its report |
| `/preview` | `/preview JOB` sends five seconds; `/preview JOB scene_1` sends a still |
| `/bg` | List backgrounds with selection buttons |
| `/bg set` | `/bg set my_background.mp4` or `/bg set none` |
| Upload background | Caption `/bgadd my_background` on a photo or video/document |
| Upload music | Caption `/musicadd calm`; choose a mood from `run.py vocab show` |
| Upload SFX | Caption `/sfxadd whoosh` (also supported hit, ding, riser vocabulary entries) |
| Upload font | Caption `/fontadd`; use TTF, OTF or WOFF |
| `/font` | `/font heading my_font.ttf` or `/font body default` |
| `/assets` | Asset counts and missing SFX/music moods |
| `/schedule` | Show schedule and timezone |
| `/schedule on`, `/schedule off` | Enable/disable daily discovery and queueing |
| `/schedule time` | `/schedule time 19:00` |
| `/schedule now` | Run today's discovery once now |
| `/sources` | List profiles and searches |
| `/source add`, `/source remove` | `/source add https://www.youtube.com/@CHANNEL`, `/source remove 1` |
| `/search add`, `/search remove` | `/search add GTA Online guide`, `/search remove 1` |
| `/discover` | List new ideas with Make buttons; no automatic publication |
| `/version` | Git commit/branch and known available updates |
| `/update` | Refuse during work; otherwise show a confirmation button, update and restart |

After a job reaches review, the bot sends the final video (or a 720p review copy if needed), cover, duration, QC warnings, spoken hook and YouTube title. **Texts** sends each field separately as copyable code blocks, plus the pinned comment. **Versions** shows history. **Cancel job** cancels the job. The original full-quality video stays on the computer.

**Approve** shows every enabled platform and its configured mode. Tap a platform to remove or add it, then Confirm. Export only approves local exports. Any public target requires the separate message **“This publishes immediately and cannot be undone by me. Type YES”**; only an exact YES continues. Defaults are export, and setting a public mode also requires `publish.allow_public` true in local config. Per-platform results show success, URL when available, errors, and YouTube's actual returned privacy.

One worker handles jobs and heavy modification actions sequentially. Progress edits one status message at most once every four seconds with a Cancel button. On failure, Retry resumes finished work and Details shows the final log lines. Settings saved by commands apply to new jobs after the bot's next reload, within one minute.

Offline checks are `python run.py bot --dry-run` without a token and `python run.py bot --selftest`. The selftest prints a FakeMessenger transcript of saving an idea, making a video, review, Texts, export approval and feedback redo. It never contacts Telegram or a publisher.

## Part 11 draft controls

Start `/new`, send the source and instructions, then tap `/style` to choose a video kind or Auto. `/style default NAME` saves the default for future jobs. While the draft is open, `/bg set FILE`, `/voice NAME`, `/music FILE_OR_MOOD`, and `/font heading|body FILE` apply to that job.

Photos and image documents attach as owner pictures. Use `/restyle` or `/reference` as a photo caption to change the mode. A video caption `/frames 8` extracts source frames in restyle mode. `/media` lists pictures; `/media remove N`, `/media mode N MODE`, and `/media scene N SCENE` edit them. `/draft` shows the count, and `/go` carries everything into the job.

A photo, album or video caption `/stylefrom NAME` learns a visual look and sends a report, palette swatch and activation instructions. It does not copy characters or logos. Albums are collected before extraction; file and count limits still apply.

Use `/source add URL [STYLE]`, `/source style N NAME`, `/search add QUERY [STYLE]`, `/search style N NAME` and `/mychannel add|remove|list|sync`. The daily message names each job's style and reason. Redo sends checked before/after changes and clearly reports when nothing changed. Existing approval and export defaults remain in force.

## Part 12 live status

The one running-job message now uses the latest human activity sentence, with updates limited to every four seconds. `/status` includes the most recent five events for the running job. `/dashboard` sends the local page address and says whether a token is needed; it never sends the token. The bot starts the shared local service and server unless dashboard.enabled is false.
