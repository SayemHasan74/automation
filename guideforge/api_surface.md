# Functions available to the future dashboard

These are Python imports, with typed arguments and JSON-ready results. They do not start a server. Pass an optional Config and repository root to keep separate installations isolated.

| Need | Importable function |
| --- | --- |
| Create a job with overrides and media | `guideforge.api.create_job(source, overrides=..., **options)` |
| List/show jobs and saved style reason | `guideforge.api.jobs()`, `show_job(job_id)` |
| Run/resume work | `guideforge.core.pipeline.run_job(job_id, from_stage=None, up_to=None)` returns status text |
| Compare stage versions | `guideforge.api.diff(job_id, stage, v1, v2)` |
| Redo, explain, invalidate | `guideforge.api.redo(job_id, feedback)`, `guideforge.redo.explain_feedback(...)`, `invalidate_from(...)` |
| Approve | `guideforge.api.approve(job_id, targets=None)` |
| List/show/edit profiles | `guideforge.style_profiles.profiles()`, `show_profile(name)`, `guideforge.api.edit_style_file(name, file, text)` |
| New profile | `guideforge.api.new_style(name, source='default')` |
| Choose style/overrides | `guideforge.job_overrides.use_style(job_id, name)`, `set_job_overrides(job_id, **overrides)` |
| Extract a style | `guideforge.stylefrom.style_from_inputs(name, inputs, overwrite=False)` |
| Add/list/assign/remove/mode media | `guideforge.owner_media.add_media(job_id, files)`, `list_media(job_id)`, `assign_media(job_id, file, scene)`, `remove_media(...)`, `set_media_mode(...)` |
| Extract video frames | `guideforge.video_frames.media_frames(job_id, video=None, count=None, pick='auto')` |
| Assets/music | `guideforge.api.assets()`, `guideforge.music.music_list()`, `analyze_tracks(file=None)`, `set_music_mood(file, mood)` |
| Draft attachments/overrides | `guideforge.draft_inputs.draft_inputs(db)`, `draft_override(db, **values)`, `attach_draft_media(...)`, `edit_draft_media(...)`, `draft_frames(...)` |
| Schedule | `guideforge.api.schedule()`, `guideforge.api.set_schedule(action, value='')` |
| Sources/channels | `guideforge.discovery.sources()`, `edit_sources(kind, action, value, style='auto')`, `set_source_style(kind, index, name)` |
| Own-channel sync | `guideforge.topics.sync_my_channels()` |
| Discovery with reasons | `guideforge.discovery.discover_report(limit=None, dry_run=False)` |

File inputs are pathlib Paths in Python; convert a browser upload into a validated local file before calling them. The approval boundary is always enforced by the engine.

## Part 12 shared application service

`guideforge.service.AppService` now owns the runner, scheduler and draft. Its methods return JSON-ready values for state, job creation/summary/list/actions, stage results, versions/diffs, scene tools, script and posting edits, both log histories, profiles/prompts, uploads/media, assets, ideas, schedule/sources, settings/models, health, auth and maintenance. Telegram's make, go, redo and posting adapters call this same service. `guideforge.server.app.create_app(service)` is the HTTP adapter; `docs/API.md` lists its complete endpoint contract. A service can be constructed without starting threads, which keeps tests and imported tools predictable.
