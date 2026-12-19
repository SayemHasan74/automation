# GuideForge project mind map

## System at a glance

GuideForge creates GTA guide videos from a video URL, local clip, owner script or brief. It produces narration, scene plans, original or source-guided visuals, a rendered video and platform-specific posting text. Human approval controls the normal publishing path. Default publishing modes export locally.

```mermaid
flowchart TD
  UI[CLI / Telegram / dashboard] --> S[Shared application services]
  S --> J[Job creation / queue / SQLite]
  J --> P[Pipeline runner]
  P --> I[Ingest and transcribe]
  I --> U[Understand and fact-check]
  U --> W[Script and scene plan]
  W --> V[Voice and visuals]
  V --> R[Remotion render + audio mix]
  R --> Q[QC and packaging]
  Q --> G[Human review]
  G -->|redo| W
  G -->|approve| X[Export or configured publishing API]
  P --> A[Versioned files / activity logs]
  A --> UI
```

The redo arrow can enter at several stages, depending on feedback. Script-only and brief jobs skip appropriate source stages. The review and publishing behavior depends on configuration, with review required and exports selected by default.

## Entry points and control

- `run.py` dispatches to `guideforge/cli.py`. Desktop launchers and setup scripts prepare or start the local application.
- `guideforge/service.py` owns the shared application service, draft handling, job operations, settings, discovery and maintenance. `admin_service.py` handles administrative actions. CLI and bot also call engine functions directly where appropriate.
- `guideforge/server/app.py` builds the FastAPI app and mounts route modules and static `web/` files. Browser modules in `web/js/` call `/api`, subscribe to server-sent events, and render views and reusable components.
- `guideforge/bot/` handles Telegram messages, drafts, callbacks, scheduling and the worker. `JobRunner` processes queued jobs one at a time and recovers interrupted jobs.
- `guideforge/core/jobs.py` normalizes sources, checks duplicates and quotas, picks a style, writes the job snapshot and records the job. Approval records selected targets.
- `guideforge/core/pipeline.py` is the execution authority. The registry in `core/registry.py` and `stages/__init__.py` establishes ordered stage implementations.

## Pipeline contracts

| Order | Stage | Inputs and outputs |
| --- | --- | --- |
| 1 | ingest | Download or copy source, probe media, extract audio, write metadata. |
| 2 | transcribe | Speech audio to timed transcript JSON and text. |
| 3 | understand | Transcript and sampled frames/contact sheets to structured topic, claims and key moments. Car-guide policy adds vehicle and map evidence. |
| 4 | research_factcheck | Check selected claims, record usable and dropped facts, cancel when configured requirements fail. |
| 5 | script | Generate or preserve owner narration, validate beats and produce script artifacts. |
| 6 | scene_plan | Map beats to scenes, visual references, text, camera and transitions. Validate against motion vocabulary and style policies. |
| 7 | voice | Synthesize beats with local Piper or fake provider, align words, assemble narration and scene timing. |
| 8 | visuals | Resolve owner media, backgrounds, source restyling or generated images, depth/layers and audio selections. Validate car-guide fidelity where enabled. |
| 9 | render | Translate scene and audio timing to a validated frame manifest, invoke Remotion, mix and mux final audio/video. |
| 10 | qc | Inspect media, timing, audio and visual checks; produce review sheets and covers. |
| 11 | packaging | Generate and validate per-platform titles, captions and posting text using finished-video evidence. |
| 12 | review_gate | Stop for approval when required. |
| 13 | publish | Export files or invoke configured platform providers, recording results and avoiding duplicate successful uploads. |

Stage implementations live in `stages/s*.py`. The similarly named modules are registration compatibility wrappers. `JobContext` carries configuration, providers, style, database, stage results and version directories.

## Persistence and failure handling

- SQLite migrations live in `guideforge/db/migrations/`. `db/connection.py` enables WAL and foreign keys. `db/repo.py` supplies basic queries.
- Job files live under `data/jobs/<job>/`, with snapshots, owner inputs and numbered stage/version directories. Each completed version has `result.json` and a `.done` marker.
- Stage input fingerprints include relevant configuration, upstream content, style and selected source files. Changed inputs trigger new versions. Pins and invalidations influence reuse. Render, image and speech caches avoid repeated work.
- Redo routing and edits live in `redo.py`, `redo_router.py`, `editing.py` and related helpers. Upstream changes revoke approvals. Bounded automatic recovery can queue a targeted retry; publishing and approval stages are excluded.
- Human activity and raw terminal output are exposed through activity/progress modules and SSE routes. Logs and job artifacts support diagnosis.
- `data/exports/` contains upload-ready files. Runtime media, credentials, models and caches are local data.

## Subsystems

- **Configuration:** `config.py` validates defaults, local overrides and environment overrides. Machine-specific settings and secrets remain local. `config/platforms.json` describes platform limits and `config/motion_vocab.json` defines supported motion choices.
- **Providers:** `providers/registry.py` selects implementations for LLM, download, transcription, TTS, images, depth, discovery and publishing. Fake providers support offline runs. Default LLM uses Codex CLI, narration uses local Piper.
- **Styles:** `style/` provides base rules and profile overrides. `styles.py`, `style_profiles.py`, `style_validation.py` and `stylefrom.py` resolve, validate and extract profiles. Car-guide adds source fidelity and editorial presentation policies.
- **Rendering:** `render_manifest.py`, `render_assets.py`, `text_schedule.py`, `audio_mix.py` and `render.py` bridge Python artifacts to `remotion/src/`. Video sequences dispatch to scene, camera, transition, text and caption components.
- **Discovery:** `discovery.py`, `topics.py` and `bot/scheduler.py` find and rank ideas and schedule queueing. Discovery does not approve publication.
- **Security:** `server/security.py`, `server/sessions.py` and app middleware constrain paths, hosts, origins and remote sessions. Publishing policy and authentication are handled in `publishing.py`, `auth.py` and platform providers.
- **Tests:** `tests/` covers stages, controls, validation and regressions. `remotion/tests/` covers motion and text. Browser tests exercise the dashboard. Docs include setup, acceptance records and operational guidance.

## Reading routes

For a job failure, start with the job status and stage version, then inspect its stage implementation, relevant checks, provider and logs. For a dashboard issue, follow view → `web/js/api.js` → server route → service → engine. For a rendering issue, follow scene plan → voice timeline → visuals → manifest → Remotion → QC.

The companion [source index](PROJECT_SOURCE_INDEX.md) lists text files and Python definition line ranges for navigation. Generated environments, Git internals, local secrets and runtime media are outside the source review.
