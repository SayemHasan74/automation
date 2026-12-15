# Styles for different videos

A profile is an editable folder. `default` uses the files directly inside `style/`; other profiles live under `style/profiles/`. Start with `default`, `calm`, `car-guide` or `update-news`.

Run `python run.py styles list` to see each kind of video and its description. `python run.py styles show car-guide` prints the effective files, reference pictures and paths. Copy one with `python run.py styles new my-guide --from car-guide`.

Each profile has six main files. `style_guide.md` controls writing, `visual.json` controls appearance and backgrounds, `voice.json` controls speech, `pronunciation.json` fixes names, `feedback_rules.md` holds remembered rules, and `topic.json` describes the kind of video. Missing topic files inherit the default values.

In `topic.json`, `video_kind` names the kind of video, `audience` names its viewers and `description` helps automatic selection. `structure_hint`, `scene_needs` and `must_include` state what the script and plan need. `avoid` lists things to leave out; `packaging_wording` controls the post wording. Car guides start with location-map and car-stat callouts; news starts with what changed, why it matters and what to do. Facts still need verification.

A job's explicit choice wins, followed by its discovery source's choice, automatic selection, the configured default profile, then default. Legacy `style.active` remains the default when `default_profile` is empty. Automatic selection runs only at creation and saves its reason; invalid selections warn and use default. `python run.py styles use JOB NAME` explicitly changes an existing job and marks its later work stale.

For one job, use `make SOURCE --style car-guide --voice VOICE --bg FILE --music MOOD --font-heading FILE --font-body FILE`. `none` disables the background or music; `default` chooses the bundled font. The shared `set_job_overrides` service also accepts rate and pitch. These choices are saved separately from global settings.

Backgrounds live in `assets/backgrounds/`. Set one with `bg set FILE --profile NAME`. In a profile, `background.file` chooses it and `mode` is `fallback` or `always`; legacy `active` still works. Always uses it for scenes without owner media. Owner media takes priority. The owner's separate centered-gameplay/background layout correction is saved in OWNER_VIDEO_REQUIREMENTS.md for later work.

To learn a look, run `python run.py stylefrom NAME IMAGE1 IMAGE2`, pass a folder, or pass one video file/link. Up to twelve jpg/png/webp screenshots are accepted, each within the image size limit. Code measures the palette; the model describes appearance rather than characters or logos. The profile gets up to four small references, a palette swatch and `style_report.md`. Existing files are left alone unless `--overwrite` is supplied; a comparison summary explains that choice. The older `stylefrom VIDEO --name NAME` command remains supported.

Every image-generation request uses up to two sorted style references with the Codex provider. Edit `image_style` and `image_avoid` in visual.json to change the look. References and avoid text affect the cache. Reference fallback handles technical capability/format rejection; an explicit safety rejection stops the request.

You can ask your AI to edit a profile folder, describing the new video type and showing the six files. Review the changes, then commit them so another computer gets the same profile. Avoid putting secrets or machine paths there.

In Telegram, start `/new`, tap `/style`, then send draft voice, background, music or font choices. `/style default NAME` saves the default for future jobs. Send a photo, album or video with caption `/stylefrom NAME` to create a profile and receive its report and swatch.
