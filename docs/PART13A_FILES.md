# Part 13A file inventory

- `docs/UI.md`
- `tests/test_part13a_browser.py`
- `tests/ui/readonly_review.py`
- `tests/ui/unit.test.mjs`
- `web/css/app.css`
- `web/css/tokens.css`
- `web/index.html`
- `web/js/ansi.js`
- `web/js/api.js`
- `web/js/components/approve.js`
- `web/js/components/badge.js`
- `web/js/components/card.js`
- `web/js/components/changes.js`
- `web/js/components/dropdown.js`
- `web/js/components/filepicker.js`
- `web/js/components/files.js`
- `web/js/components/jobform.js`
- `web/js/components/logpanel.js`
- `web/js/components/modal.js`
- `web/js/components/phone.js`
- `web/js/components/progress.js`
- `web/js/components/qc.js`
- `web/js/components/switch.js`
- `web/js/components/tabs.js`
- `web/js/components/timeline.js`
- `web/js/components/toast.js`
- `web/js/dom.js`
- `web/js/format.js`
- `web/js/main.js`
- `web/js/router.js`
- `web/js/sse.js`
- `web/js/store.js`
- `web/js/views/home.js`
- `web/js/views/index.js`
- `web/js/views/job.js`
- `web/js/views/job/audio.js`
- `web/js/views/job/files.js`
- `web/js/views/job/scenes.js`
- `web/js/views/job/script.js`
- `web/js/views/job/shared.js`
- `web/js/views/job/texts.js`
- `web/js/views/job/versions.js`
- `web/js/views/job/video.js`
- `web/js/views/jobs.js`
- `web/js/views/login.js`
- `web/js/views/new.js`
- `web/js/views/stub.js`

Backend additions: `guideforge/dashboard_service.py`, `guideforge/server/sessions.py`, `guideforge/server/routes_dashboard.py`. Their explanations are in the earlier Part 13A server section of EXPLAINED.md.

Existing files updated for integration: `guideforge/cli.py`, `guideforge/service.py`, `guideforge/server/app.py`, `guideforge/server/routes_events.py`, `guideforge/server/routes_assets.py`, `guideforge/core/jobs.py`, `guideforge/core/pipeline.py`, `guideforge/stages/s03_understand.py`, `guideforge/versions.py`, `guideforge/redo.py`, `guideforge/editing.py`, `guideforge/owner_media.py`, `guideforge/terminal.py`, `guideforge/platform_utils.py`, `tests/conftest.py`, `tests/test_part13a_server.py`, `pytest.ini`, `README.md`, `docs/DECISIONS.md`, `docs/EXPLAINED.md`, `docs/PART13A_ACCEPTANCE.md`.

The approved reference remains in `docs/ui_demo/guideforge-demo.html`. Generated acceptance screenshots and the real-review result are in `docs/ui_screens/`. Earlier uncommitted Parts 11 and 12 changes were preserved.

Additional test helper: `tests/ui/static_scan.py`.

Module metadata: `web/package.json` (no dependencies or build step).
