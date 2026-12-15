# Local API contract

All API routes call the shared AppService. The default address is http://127.0.0.1:8765. Interactive documentation is at /api/docs on the local computer. API requests need `Authorization: Bearer <DASHBOARD_TOKEN>` whenever a token is configured. No token belongs in a URL.

Errors have one shape: `{"error":{"code":"validation","message":"The request has missing or invalid fields."}}`. Status codes distinguish invalid input (400/422), authentication (401), forbidden actions (403), missing items (404), conflicting owner edits or busy work (409), unsupported upload types (415) and oversized files (413). Stack traces are saved in technical logs, not returned as HTTP error messages.

## Common request bodies

| Action | Example |
| --- | --- |
| Create a linked video | `{"link":"https://example.com/video","notes":"Use the verified tips","style":"auto","model":"owner-entered name","bg":"none"}` |
| Create from an upload | `{"file_id":"UPLOAD_ID","notes":"Keep the important location detail"}` |
| Create from script | `{"script":"Owner written narration","style":"default"}` |
| Per-video voice and fonts | `{"voice":"OWNER_VOICE","rate":"-8%","pitch":"+2Hz","font_heading":"default","font_body":"default","music":"energetic"}` |
| Attach a scene image | `{"upload_id":"UPLOAD_ID","mode":"as_is","scene":1,"own":true}` |
| Approve exports | `{"targets":[{"platform":"youtube","mode":"export"}]}` |
| Approve public posting | `{"targets":[{"platform":"youtube","mode":"api_public"}],"confirm_text":"YES"}`; publish.allow_public must also be true |
| Redo | `{"feedback":"make the voice slower","stage":"voice"}`; omit stage for keyword/model routing |
| Resume | `{"from_stage":"visuals"}` |
| Pin | `{"stage":"script","version":2}` |
| Edit posting text | `{"packages":{"youtube":{"title":"Owner title","hashtags":["#GTA"]}}}` |
| Edit a scene prompt | `{"prompt":"A specific place at dusk, wide camera angle, one clear subject"}` |
| Edit a profile or prompt | `{"content":"the complete edited file text"}` |
| Source | `{"url":"https://example.com/channel","style":"car-guide"}`; searches use query instead of url |
| New profile | `{"name":"my-profile","from":"default"}` |
| New style from media | `{"name":"my-look","upload_ids":["IMAGE_ID"],"overwrite":false}` |
| Schedule | `{"enabled":true,"time":"19:00","videos_per_run":1,"weekdays":[0,1,2,3,4]}` |
| Settings | `{"limits":{"max_videos_per_day":3}}`; enabling publish.allow_public also needs confirm_text YES |
| Open a folder | `{"kind":"job","id":"JOB"}`; kinds also include style, data, assets, config and exports |

Uploads use multipart with a file field and `?purpose=video|image|script|font|audio`. The response contains an opaque id, label, purpose and byte count. Media, asset and style-reference routes also accept multipart files directly; otherwise use upload_id or upload_ids. File extensions and size are checked. Paths outside allowed roots are rejected.

## Every endpoint

JOB, STAGE, SCENE, NAME, FILE and UPLOAD_ID below are placeholders. The short response examples show the important fields; actual objects contain the detailed engine results described by /api/openapi.json. GET job includes its thirteen-stage table, overall_percent, eta_seconds, QC summary and quick links. GET jobs supports status, style, q, limit and offset.

### `GET /api/state`

Example: `GET /api/state`.

Response: {"online":true,"runner_status":"idle","queue_length":0,"usage":{...}}.

### `GET /api/queue`

Example: `GET /api/queue`.

Response: {"running":null,"queued":[],"paused":false}.

### `POST /api/queue/pause`

Example: `POST /api/queue/pause`.

Response: {"running":null,"queued":[],"paused":true}.

### `POST /api/queue/resume`

Example: `POST /api/queue/resume`.

Response: {"running":null,"queued":[],"paused":true}.

### `GET /api/ideas`

Example: `GET /api/ideas`.

Response: [{...}].

### `POST /api/ideas`

Example: `POST /api/ideas`.

Response: [{...}].

### `DELETE /api/ideas/{identity}`

Example: `DELETE /api/ideas/1`.

Response: {"trashed":"FILE"} or the updated list.

### `POST /api/ideas/{identity}/make`

Example: `POST /api/ideas/1/make`.

Response: {"id":"JOB","status":"queued"}.

### `GET /api/draft`

Example: `GET /api/draft`.

Response: {"source":"...","notes":"Owner note","style":"default","files_json":"[]"}, or null when there is no draft.

### `PUT /api/draft`

Example: `PUT /api/draft`.

Response: {"source":"...","notes":"Owner note","style":"default","files_json":"[]"}, or null when there is no draft.

### `GET /api/jobs`

Example: `GET /api/jobs`.

Response: [{...}].

### `POST /api/jobs`

Example: `POST /api/jobs`.

Response: {"id":"JOB","job_id":"JOB","status":"queued"}.

### `GET /api/jobs/{job}`

Example: `GET /api/jobs/JOB`.

Response: {"id":"JOB","pipeline":[...],"overall_percent":55.4,"eta_seconds":null}.

### `POST /api/jobs/{job}/cancel`

Example: `POST /api/jobs/JOB/cancel`.

Response: {"status":"cancelled"}.

### `POST /api/jobs/{job}/retry`

Example: `POST /api/jobs/JOB/retry`.

Response: {"status":"queued"}.

### `POST /api/jobs/{job}/resume`

Example: `POST /api/jobs/JOB/resume`.

Response: {"status":"queued"}.

### `POST /api/jobs/{job}/run-next`

Example: `POST /api/jobs/JOB/run-next`.

Response: {"status":"queued"}.

### `POST /api/jobs/{job}/approve`

Example: `POST /api/jobs/JOB/approve`.

Response: {"status":"approved"}.

### `POST /api/jobs/{job}/redo`

Example: `POST /api/jobs/JOB/redo`.

Response: {"summary":"Changes: voice...","changes":{...},"no_change":false}.

### `GET /api/jobs/{job}/stages/{stage}`

Example: `GET /api/jobs/JOB/stages/STAGE`.

Response: {"beats":[...],"warnings":[],"files":{"json":"/api/jobs/JOB/files/..."}} for a script; each stage has its own saved result.

### `GET /api/jobs/{job}/versions`

Example: `GET /api/jobs/JOB/versions`.

Response: [{"stage":"script","version":2,"done":true,"pinned":false,"patched":true}].

### `GET /api/jobs/{job}/diff`

Example: `GET /api/jobs/JOB/diff`.

Response: {"stage":"script","changed":true,"items":[{"item":"beats[1].text","before":"...","after":"..."}]}.

### `POST /api/jobs/{job}/use`

Example: `POST /api/jobs/JOB/use`.

Response: {"stale":["scene_plan","voice","visuals","render","qc","packaging"]}.

### `PATCH /api/jobs/{job}/script`

Example: `PATCH /api/jobs/JOB/script`.

Response: {"saved":true}.

### `PATCH /api/jobs/{job}/packaging`

Example: `PATCH /api/jobs/JOB/packaging`.

Response: {"saved":true,"packages":[...]}.

### `POST /api/jobs/{job}/scenes/{scene}/preview`

Example: `POST /api/jobs/JOB/scenes/SCENE/preview`.

Response: {"url":"/api/jobs/JOB/files/previews/.../preview.jpg"}.

### `POST /api/jobs/{job}/scenes/{scene}/regenerate`

Example: `POST /api/jobs/JOB/scenes/SCENE/regenerate`.

Response: {"summary":"Changes: visuals...","changes":{...}}.

### `PATCH /api/jobs/{job}/scenes/{scene}/prompt`

Example: `PATCH /api/jobs/JOB/scenes/SCENE/prompt`.

Response: {"saved":true,"file":"topic.json"}.

### `POST /api/jobs/{job}/scenes/{scene}/use-image`

Example: `POST /api/jobs/JOB/scenes/SCENE/use-image`.

Response: {"media":[{"file":"picture.png","mode":"as_is","own":1,"scene_id":"scene_1"}]}.

### `GET /api/jobs/{job}/events`

Example: `GET /api/jobs/JOB/events`.

Response: [{"id":1,"kind":"stage_started","message":"Writing the script...","replace":false}].

### `GET /api/jobs/{job}/events/stream`

Example: `GET /api/jobs/JOB/events/stream`.

Response: SSE rows with id, event and data; heartbeat comments.

### `GET /api/jobs/{job}/terminal`

Example: `GET /api/jobs/JOB/terminal`.

Response: [{"id":0,"line":"timestamp [ffmpeg:err] output"}].

### `GET /api/jobs/{job}/terminal/stream`

Example: `GET /api/jobs/JOB/terminal/stream`.

Response: SSE rows with id, event and data; heartbeat comments.

### `GET /api/events/stream`

Example: `GET /api/events/stream`.

Response: SSE rows with id, event and data; heartbeat comments.

### `GET /api/logs/app`

Example: `GET /api/logs/app`.

Response: [{"id":0,"line":"timestamp [ffmpeg:err] output"}].

### `GET /api/logs/app/stream`

Example: `GET /api/logs/app/stream`.

Response: SSE rows with id, event and data; heartbeat comments.

### `GET /api/styles`

Example: `GET /api/styles`.

Response: [{...}].

### `POST /api/styles`

Example: `POST /api/styles`.

Response: [{...}].

### `POST /api/styles/from-media`

Example: `POST /api/styles/from-media`.

Response: {"profile":"my-look","palette":["#AE395C"],"report":"...","references":2}.

### `GET /api/styles/{name}`

Example: `GET /api/styles/NAME`.

Response: {"name":"default","topic":{"video_kind":"GTA guide"},"files":{...}}.

### `DELETE /api/styles/{name}`

Example: `DELETE /api/styles/NAME`.

Response: {"trashed":"FILE"} or the updated list.

### `PUT /api/styles/{name}/files/{file}`

Example: `PUT /api/styles/NAME/files/FILE`.

Response: File bytes; Range requests return 206 with Content-Range.

### `POST /api/styles/{name}/activate`

Example: `POST /api/styles/NAME/activate`.

Response: {"schema":{...},"values":{...},"local_overrides":{...}}.

### `POST /api/styles/{name}/refs`

Example: `POST /api/styles/NAME/refs`.

Response: {"name":"default","topic":{"video_kind":"GTA guide"},"files":{...}}.

### `GET /api/prompts/{name}`

Example: `GET /api/prompts/NAME`.

Response: {"name":"script","content":"..."}.

### `PUT /api/prompts/{name}`

Example: `PUT /api/prompts/NAME`.

Response: {"saved":true,"file":"script.md"}.

### `GET /api/assets`

Example: `GET /api/assets`.

Response: {"backgrounds":[...],"music":[...],"fonts":[...],"sfx_slots":[...],"selected":{...}}.

### `PUT /api/assets/selection`

Example: `PUT /api/assets/selection`.

Response: {"backgrounds":[...],"music":[...],"fonts":[...],"sfx_slots":[...],"selected":{...}}.

### `POST /api/assets/{kind}`

Example: `POST /api/assets/KIND`.

Response: {"file":"owner.png"}.

### `PATCH /api/assets/music/{file}`

Example: `PATCH /api/assets/music/FILE`.

Response: [{"file":"track.wav","moods":["energetic"],"energy":"high"}].

### `DELETE /api/assets/{kind}/{file}`

Example: `DELETE /api/assets/KIND/FILE`.

Response: {"trashed":"FILE"} or the updated list.

### `GET /api/schedule`

Example: `GET /api/schedule`.

Response: {"enabled":false,"time":"19:00","videos_per_run":1,"weekdays":[0,1,2,3,4,5,6]}.

### `PUT /api/schedule`

Example: `PUT /api/schedule`.

Response: {"enabled":false,"time":"19:00","videos_per_run":1,"weekdays":[0,1,2,3,4,5,6]}.

### `POST /api/schedule/run-now`

Example: `POST /api/schedule/run-now`.

Response: {"found":2,"jobs":["JOB"],"note":"Daily run..."}.

### `GET /api/schedule/history`

Example: `GET /api/schedule/history`.

Response: [{"day":"YYYY-MM-DD","found":2,"made":1,"note":"Daily run..."}].

### `GET /api/sources`

Example: `GET /api/sources`.

Response: [{...}].

### `POST /api/sources`

Example: `POST /api/sources`.

Response: [{...}].

### `PATCH /api/sources/{index}`

Example: `PATCH /api/sources/1`.

Response: [{"url":"https://example.com/channel","style":"auto"}] (searches use query; removal returns the updated list).

### `DELETE /api/sources/{index}`

Example: `DELETE /api/sources/1`.

Response: {"trashed":"FILE"} or the updated list.

### `GET /api/searches`

Example: `GET /api/searches`.

Response: [{...}].

### `POST /api/searches`

Example: `POST /api/searches`.

Response: [{...}].

### `PATCH /api/searches/{index}`

Example: `PATCH /api/searches/1`.

Response: [{"url":"https://example.com/channel","style":"auto"}] (searches use query; removal returns the updated list).

### `DELETE /api/searches/{index}`

Example: `DELETE /api/searches/1`.

Response: {"trashed":"FILE"} or the updated list.

### `GET /api/mychannels`

Example: `GET /api/mychannels`.

Response: [{...}].

### `POST /api/mychannels`

Example: `POST /api/mychannels`.

Response: [{...}].

### `PATCH /api/mychannels/{index}`

Example: `PATCH /api/mychannels/1`.

Response: [{"url":"https://example.com/channel","style":"auto"}] (searches use query; removal returns the updated list).

### `DELETE /api/mychannels/{index}`

Example: `DELETE /api/mychannels/1`.

Response: {"trashed":"FILE"} or the updated list.

### `POST /api/mychannels/sync`

Example: `POST /api/mychannels/sync`.

Response: {"titles_read":42,"warnings":[]}.

### `POST /api/discover`

Example: `POST /api/discover`.

Response: {"candidates":[{"url":"...","title":"...","score":5,"meta":{...}}],"dropped":[...]}.

### `POST /api/discover/make`

Example: `POST /api/discover/make`.

Response: {"id":"JOB","status":"queued"}.

### `GET /api/config/schema`

Example: `GET /api/config/schema`.

Response: {"schema":{...},"values":{...},"local_overrides":{...}}.

### `PUT /api/settings`

Example: `PUT /api/settings`.

Response: {"schema":{...},"values":{...},"local_overrides":{...}}.

### `GET /api/models`

Example: `GET /api/models`.

Response: {"script":{"model":"owner-entered name","source":"config task"}}.

### `PUT /api/models/{task}`

Example: `PUT /api/models/TASK`.

Response: {"script":{"model":"owner-entered name","source":"config task"}}.

### `POST /api/models/{task}/test`

Example: `POST /api/models/TASK/test`.

Response: {"ok":true,"detail":"..."}.

### `GET /api/health`

Example: `GET /api/health`.

Response: [{"name":"Python","status":"ok","detail":"...","fix_hint":""}].

### `GET /api/auth/status`

Example: `GET /api/auth/status`.

Response: {"youtube":{...},"facebook":{...},"instagram":{...},"tiktok":{...}} containing configuration status only.

### `POST /api/maintenance/{action}`

Example: `POST /api/maintenance/ACTION`.

Response: {"path":"..."} for backup, {"files":[],"bytes":0} for cleanup, or {"cleared":true} for cache.

### `GET /api/updates`

Example: `GET /api/updates`.

Response: {"available":true,"commit":"...","updates":0,"dirty":true}.

### `POST /api/updates/apply`

Example: `POST /api/updates/apply`.

Response: {"result":"..."}.

### `GET /api/version`

Example: `GET /api/version`.

Response: {"version":"Part 12","available":true,"commit":"..."}.

### `POST /api/uploads`

Example: `POST /api/uploads`.

Response: {"id":"UPLOAD_ID","label":"video.mp4","purpose":"video","bytes":123}.

### `GET /api/jobs/{job}/media`

Example: `GET /api/jobs/JOB/media`.

Response: [{"file":"picture.png","mode":"as_is","own":1,"scene_id":"scene_1"}].

### `POST /api/jobs/{job}/media`

Example: `POST /api/jobs/JOB/media`.

Response: [{"file":"picture.png","mode":"as_is","own":1,"scene_id":"scene_1"}].

### `POST /api/jobs/{job}/media/frames`

Example: `POST /api/jobs/JOB/media/frames`.

Response: {"frames":[{"file":"frame.jpg","timestamp":1.5,"score":123}],"sheet":"...","warnings":[]}.

### `PATCH /api/jobs/{job}/media/{file}`

Example: `PATCH /api/jobs/JOB/media/FILE`.

Response: [{"file":"picture.png","mode":"as_is","own":1,"scene_id":"scene_1"}].

### `DELETE /api/jobs/{job}/media/{file}`

Example: `DELETE /api/jobs/JOB/media/FILE`.

Response: {"trashed":"FILE"} or the updated list.

### `GET /api/jobs/{job}/files`

Example: `GET /api/jobs/JOB/files`.

Response: [{"path":"09_render/v1/final.mp4","size":123,"final_video":true,"url":"..."}].

### `GET /api/jobs/{job}/files/{relative}`

Example: `GET /api/jobs/JOB/files/RELATIVE_PATH`.

Response: File bytes; Range requests return 206 with Content-Range.

### `POST /api/open`

Example: `POST /api/open`.

Response: {"opened":true,"path":"..."}; remote requests get opened:false and a download/list URL.

## Stream replay and reconnect

Human JSON history: `GET /api/jobs/JOB/events?after=0&limit=1000`. Terminal JSON history: `GET /api/jobs/JOB/terminal?after=-1&plain=1`. The app terminal is /api/logs/app; the global human stream is /api/events/stream. Limit is bounded to 10,000 rows per request. Request subsequent pages from the last returned id.

Connect to the matching /stream URL with a fetch reader. It sends history after your cursor first, then polls for new records. On reconnect, send `Last-Event-ID: LAST_ID` or `?after=LAST_ID`. The explicit query wins. Human IDs are database row IDs; terminal IDs are byte offsets, including zero for the first line. Progress events carry the same key and replace:true so the displayed line can be updated. Heartbeats are comments such as `: heartbeat`. Keep your last cursor and deduplicate by id.

Example SSE block:

```text
id: 42
event: human
data: {"id":42,"kind":"render_progress","key":"progress:render","replace":true,"message":"Rendering 40%","data":{"percent":40}}

```

The plain terminal option strips ANSI colours while the original file retains them. Video and image downloads have correct content types. Unknown inline types download as attachments. Secrets, private settings and databases are never file-download targets.

## Owner edits and conflicts

Script PATCH accepts edited beats, title_idea and hook_alternatives, validates them and writes a new version before invalidating later work. Packaging PATCH accepts a platform-to-fields map under packages and saves owner_edits.json; it never calls a model. A subsequent packaging redo returns owner_edits_conflict until overwrite_edits:true is explicitly supplied. Public posting and enabling public posting require YES in the service even if a client button claims approval. Dry-run mode refuses non-export targets.

Style files are limited to the six editable filenames. JSON schemas, prompt variables and saved history are checked before atomic writes. Assets and removable styles go into ignored trash rather than being hard-deleted. Missing work, invalid file IDs and busy actions return plain-language errors.

## Part 13B management

The shared service adds prompt listing/history/restore; style preview, history/restore and reference ordering; asset inline previews, music analysis/mood, named SFX uploads and font tests; discovery results and known-topic search/count; machine-local platform limits; secret set/remove/status; account connect/status/disconnect; dashboard access and token reveal/rotation; app restart, backups, usage history, disk space and setting reset. Exact request paths and body schemas are available from the local `/openapi.json`. Secrets, account changes and token operations require loopback; values are never included in ordinary status responses. `config/local_platforms.json` overrides the committed platform limits on this PC only.
