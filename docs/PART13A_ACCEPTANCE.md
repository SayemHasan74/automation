# Part 13A acceptance — completed

The core dashboard is implemented. It follows the supplied dark-and-lime demo and uses real backend operations. Home, New video, Jobs and all seven Job tabs are available; the six Part 13B destinations remain clearly labelled next-step placeholders.

The dashboard is currently running at `http://127.0.0.1:8765/` in **dry-run mode**, using the existing isolated Part 12 acceptance data. Its two saved videos are test outputs. The normal production command is `python run.py serve`; stop an already-running server before starting another. No real generation or account posting was started for this acceptance.

## Commands and actual results

Run commands from the repository folder, with the virtual environment active. The commands below were executed with the virtual environment’s Python.

| Check | Command | Actual result |
| --- | --- | --- |
| Full regression, including browser tests | `python -m pytest -q -x --tb=short` | **378 passed in 235.44 seconds** |
| Desktop and phone workflow after the final status-refresh and layout fixes | `python -m pytest tests/test_part13a_browser.py -x -q --tb=short` | **2 passed in 111.59 seconds** |
| Browser-independent UI helpers (including remote-HTTP fallback) | `python run.py ui test` | **8 passed** |
| Renderer tests, from remotion/ | `npm test` | **208 passed** across two test files |
| Renderer types, from remotion/ | `npm run typecheck` | **Exit 0** |
| Motion vocabulary, from remotion/ | `npm run check-vocab` | **Exit 0**; implementations match config |
| Saved real job inspection | `python tests/ui/readonly_review.py` | **All eight reported checks passed** |
| Static security and portability checks | `python tests/ui/static_scan.py` | **PASS** |
| Browser layout smoke check | Playwright at 360×800, 375×812, 844×390 and 1440×900 | **PASS**; no document-wide horizontal overflow |

The renderer test command retains the existing Three.js CommonJS deprecation warning. It did not fail tests or rendering.

## Browser workflow

These steps ran against a real local server started with `python run.py serve --dry-run`, on a free port and temporary data directory. Both 1440×900 desktop and 390×844 phone runs passed. Voice discovery used an explicit offline test fixture; output video was actually rendered and played.

| Step | Result |
| --- | --- |
| Open Home, New video and Jobs | PASS |
| Create from a link, notes, selected style and uploaded owner image | PASS |
| Watch all thirteen stage controls and both real log histories | PASS |
| Reach awaiting review and load/play an MP4 with positive duration | PASS |
| Edit and save a script beat; show the explicit rerun confirmation | PASS |
| Edit posting text, see its counter and save it | PASS |
| Send feedback and receive the before-and-after changes report | PASS |
| Compare script versions and select a saved version | PASS |
| Open the folder through the test-log hook | PASS |
| Select public mode: Confirm stays disabled until YES | PASS |
| Switch back to Export, approve, and verify all four post.json export folders | PASS |
| Pause the queue, cancel a queued job, resume the queue | PASS |
| Browser page error check | PASS; no uncaught page errors |

Public-mode testing changed credential-presence metadata only inside the browser test. It did not connect an account or submit a public target. The server independently rejects public targets without the required confirmation and policy, and dry-run servers accept exports only.

## Screenshots and appearance

Screenshots are in [ui_screens](ui_screens/): Home, New video, Jobs, Job running and Job finished at both requested sizes, plus the saved real job. They show the approved background, system fonts, lime pills, glowing stage rail, status badges, phone preview, dark live logs and fixed feedback dock. The mobile navigation stays at the bottom; the stage marker fits inside the page, and quality checks are a readable checklist rather than a raw data dump.

The phone screenshots are 390 pixels wide. The desktop screenshots are 1440 pixels wide. No stock thumbnails, hard-coded jobs or fabricated log lines were inserted into the dashboard.

## Real saved output — read-only

The review selected real saved job `20261211-013850-1l41th`. Its playable video, thirteen stages, both logs, Script, Scenes, Voice & audio, Texts, Versions and Files tabs all opened successfully.

The helper used a database backup and copied job folder in ignored storage. It never started a runner or scheduler, rejected writes in that review server, and verified that the original job files’ sizes and modification times were unchanged. Details are in [real-review.json](ui_screens/real-review.json).

## Server endpoints

Added for the requested controls:

- `POST /api/login` and `POST /api/logout`.
- `GET /api/jobs/counts`.
- `GET /api/voices`, `POST /api/voices/preview`, and `GET /api/voice-previews/{file}`.
- `GET /api/platforms` and `GET /api/check-link`.
- `PUT /api/jobs/{id}/voice-override` and `PUT /api/jobs/{id}/audio-override`.
- `POST /api/rules`.
- `GET /api/jobs/{id}/live-preview`.

Small supporting reads added while wiring the existing service:

- `GET /api/session`: local/authentication information without a secret.
- `GET /api/events`: durable global-event history for polling fallback.
- `GET /api/assets/files/{kind}/{file}`: allowlisted asset previews.
- `GET /api/music-moods`: configured motion vocabulary choices.

Existing routes now support comma-separated job statuses, plain last errors, resumable stage names, stale-output information, normalized diffs with image URLs, an optional terminal `before` byte cursor, validated shared-draft uploads/overrides/frame counts, current render links, and relative paths for folder opening. Cookie and Bearer authentication both work. CSP, host checks, same-origin checks, private-file guards and explicit publication approval remain enforced.

## What the owner can do

- Create from links, uploaded videos, images, an owner script or instructions, with per-job choices.
- Watch stages, previews and both live logs.
- Edit scripts and posting texts; request changes; compare and use versions.
- Preview/regenerate scenes, assign owner media, cut frames and adjust voice/audio through the existing engine.
- Inspect or download files, control the queue and explicitly approve exports or configured account modes.

## Limits and scope

Windows was not available for a live run. The code and tests retain the cross-platform path and subprocess helpers; no Windows desktop result is claimed. Native folder opening was exercised through the required test-log hook, rather than launching Explorer during automated tests.

No real provider generation, OAuth connection or platform publication was exercised. External services can still fail because of credentials, network availability, moderation, quotas or missing local renderer tools; the UI shows their real errors. No large image model was downloaded.

UI UX Pro Max was installed and read; its focus, accessibility and interaction guidance was applied under the architect’s explicit design constraints. No Part 13B screens or earlier deferred video-content corrections were implemented. The file inventory is in [PART13A_FILES.md](PART13A_FILES.md); usage and extension instructions are in [UI.md](UI.md).
