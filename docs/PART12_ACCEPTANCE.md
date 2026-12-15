# Part 12 acceptance — actual results

The local checks ran on macOS using the installed project environment. Content providers were fake; Node, Remotion, FFmpeg and FFprobe were real. The server used isolated data/part12_acceptance, 320×568 output, and 128×224 fake generated pictures. The ordinary machine config and owner background were kept. No paid model call or platform post was made.

## Tests and dependencies

| Command | Actual result |
| --- | --- |
| `python -m pytest -q` | 362 passed; data/part12_final_tests.log |
| `npm test` in remotion | 208 passed in 2 files; data/part12_node_tests.log |
| `npm run typecheck` in remotion | Exit 0; data/part12_typecheck.log |
| `npm run check-vocab` in remotion | Exit 0; implementations match the vocabulary |
| `python -m pip check` | No broken requirements found |

New pins support Python 3.11. HTTPX is the latest compatible version for the existing Telegram dependency; the compatibility choice is recorded in DECISIONS.md. Tests use FastAPI TestClient, fakes and explicit media-tool markers. Windows was not available locally; opener behavior is mocked for all three operating-system branches.

## Server and API commands

The exact startup command was `python run.py serve --dry-run --port 8765`, with environment overrides selecting the isolated data folder and small test dimensions. It printed `GuideForge dashboard: http://127.0.0.1:8765/live`. The address returned HTTP 200. The server was restarted during development; the final diagnostic instance remains loopback-only.

| Request | Actual result |
| --- | --- |
| `GET /api/state` | 200; online true, idle/running state and usage returned |
| `GET /api/jobs` | 200; saved job list returned |
| `GET /api/config/schema` | 200; schema, values and local_overrides returned |
| `GET /api/health` | 200; structured doctor rows returned |
| `POST /api/jobs` with a fake source link | 200; queued job 20261211-150246-xcqqp4 |
| `GET /api/jobs/20261211-150246-xcqqp4/events?limit=10000` | 200; 56 human events |
| `GET /api/jobs/20261211-150246-xcqqp4/terminal?plain=1&limit=10000` | 200; 1152 raw lines |
| `GET /api/jobs/20261211-150246-xcqqp4` | 200; thirteen-stage table, progress, QC and output links |
| Video file GET with `Range: bytes=0-99` | 206; exactly 100 bytes |
| File traversal request with encoded parent segments | 403 |
| `POST /api/open` with a parent-folder escape | 403; no folder opened |

The full local request driver is saved in ignored data/part12_evidence/check.py, and its captured JSON responses are alongside it. It uses Python httpx against the running server, not the test client. The fake source link never downloads a real Instagram video.

## Pipeline table

| Stage | Status | Seconds | Warnings | Version | Cache hit |
| --- | --- | ---: | ---: | ---: | --- |
| ingest | done | 0.0014695419959025458 | 0 | 1 | False |
| transcribe | done | 0.062052875000517815 | 0 | 1 | False |
| understand | done | 0.042524541990133 | 0 | 1 | False |
| research_factcheck | done | 0.002174958004616201 | 1 | 1 | False |
| script | done | 0.0016896669985726476 | 0 | 1 | False |
| scene_plan | done | 0.008194291003746912 | 0 | 1 | False |
| voice | done | 0.033013749998644926 | 0 | 1 | False |
| visuals | done | 0.204420084002777 | 3 | 1 | False |
| render | done | 20.28751966600248 | 1 | 1 | False |
| qc | done | 0.9634332499990705 | 5 | 1 | False |
| packaging | done | 0.0032450840080855414 | 0 | 1 | False |
| review_gate | done | 0.0005647920042974874 | 0 | 1 | False |
| publish | pending | None | 0 | None | False |

The job stopped at **awaiting_review**, with overall progress 96.7 percent and ETA None. Publishing remains pending until approval. The missing publishing-history estimate correctly keeps the overall ETA unknown.

Progress samples captured during the run:

| Stage | State | Percent | ETA seconds |
| --- | --- | ---: | --- |
| None | queued | 0.0 | None |
| render | running | 55.4 | None |
| render | running | 62.0 | None |
| render | running | 65.2 | None |
| render | running | 71.7 | None |
| render | running | 75.0 | None |
| render | running | 81.5 | None |
| render | running | 84.8 | None |
| render | running | 88.0 | None |
| qc | running | 88.0 | None |
| review_gate | awaiting_review | 96.7 | None |

## Complete human log

This is the actual event order. Repeated keys replace their visible line on the page; the saved history still contains every emitted event.

- 2026-12-11T09:02:46.963599+00:00 · info · Job created: https://www.instagram.com/reel/PART12LIVE
- 2026-12-11T09:02:46.964899+00:00 · info · Style: default (Configured default profile.)
- 2026-12-11T09:02:47.176809+00:00 · info · Starting the video...
- 2026-12-11T09:02:47.180435+00:00 · info · Downloading the source video...
- 2026-12-11T09:02:47.183318+00:00 · success · Ingest done in 0s
- 2026-12-11T09:02:47.186641+00:00 · info · Transcribing the speech...
- 2026-12-11T09:02:47.250179+00:00 · success · Transcribe done in 0s
- 2026-12-11T09:02:47.252884+00:00 · info · Reading the video to understand it...
- 2026-12-11T09:02:47.280376+00:00 · info · Codex calls used today: 2 of 40
- 2026-12-11T09:02:47.281647+00:00 · info · Asking Codex (understand)...
- 2026-12-11T09:02:47.285955+00:00 · info · Codex finished (understand) in 0s
- 2026-12-11T09:02:47.289602+00:00 · info · Model for understand: gpt-6.1-terra
- 2026-12-11T09:02:47.296725+00:00 · success · Understand done in 0s
- 2026-12-11T09:02:47.299372+00:00 · info · Checking the claims against sources...
- 2026-12-11T09:02:47.302772+00:00 · success · Research factcheck done in 0s
- 2026-12-11T09:02:47.303868+00:00 · warning · Web search was not available; no claim was independently confirmed
- 2026-12-11T09:02:47.306533+00:00 · info · Writing the script...
- 2026-12-11T09:02:47.309334+00:00 · success · Script done in 0s
- 2026-12-11T09:02:47.315351+00:00 · info · Planning scenes and camera moves...
- 2026-12-11T09:02:47.324687+00:00 · success · Scene plan done in 0s
- 2026-12-11T09:02:47.327366+00:00 · info · Generating the voice-over...
- 2026-12-11T09:02:47.328705+00:00 · info · Generating voice part 1 of 5
- 2026-12-11T09:02:47.361482+00:00 · success · Voice done in 0s
- 2026-12-11T09:02:47.368271+00:00 · info · Creating the visuals...
- 2026-12-11T09:02:47.398476+00:00 · info · Generating image 1 of 5
- 2026-12-11T09:02:47.573962+00:00 · success · Visuals done in 0s
- 2026-12-11T09:02:47.575015+00:00 · warning · No music file for mood energetic
- 2026-12-11T09:02:47.575982+00:00 · warning · scene_1: missing SFX whoosh
- 2026-12-11T09:02:47.592203+00:00 · info · Rendering the video...
- 2026-12-11T09:02:47.661230+00:00 · info · Rendering 0%
- 2026-12-11T09:02:50.436218+00:00 · info · Rendering 10.0%
- 2026-12-11T09:02:51.157379+00:00 · info · Rendering 20.0%
- 2026-12-11T09:02:51.819512+00:00 · info · Rendering 30.0%
- 2026-12-11T09:02:52.553797+00:00 · info · Rendering 40.0%
- 2026-12-11T09:02:53.229861+00:00 · info · Rendering 50.0%
- 2026-12-11T09:02:53.896611+00:00 · info · Rendering 60.0%
- 2026-12-11T09:02:54.629728+00:00 · info · Rendering 70.0%
- 2026-12-11T09:02:55.309454+00:00 · info · Rendering 80.0%
- 2026-12-11T09:02:56.095785+00:00 · info · Rendering 90.0%
- 2026-12-11T09:02:56.920175+00:00 · info · Rendering 100%
- 2026-12-11T09:03:02.598256+00:00 · info · Still working on render... 15s so far
- 2026-12-11T09:03:07.172205+00:00 · info · Mixing audio...
- 2026-12-11T09:03:07.881066+00:00 · success · Render done in 20s
- 2026-12-11T09:03:07.882137+00:00 · warning · No music file for mood energetic
- 2026-12-11T09:03:07.885810+00:00 · info · Running quality checks...
- 2026-12-11T09:03:07.886800+00:00 · info · Checking duration, audio, captions and picture safety...
- 2026-12-11T09:03:08.850683+00:00 · success · Qc done in 1s
- 2026-12-11T09:03:08.851895+00:00 · warning · Silence periods: 1
- 2026-12-11T09:03:08.852879+00:00 · warning · No music file for mood energetic
- 2026-12-11T09:03:08.853841+00:00 · warning · scene_1: missing SFX whoosh
- 2026-12-11T09:03:08.857535+00:00 · info · Writing titles, captions and hashtags...
- 2026-12-11T09:03:08.862079+00:00 · success · Packaging done in 0s
- 2026-12-11T09:03:08.864766+00:00 · info · Preparing your review...
- 2026-12-11T09:03:08.866691+00:00 · success · Review gate done in 0s
- 2026-12-11T09:03:08.867887+00:00 · success · Ready for your review
- 2026-12-11T09:03:08.868784+00:00 · info · Waiting for your approval

## Terminal excerpts

First 25 lines, with project-specific path text made portable:

```text
2026-12-11T15:02:46.964+06:00 [app] Job created: https://www.instagram.com/reel/PART12LIVE
2026-12-11T15:02:46.965+06:00 [app] Style: default (Configured default profile.)
2026-12-11T15:02:47.177+06:00 [app] Starting the video...
2026-12-11T15:02:47.181+06:00 [app] Downloading the source video...
2026-12-11T15:02:47.184+06:00 [app] Ingest done in 0s
2026-12-11T15:02:47.187+06:00 [app] Transcribing the speech...
2026-12-11T15:02:47.250+06:00 [app] Transcribe done in 0s
2026-12-11T15:02:47.253+06:00 [app] Reading the video to understand it...
2026-12-11T15:02:47.281+06:00 [app] Codex calls used today: 2 of 40
2026-12-11T15:02:47.282+06:00 [app] Asking Codex (understand)...
2026-12-11T15:02:47.289+06:00 [app] Codex finished (understand) in 0s
2026-12-11T15:02:47.290+06:00 [app] Model for understand: gpt-6.1-terra
2026-12-11T15:02:47.291+06:00 [app] 2026-12-11 15:02:47,290 INFO LLM task=understand model=gpt-6.1-terra
2026-12-11T15:02:47.297+06:00 [app] Understand done in 0s
2026-12-11T15:02:47.300+06:00 [app] Checking the claims against sources...
2026-12-11T15:02:47.303+06:00 [app] Research factcheck done in 0s
2026-12-11T15:02:47.304+06:00 [app] Web search was not available; no claim was independently confirmed
2026-12-11T15:02:47.307+06:00 [app] Writing the script...
2026-12-11T15:02:47.310+06:00 [app] Script done in 0s
2026-12-11T15:02:47.316+06:00 [app] Planning scenes and camera moves...
2026-12-11T15:02:47.325+06:00 [app] Scene plan done in 0s
2026-12-11T15:02:47.327+06:00 [app] Generating the voice-over...
2026-12-11T15:02:47.329+06:00 [app] Generating voice part 1 of 5
2026-12-11T15:02:47.362+06:00 [app] Voice done in 0s
2026-12-11T15:02:47.368+06:00 [app] Creating the visuals...
```

Last 25 lines:

```text
2026-12-11T15:03:08.799+06:00 [ffmpeg:err]     major_brand     : isom
2026-12-11T15:03:08.799+06:00 [ffmpeg:err]     minor_version   : 512
2026-12-11T15:03:08.799+06:00 [ffmpeg:err]     compatible_brands: isomiso2avc1mp41
2026-12-11T15:03:08.800+06:00 [ffmpeg:err]     comment         : Made with Remotion 4.0.549
2026-12-11T15:03:08.800+06:00 [ffmpeg:err]     encoder         : Lavf63.1.102
2026-12-11T15:03:08.800+06:00 [ffmpeg:err]   Stream #0:0(und): Video: mjpeg, yuv420p(pc, unknown/bt709/iec61966-2-1, progressive), 320x568 [SAR 1:1 DAR 40:71], q=2-31, 200 kb/s, 30 fps, 30 tbn (default)
2026-12-11T15:03:08.800+06:00 [ffmpeg:err]     Metadata:
2026-12-11T15:03:08.801+06:00 [ffmpeg:err]       encoder         : Lavc63.1.102 mjpeg
2026-12-11T15:03:08.801+06:00 [ffmpeg:err]       handler_name    : VideoHandler
2026-12-11T15:03:08.801+06:00 [ffmpeg:err]     Side data:
2026-12-11T15:03:08.801+06:00 [ffmpeg:err]       CPB properties: bitrate max/min/avg: 0/0/200000 buffer size: 0 vbv_delay: N/A
2026-12-11T15:03:08.802+06:00 [ffmpeg:err] [image2 @ 0x7844c1b700] The specified filename 'PROJECT/data/part12_acceptance/jobs/20261211-150246-xcqqp4/10_qc/v1/review_frames/frame_08.jpg' does not contain an image sequence pattern or a pattern is invalid.
2026-12-11T15:03:08.802+06:00 [ffmpeg:err] [image2 @ 0x7844c1b700] Use a pattern such as %03d for an image sequence or use the -update option (with -frames:v 1 if needed) to write a single image.
2026-12-11T15:03:08.802+06:00 [ffmpeg:err] [out#0/image2 @ 0x7845020300] video:17KiB audio:0KiB subtitle:0KiB other streams:0KiB global headers:0KiB muxing overhead: unknown
2026-12-11T15:03:08.802+06:00 [ffmpeg:err] frame=    1 fps=0.0 q=2.0 Lsize=N/A time=00:00:00.03 bitrate=N/A speed=4.07x elapsed=0:00:00.00    
2026-12-11T15:03:08.851+06:00 [app] Qc done in 1s
2026-12-11T15:03:08.852+06:00 [app] Silence periods: 1
2026-12-11T15:03:08.853+06:00 [app] No music file for mood energetic
2026-12-11T15:03:08.854+06:00 [app] scene_1: missing SFX whoosh
2026-12-11T15:03:08.858+06:00 [app] Writing titles, captions and hashtags...
2026-12-11T15:03:08.862+06:00 [app] Packaging done in 0s
2026-12-11T15:03:08.865+06:00 [app] Preparing your review...
2026-12-11T15:03:08.867+06:00 [app] Review gate done in 0s
2026-12-11T15:03:08.868+06:00 [app] Ready for your review
2026-12-11T15:03:08.869+06:00 [app] Waiting for your approval
```

The terminal includes real node, FFmpeg and FFprobe output. It is intentionally more detailed than the human log. The full file remains in the job folder and is replayable through the API and CLI.

## SSE disconnect and reconnect

The request driver connected to both running-job streams, collected three IDs, disconnected, then reconnected using Last-Event-ID and collected ten more. It compared the combined sequence with the corresponding saved-history prefix.

```json
{
  "events": {
    "received": [
      55,
      56,
      57,
      58,
      59,
      60,
      61,
      62,
      63,
      64,
      65,
      66,
      67
    ],
    "duplicates": 0,
    "no_gaps": true
  },
  "terminal": {
    "received": [
      0,
      91,
      172,
      230,
      298,
      352,
      415,
      473,
      547,
      615,
      680,
      750,
      822
    ],
    "duplicates": 0,
    "no_gaps": true
  },
  "errors": []
}
```

Both streams had zero duplicates and no missing IDs relative to their saved history. Heartbeat comments, cursor parsing, interrupted-stage recovery, weighted ETA, throttling, redaction, size limits and restart-stable terminal IDs also have offline coverage.

## CLI replay

Both commands exited 0 on the accepted job:

- `python run.py events 20261211-150246-xcqqp4`
- `python run.py terminal 20261211-150246-xcqqp4 --plain`

They used GUIDEFORGE__APP__DATA_DIR=data/part12_acceptance. Output is saved in cli_events.log and cli_terminal.log under data/part12_evidence. A separate queue test holds the app lock and proves make --queue creates a job without executing the pipeline.

## Legacy real data

A non-dry-run server was started with `python run.py serve --port 8766` and GUIDEFORGE__APP__DATA_DIR=data/acceptance_part4. Its queue was paused before startup to keep inspection from generating or publishing anything. The temporary pause was removed after stopping that inspection server.

`GET /api/jobs/20261209-222233-6p2spd` returned 200 and the old finished stage table. Twelve stages are done, and publish is pending. `GET .../events` returned an empty list because that job predates human events. `GET .../terminal?plain=1` returned fifteen original application-log lines through the legacy log backfill. The original log was preserved; missing historical raw tool output was not invented. Responses are saved as legacy_job.json, legacy_events.json and legacy_terminal.json.

## Browser and safety checks

A browser opened /live while the first sample was rendering. The page showed the running stage, 55.4 percent progress, human messages and real tool lines. Full-page screenshots were saved when the same sample reached review, and after loading the latest sample: data/part12_evidence/live-full.jpg and live-latest.jpg. The page was checked at phone width and remained readable. The current job label updates with its status.

The file endpoint rejected traversal and supported seeking. The open-folder endpoint rejected a parent-folder escape. Offline tests check symlink escapes, local-only opening, exact opener arguments for macOS/Linux/Windows, token checks, Host/origin rejection, upload limits/extensions, public-post approval gates, prompt variables, style history, edited script/packaging reaching exports, queue pause/resume and reader/worker logging separation.

The static scan found no forbidden shell invocation, machine-specific path literal, new fixed model identifier or credential literal in the checked source/docs. Known secret values were also checked against the new logs; none were found. See data/part12_static_scan.json. `git diff --check` passed.

## What was not exercised

No Windows desktop, live Telegram session, real Codex request, provider upload, phone over Wi-Fi or Tailscale connection was used locally. Their service boundaries were exercised with fakes and mocked openers. API upload and approval tests used test-only data. Native macOS multimedia imports printed an existing OpenCV/PyAV duplicate-library notice, but the process and checks continued.

The full Part 13 screens remain unbuilt. The saved owner requests for exact map views, source-detail preservation and a centered gameplay/background/caption layout are still separate follow-up work.
