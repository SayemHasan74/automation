# GuideForge file inventory and explanation

## Part 1 foundation

## `.env.example`

Documents the five empty secret variables without committing credentials. Parts 2, 5 and 10 use the corresponding provider credentials when implemented.

## `.gitattributes`

Normalizes source line endings and marks media and font formats as binary. Later Windows scripts and media assets retain predictable checkout behavior.

## `.github/workflows/tests.yml`

Runs the offline pytest suite on macOS and Windows using Python 3.11. Every later part inherits cross-platform regression coverage.

## `.gitignore`

Keeps secrets, machine overrides, runtime media, environments and caches out of Git. Later generated assets remain under these ignored runtime locations.

## `.nvmrc`

Declares Node 20 as the baseline Node version. Part 7 begins using Node for Remotion.

## `.python-version`

Declares Python 3.11 as the baseline interpreter version. Later parts must continue supporting that version.

## `README.md`

Explains setup, fake runs, review, exports, configuration and updates. Later parts expand these instructions as real integrations become available.

## `assets/backgrounds/.gitkeep`

Keeps this empty asset directory in version control. Later visual, voice and rendering parts place user-provided assets in this directory.

## `assets/fonts/.gitkeep`

Keeps this empty asset directory in version control. Later visual, voice and rendering parts place user-provided assets in this directory.

## `assets/models3d/.gitkeep`

Keeps this empty asset directory in version control. Later visual, voice and rendering parts place user-provided assets in this directory.

## `assets/music/.gitkeep`

Keeps this empty asset directory in version control. Later visual, voice and rendering parts place user-provided assets in this directory.

## `assets/sfx/.gitkeep`

Keeps this empty asset directory in version control. Later visual, voice and rendering parts place user-provided assets in this directory.

## `bot/README.md`

Marks the bot implementation as reserved. Part 10 builds this directory.

## `config/README.md`

Explains recursive local overrides without putting comments into JSON. Users follow it when configuring later real providers.

## `config/default.json`

Contains the architect-specified committed application defaults. Every later part extends configuration through deliberate schema changes rather than machine-specific edits.

## `config/local.example.json`

Provides an empty valid JSON starting point for local overrides. Setup copies it only when local.json is absent in any later deployment.

## `config/platforms.json`

Stores editable conservative limits and enabled flags for all four target platforms. Part 10 uses these specifications when creating finished post packages.

## `docs/DECISIONS.md`

Records the simplest choices where the requested foundation left details open. Later implementers consult it before extending snapshot, review and cache semantics.

## `docs/EXPLAINED.md`

Lists each created project file and explains its role. Later implementers use this inventory to locate the foundation extension points.

## `guideforge/__init__.py`

Marks this directory as an importable foundation package. Later parts place their implementations inside the same namespace.

## `guideforge/cli.py`

Defines argparse commands, model selection and the diagnostic table with Rich output. Later bot and scheduler integrations call the same core execution API rather than duplicating it.

## `guideforge/config.py`

Validates strict Pydantic configuration, applies precedence and exposes snapshots and platform limits. All later providers use these settings, and Part 2 uses the free-text model fields.

## `guideforge/core/__init__.py`

Marks this directory as an importable foundation package. Later parts place their implementations inside the same namespace.

## `guideforge/core/context.py`

Carries per-job paths, dependencies, providers, cancellation and model precedence. Part 2 LLM calls use its quota-accounted complete helper and log the actual model used.

## `guideforge/core/hashing.py`

Hashes stable JSON and reads every style file into an uncached job snapshot. Later scripting, visual and packaging stages inherit style-aware cache invalidation.

## `guideforge/core/jobs.py`

Creates source-deduplicated jobs with snapshots, local-date IDs and quotas and exposes approval. Later user interfaces call these lifecycle operations.

## `guideforge/core/pipeline.py`

Implements the sole execution path with cache hashes, version folders, retry, failures and review stops. Every later stage runs through this executor and retains the same resumability rules.

## `guideforge/core/quota.py`

Atomically checks and increments daily counters in the configured timezone. Later real LLM and video generation calls share these limits.

## `guideforge/core/registry.py`

Builds a fresh decorator-based ordered stage registry. Later parts replace stage internals while preserving this exact stage order.

## `guideforge/core/stage.py`

Defines the abstract stage contract and JSON-safe stage result container. All thirteen stage implementations grow behind this stable contract in their assigned parts.

## `guideforge/db/__init__.py`

Marks this directory as an importable foundation package. Later parts place their implementations inside the same namespace.

## `guideforge/db/connection.py`

Opens SQLite with foreign keys and WAL and applies ordered transactional migrations. Every later part stores durable work through this database.

## `guideforge/db/migrations/001_init.sql`

Creates the initial ideas, jobs, stage versions, posts, seen sources, usage and key-value tables. Later parts add migrations without rewriting this applied schema.

## `guideforge/db/repo.py`

Provides parameterized operations for jobs, status, duplicate checks and approval. Later review and publishing integrations use the same durable records.

## `guideforge/errors.py`

Names configuration, external tool, transient, duplicate, approval and quota failures. Later providers raise these types to preserve consistent retry and CLI behavior.

## `guideforge/locking.py`

Serializes pipeline work using a file lock with a five-second wait. Later CLI, bot and schedule entry points share this lock.

## `guideforge/logging_setup.py`

Creates rotating UTF-8 application logs, job logs and console output with secret redaction. Later provider calls and rendering progress use the same logging channel.

## `guideforge/paths.py`

Resolves checkout and runtime paths and sanitizes path components portably. Later downloads, rendering and exports use these helpers without machine-specific paths.

## `guideforge/platform_utils.py`

Contains operating-system choices, virtual environment layout and atomic text replacement. All later parts route platform differences through this module.

## `guideforge/providers/__init__.py`

Marks this directory as an importable foundation package. Later parts place their implementations inside the same namespace.

## `guideforge/providers/base.py`

Defines typed provider protocols and transport dataclasses including PostPackage. Parts 2-10 implement their real providers against these exact signatures.

## `guideforge/providers/discovery/__init__.py`

Contains a deterministic fake discovery provider that returns candidate records. Later discovery integrations replace its source lookup while preserving the interface.

## `guideforge/providers/download/__init__.py`

Contains an offline fake downloader that writes clearly labeled placeholder media. Part 3 adds real downloading through the Downloader contract.

## `guideforge/providers/image/__init__.py`

Marks this directory as an importable foundation package. Later parts place their implementations inside the same namespace.

## `guideforge/providers/image/fake.py`

Writes a simple SVG placeholder with the configured dimensions. Part 6 adds real generated visuals behind the image protocol.

## `guideforge/providers/llm/__init__.py`

Marks this directory as an importable foundation package. Later parts place their implementations inside the same namespace.

## `guideforge/providers/llm/fake.py`

Returns deterministic fake script text and records the selected model. Part 2 adds a real Codex CLI implementation alongside it.

## `guideforge/providers/publish/__init__.py`

Marks this directory as an importable foundation package. Later parts place their implementations inside the same namespace.

## `guideforge/providers/publish/export.py`

Copies media and writes ready-to-paste JSON and text packages into local platform export folders. Part 10 extends packaging and publishing integrations while retaining the safe export provider.

## `guideforge/providers/registry.py`

Resolves provider implementations through fresh registry objects and decorator metadata. Later providers register new names without changing pipeline orchestration.

## `guideforge/providers/transcribe/__init__.py`

Marks this directory as an importable foundation package. Later parts place their implementations inside the same namespace.

## `guideforge/providers/transcribe/fake.py`

Returns deterministic fake segments and word timings without reading media tools. Part 3 adds real media transcription behind the Transcriber protocol.

## `guideforge/providers/tts/__init__.py`

Marks this directory as an importable foundation package. Later parts place their implementations inside the same namespace.

## `guideforge/providers/tts/fake.py`

Writes a valid silent WAV and deterministic word timings. Part 5 adds real speech synthesis while preserving the TTS result format.

## `guideforge/stages/__init__.py`

Marks this directory as an importable foundation package. Later parts place their implementations inside the same namespace.

## `guideforge/stages/_fake.py`

Supplies small fake results and implements the real review stop and local export flow. Each assigned later part replaces its corresponding stub behavior.

## `guideforge/stages/ingest.py`

Registers the ingest stage with its fixed order, dependencies and cache metadata. Part 3 supplies or extends its real behavior; Part 1 delegates to the fake pipeline behavior.

## `guideforge/stages/packaging.py`

Registers the packaging stage with its fixed order, dependencies and cache metadata. Part 10 supplies or extends its real behavior; Part 1 delegates to the fake pipeline behavior.

## `guideforge/stages/publish.py`

Registers the publish stage with its fixed order, dependencies and cache metadata. Part 10 supplies or extends its real behavior; Part 1 delegates to the fake pipeline behavior.

## `guideforge/stages/qc.py`

Registers the qc stage with its fixed order, dependencies and cache metadata. Part 9 supplies or extends its real behavior; Part 1 delegates to the fake pipeline behavior.

## `guideforge/stages/render.py`

Registers the render stage with its fixed order, dependencies and cache metadata. Part 7-9 supplies or extends its real behavior; Part 1 delegates to the fake pipeline behavior.

## `guideforge/stages/research_factcheck.py`

Registers the research_factcheck stage with its fixed order, dependencies and cache metadata. Part 4 supplies or extends its real behavior; Part 1 delegates to the fake pipeline behavior.

## `guideforge/stages/review_gate.py`

Registers the review_gate stage with its fixed order, dependencies and cache metadata. Part 10 supplies or extends its real behavior; Part 1 delegates to the fake pipeline behavior.

## `guideforge/stages/scene_plan.py`

Registers the scene_plan stage with its fixed order, dependencies and cache metadata. Part 4 supplies or extends its real behavior; Part 1 delegates to the fake pipeline behavior.

## `guideforge/stages/script.py`

Registers the script stage with its fixed order, dependencies and cache metadata. Part 4 supplies or extends its real behavior; Part 1 delegates to the fake pipeline behavior.

## `guideforge/stages/transcribe.py`

Registers the transcribe stage with its fixed order, dependencies and cache metadata. Part 3 supplies or extends its real behavior; Part 1 delegates to the fake pipeline behavior.

## `guideforge/stages/understand.py`

Registers the understand stage with its fixed order, dependencies and cache metadata. Part 3 supplies or extends its real behavior; Part 1 delegates to the fake pipeline behavior.

## `guideforge/stages/visuals.py`

Registers the visuals stage with its fixed order, dependencies and cache metadata. Part 6 supplies or extends its real behavior; Part 1 delegates to the fake pipeline behavior.

## `guideforge/stages/voice.py`

Registers the voice stage with its fixed order, dependencies and cache metadata. Part 5 supplies or extends its real behavior; Part 1 delegates to the fake pipeline behavior.

## `guideforge/subprocess_utils.py`

Runs argument-list commands with mandatory timeouts and captured UTF-8 output. Parts 2, 3 and 7-9 use this gateway for external tools.

## `guideforge/urlnorm.py`

Removes share tracking and derives stable platform-specific source keys. Part 3 ingestion and later discovery use it to detect duplicate videos.

## `remotion/README.md`

Marks Remotion implementation as reserved. Part 7 builds this directory.

## `requirements-dev.txt`

Includes runtime requirements and pytest for offline verification. Later parts keep their tests runnable with the same setup command.

## `requirements.txt`

Lists runtime dependencies plus Windows timezone data. Later parts add required runtime integrations here.

## `run.py`

Sets UTF-8 stdout and delegates to the CLI. Every later part continues to enter through this launcher.

## `scripts/setup_mac.sh`

Runs repeatable dependency checks and setup from any working directory. Later parts reuse this launcher, including conditional npm installation when Remotion gains a package manifest.

## `scripts/setup_windows.ps1`

Runs repeatable dependency checks and setup from any working directory. Later parts reuse this launcher, including conditional npm installation when Remotion gains a package manifest.

## `scripts/update_mac.sh`

Updates with a fast-forward-only pull and refreshes dependencies, migrations and diagnostics. Later parts reuse this launcher, including conditional npm installation when Remotion gains a package manifest.

## `scripts/update_windows.ps1`

Updates with a fast-forward-only pull and refreshes dependencies, migrations and diagnostics. Later parts reuse this launcher, including conditional npm installation when Remotion gains a package manifest.

## `style/examples/README.md`

Explains where to place favored example scripts as Markdown files. Later style extraction and scripting read these files through the same style loader.

## `style/feedback_rules.md`

Starts an empty feedback rule list that participates in style hashing. Later reviewed feedback can modify these rules and invalidate affected stages.

## `style/style_guide.md`

Provides editable GTA voice, pacing, hook and structure rules. Part 4 uses the loaded style content to guide original scripts.

## `style/visual.json`

Stores the specified colors, captions, depth, camera and animation settings. Parts 6-9 turn these settings into generated visuals and motion.

## `tests/conftest.py`

Creates isolated temporary workspaces and prevents network and external tool calls. Later parts extend these tests without requiring real accounts or installed media tools.

## `tests/test_cli.py`

Checks offline CLI behavior and safety constraints. Later parts extend these tests without requiring real accounts or installed media tools.

## `tests/test_config.py`

Checks configuration precedence, unknown-key rejection and arbitrary model names. Later parts extend these tests without requiring real accounts or installed media tools.

## `tests/test_foundation.py`

Checks migrations, resume, invalidation, review, export, quotas, model choice and portable names. Later parts extend these tests without requiring real accounts or installed media tools.

## `tests/test_urlnorm.py`

Checks real-looking share links and invalid URLs using a parameterized table. Later parts extend these tests without requiring real accounts or installed media tools.

## Part 2 Codex brain — new files

### `guideforge/providers/llm/codex_cli.py`

Implements the registered real Codex provider with isolated execution, model flags, authentication preflight, schemas, one repair, transient retry, image scaling, quotas, logging and optional caching. Later stages call this provider through JobContext without managing subprocesses themselves.

### `guideforge/models.py`

Resolves model precedence and reports its origin using one shared function. It also implements preserving local configuration edits and the live smoke test used by model management and interactive selection.

### `guideforge/prompts.py`

Reads common and task prompt templates freshly and conditionally adds the job style and feedback text. Its untrusted wrapper generates collision-resistant delimiters for internet material inserted by later parts.

### `guideforge/schemas/__init__.py`

Loads named JSON schemas from the package as plain dictionaries. Later parts add schemas here using the documented Codex object constraints.

### `guideforge/schemas/smoke.json`

Defines the exact two-field smoke response and rejects extra properties. The live model test and offline provider tests use it to verify structured output.

### `prompts/common.md`

Contains the exact shared GTA pipeline preamble specified for Part 2. Every rendered task starts with these output, factuality, originality and untrusted-input rules.

### `prompts/smoke.md`

Contains the supplied smoke template with its word variable. Model testing renders it and validates the reply against smoke.json.

### `pytest.ini`

Registers the codex_stub test marker. The marker permits only the committed offline process fixture while the default fixture continues forbidding real tools and network access.

### `tests/fakes/codex_stub.py`

Records arguments, stdin, working directories, image properties and child authentication environment for offline verification. Environment-driven replies, exit codes, delays and a disposable descendant simulate success, schema repair and timeout failures.

### `tests/fakes/codex`

Provides the executable POSIX stub launcher using the current test virtual environment interpreter. It forwards arguments and stdin unchanged to the local stub.

### `tests/fakes/codex.cmd`

Provides the Windows stub launcher using the current test virtual environment interpreter. The provider discovers and launches its full path with the same interface as the real Codex command.

### `tests/test_codex_cli.py`

Tests real subprocess handling exclusively against the local Codex stub. It covers stdin, arbitrary models, schemas, repair, image limits, authentication, redaction, quotas, caching, timeout descendants, logging and serialization.

### `tests/test_prompts_models.py`

Tests prompt ordering, live template reads, missing variables and hostile untrusted markers. It also verifies fake structured replies, model configuration preservation, selection retries and new CLI commands.

### `docs/CODEX_FLAGS.md`

Records the installed Codex version and the exact flags checked locally. It explains root-level search placement and the successful live smoke acceptance result.

### `prompts/understand.md`

Contains only the requested placeholder for Part 3. That part will supply the real understand task instructions without changing the template loader.

### `prompts/factcheck.md`

Contains only the requested placeholder for Part 4. That part will supply the real factcheck task instructions without changing the template loader.

### `prompts/script.md`

Contains only the requested placeholder for Part 4. That part will supply the real script task instructions without changing the template loader.

### `prompts/scene_plan.md`

Contains only the requested placeholder for Part 4. That part will supply the real scene_plan task instructions without changing the template loader.

### `prompts/packaging.md`

Contains only the requested placeholder for Part 10. That part will supply the real packaging task instructions without changing the template loader.

### `prompts/style_extract.md`

Contains only the requested placeholder for Part 9. That part will supply the real style_extract task instructions without changing the template loader.

### `prompts/feedback.md`

Contains only the requested placeholder for Part 9. That part will supply the real feedback task instructions without changing the template loader.

## Part 2 changes to foundation files

`requirements.txt` adds jsonschema and Pillow. `config/default.json` and `guideforge/config.py` add the six requested LLM settings with backward-compatible snapshot defaults.

`guideforge/providers/base.py` adds the optional search keyword, and the fake LLM now supports smoke and simple schema-derived JSON. The provider registry resolves codex_cli, while `guideforge/errors.py` adds explicit authentication, input, output and provider failure types.

`guideforge/subprocess_utils.py` adds captured stdin execution and whole-tree timeout handling. `guideforge/platform_utils.py` contains the platform-specific process-group and taskkill choices.

`guideforge/core/context.py` shares model resolution and passes schemas, images and search to providers without double-counting quota. `guideforge/core/pipeline.py` constructs the real provider with job logging/quota context and avoids duplicating an exhausted provider retry.

`guideforge/cli.py` adds model display, preserving model edits, smoke testing and one-off asks. Interactive model selection offers a smoke test and repeats selection after a failure.

`guideforge/stages/_fake.py` preserves later-part boundaries for real-provider task execution. `tests/conftest.py` copies prompt fixtures and permits only marked local-stub subprocess tests while keeping network calls blocked.

`.gitattributes` adds Windows command-launcher line endings. `README.md`, this renamed explanation document and `docs/DECISIONS.md` document the Part 2 behavior and acceptance commands.

## Part 3 ingest, transcribe and understand — new files

### `requirements-cuda.txt`

Lists only the NVIDIA cuBLAS and cuDNN Python runtime packages requested for Windows CUDA support. Setup installs them only when nvidia-smi is discoverable.

### `guideforge/media.py`

Resolves ffmpeg and ffprobe from PATH and provides bounded probing, duration checks and frame extraction. All media here is analysis input rather than final video content.

### `guideforge/contact_sheets.py`

Provides pure spacing/thinning and layout calculations plus labeled contact-sheet generation. Understanding uses these sheets as bounded-size multimodal inputs.

### `guideforge/providers/download/cache.py`

Reads and writes download metadata next to cached source.mp4 files. Network and local providers share this format so completed downloads can be reused without fetching them again.

### `guideforge/providers/download/ytdlp.py`

Implements the registered yt-dlp Python API downloader with configured cookies, limits, metadata and ffmpeg lookup. It maps login/source errors to actionable messages and network/server failures to transient errors.

### `guideforge/providers/download/localfile.py`

Copies existing local MP4 sources into the cache and converts other containers with ffmpeg. The pipeline selects this provider automatically for a real local-file source.

### `guideforge/providers/transcribe/faster_whisper.py`

Selects a configured Whisper model, device and compute type and caches loaded models under a lock. It returns millisecond segment/word timings and detected language, falling back from CUDA failures to CPU/int8.

### `guideforge/stages/s01_ingest.py`

Downloads or copies the analysis source, probes video properties and extracts mono 16 kHz speech audio. It writes rich metadata and refreshes seen_sources for durable duplicate tracking.

### `guideforge/stages/s02_transcribe.py`

Transcribes source audio or emits an empty record when there is no audio. It writes machine-readable timings, timestamped text and speech summary statistics.

### `guideforge/stages/s03_understand.py`

Samples source frames, builds contact sheets and obtains schema-checked Codex understanding from caption, transcript and images. It saves human-readable analysis and reference-only key frames, and cancels unsuitable sources without progressing to later stages.

### `guideforge/schemas/understand.json`

Defines the exact strict structured understanding object, including suitability, claims, moments, visible text and risks. Every object lists all properties as required and forbids additional properties.

### `guideforge/cleanup.py`

Enumerates and optionally removes only aged download entries and stage-01 source media. Recent cache users are protected and dry runs report the same candidates and bytes without deleting them.

### `guideforge/job_display.py`

Displays committed stage versions, concise facts and folder paths. Its understand view prints the saved Markdown analysis directly.

### `docs/GPU.md`

Explains automatic CPU/CUDA selection and Windows runtime recovery. It records the actual local CUDA fallback result and the PyAV decoder compatibility fix.

### `tests/test_part3.py`

Tests source identities, configured defaults, timestamps, sheets, transcript formatting, downloader behavior, schema checks, cancellation, caching and restricted cleanup. Network and real Codex calls remain blocked.

### `tests/test_part3_ffmpeg.py`

Generates four seconds of local test video and audio and exercises real analysis media operations. It skips only when ffmpeg or ffprobe is absent and uses fake speech/LLM providers.

### Changed foundation files

`config/default.json`, `guideforge/config.py` and `requirements.txt` add the requested provider defaults and configuration blocks plus the decoder compatibility constraint. `guideforge/providers/base.py` extends Transcript with optional language fields, and `guideforge/errors.py` adds SourceError.

`guideforge/platform_utils.py` handles portable source-file detection and Windows CUDA DLL lookup. `guideforge/urlnorm.py` adds file source fingerprints, while `guideforge/core/jobs.py` accepts both local files and URLs.

`guideforge/providers/registry.py` registers the three real providers. `guideforge/core/pipeline.py` selects localfile automatically, passes configuration/logging context to providers and hashes the editable understanding instructions.

`guideforge/stages/ingest.py`, `transcribe.py` and `understand.py` now forward to the corresponding s01/s02/s03 modules. Fake downloader, transcriber and LLM outputs support the real analysis-stage contracts without external tools.

`guideforge/cli.py` adds analysis-aware job inspection, restricted cleanup and debug transcription and extends doctor. Setup scripts conditionally install CUDA packages, and update scripts refresh yt-dlp extractors.

`pytest.ini` and `tests/conftest.py` permit guarded local ffmpeg integration tests. The existing prompt test now passes all variables required by the real understanding template, and README/DECISIONS document the new behavior and boundaries.

### `docs/PART3_ACCEPTANCE.md`

Records exact reproduction commands and observed results for every Part 3 acceptance check. It also identifies the live compatibility fixes, suitability cancellation and locally unverified Windows execution.

## Part 4 fact check, script and scene plan — new files

### `config/motion_vocab.json`

Defines the single editable source of motion, composition, text, transition and sound names. Parts 7 and 8 must implement every value that appears here.

### `guideforge/motion_vocab.py`

Loads and validates the motion vocabulary and injects its enums into the scene-plan template. Both prompts and validators consume the same current lists.

### `guideforge/schemas/factcheck.json`

Defines the strict raw fact-check reply with verdicts, notes and supporting URLs. Deterministic code decides which original claims remain usable.

### `guideforge/schemas/script.json`

Defines the strict model-written title, alternative hooks and narration beats. Computed script metadata is added only after validation.

### `guideforge/schemas/scene_plan.base.json`

Defines the strict scene-plan structure with vocabulary annotations instead of duplicated enum values. The builder turns this template into a complete validation schema for each call.

### `guideforge/claim_checks.py`

Selects the most confident original claims and filters verified/unverified results according to configuration. It also supplies exact cancellation reasons for blocked risk flags or insufficient usable claims.

### `guideforge/script_checks.py`

Provides pure structure, citation, hook, length, speakability, originality and emphasis checks. It also computes real word targets and the explicitly documented small offline-fixture profile.

### `guideforge/scene_checks.py`

Validates scene coverage, durations, references, image prompts, text layers and vocabulary. It returns enriched computed timing/word fields plus clipped intensities and nonfatal variety warnings without mutating the input.

### `guideforge/part4_artifacts.py`

Reads source artifacts and fresh owner inputs, performs the one-repair control flow and writes all three stage formats. Real and fixed fake paths share these writers so their artifact shapes match.

### `guideforge/part4_fake.py`

Contains hand-written claim, script and scene fixtures that are valid without invoking any provider. The fixed plan uses only generated and abstract backgrounds.

### `guideforge/stages/s04_research_factcheck.py`

Runs optional web-assisted claim verification and deterministic eligibility filtering. It preserves raw results and cancels unsafe or insufficient jobs before later stages run.

### `guideforge/stages/s05_script.py`

Creates original spoken narration from usable claims and owner notes without sending source transcript/caption to the model. It runs all code checks and makes exactly one draft repair before failing unresolved validation.

### `guideforge/stages/s06_scene_plan.py`

Turns validated narration into the strict scene contract using current vocabulary and actual extracted reference IDs. It validates one initial draft and at most one repair, then writes JSON and a readable table.

### `guideforge/script_inspect.py`

Rechecks owner-editable current script and plan JSON and reports PASS/FAIL with problems. On success it synchronizes spoken text from authoritative script JSON.

### `docs/SCENE_PLAN.md`

Documents every script and scene-plan field and its later-part consumers. It also records vocabulary promises, source/reference boundaries and owner notes/redo locations.

### `tests/test_part4.py`

Exercises each script and scene rule, word/timing math, vocabulary injection, claim policies, cancellation and one-repair behavior. It also proves fixed fake stages make no provider calls and that owner JSON edits reach later consumers.

### Changed foundation files

`config/default.json` and `guideforge/config.py` add the three requested settings blocks with backward-compatible snapshot defaults. `style/visual.json` gains image_style while preserving its existing values, and the three requested prompt files now contain the architect's exact real instructions.

`guideforge/errors.py` adds ValidationFailure, and the schema loader can build a vocabulary-backed scene plan. The three legacy stage imports now forward to real implementations while the old shared fake stub retains only later-part behavior.

`guideforge/core/pipeline.py` hashes editable inputs and output contents and synchronizes owner JSON on reuse. CLI and job display add vocabulary inspection, bounded resume, script checking and the new Markdown stage views.

The Part 2 Codex CLI provider is unchanged. README and DECISIONS describe Part 4 while the new contract document defines all promises to later parts.

### `docs/PART4_ACCEPTANCE.md`

Records all Part 4 acceptance commands and observed results, including the source supplied by the user. It links the successful live sample artifacts and explains why the supplied car showcase stopped before scripting.

## Part 5 dynamic inputs and voice — new files

### `guideforge/styles.py`

Resolves root/profile overrides, validates profile names and lists effective override files. It also copies profiles and writes editable per-profile voice selections without generating a hidden writing style.

### `guideforge/inputs.py`

Provides bounded UTF-8 notes, owner scripts and raw reference-copy functions shared by CLI and the future bot. It normalizes newlines, updates reference metadata and reopens only an owner-remediable insufficient-claim cancellation.

### `guideforge/owner_checks.py`

Checks owner-authoritative formatting, ordered-word retention and duration while treating normal target length as advisory. Its offline formatter splits the supplied text without an LLM or newly invented facts.

### `guideforge/owner_scene.py`

Formats offline owner beats into vocabulary-valid scenes. It uses original narration keywords and supplies no source reference frames for script-only jobs.

### `guideforge/pcm.py`

Implements WAV read/write, pure silence trimming, lead/gap/tail concatenation and actual scene boundaries. It rejects impossible scene minima while keeping a contiguous timeline.

### `guideforge/align.py`

Expands editable pronunciation mappings while retaining original script-word ownership. It aligns measured tokens, interpolates gaps, restores caption words and adapts configured Whisper timing fallback.

### `guideforge/providers/tts/edge_tts.py`

Streams bounded Edge TTS requests, converts word units and writes real mono PCM WAV audio. It includes old-boundary-argument compatibility, long-text splitting, timeout/error mapping and voice discovery.

### `guideforge/stages/s07_voice.py`

Creates narration and exact/estimated word/timeline artifacts from cached spoken beats. It applies profile settings, pronunciation, trimming, alignment fallbacks and duration checks before committing the stage.

### `guideforge/voice_cli.py`

Lists live Edge voices, filters language/gender, writes real voice previews and delegates profile voice settings. It reports offline discovery failures clearly.

### `prompts/script_owner.md`

Contains the exact owner-formatting prompt from the architect. It uses the script task/schema and asks for structure without rewriting the owner narration.

### `style/voice.json`

Defines empty root voice/rate/pitch/volume overrides. Nonempty owner values override configuration for jobs selecting this profile.

### `style/pronunciation.json`

Contains the requested editable GTA/acronym expansions. Only synthesis input changes; original script words stay in caption artifacts.

### `docs/INPUTS.md`

Documents every new CLI and plain-Python input operation plus file limits and profile fallback. It describes cache invalidation, owner authority, script-only jobs and voice behavior.

### `tests/test_part5.py`

Covers profiles, input bounds, owner validation, skipped stages, pronunciation, alignment, PCM, timing and cache behavior without network access. Fake Edge chunks and providers exercise error/fallback paths, including retry reuse and owner attachment recovery.

### `style/profiles/calm/examples/README.md`

Contains an editable copy created by styles new calm --from default during acceptance. The calm voice.json selects Sonia; the other copied files preserve the root writing/visual/pronunciation defaults unless the owner edits them.

### `style/profiles/calm/feedback_rules.md`

Contains an editable copy created by styles new calm --from default during acceptance. The calm voice.json selects Sonia; the other copied files preserve the root writing/visual/pronunciation defaults unless the owner edits them.

### `style/profiles/calm/pronunciation.json`

Contains an editable copy created by styles new calm --from default during acceptance. The calm voice.json selects Sonia; the other copied files preserve the root writing/visual/pronunciation defaults unless the owner edits them.

### `style/profiles/calm/style_guide.md`

Contains an editable copy created by styles new calm --from default during acceptance. The calm voice.json selects Sonia; the other copied files preserve the root writing/visual/pronunciation defaults unless the owner edits them.

### `style/profiles/calm/visual.json`

Contains an editable copy created by styles new calm --from default during acceptance. The calm voice.json selects Sonia; the other copied files preserve the root writing/visual/pronunciation defaults unless the owner edits them.

### `style/profiles/calm/voice.json`

Contains an editable copy created by styles new calm --from default during acceptance. The calm voice.json selects Sonia; the other copied files preserve the root writing/visual/pronunciation defaults unless the owner edits them.

### Changed foundation files

requirements.txt adds edge-tts, while default/Pydantic config adopts the exact expanded TTS settings and Edge provider selection. The TTS protocol gains optional volume; the fake provider now creates sample-rate-correct silent WAVs with deterministic word timings.

Style hashing and job creation support selected profile bundles, optional source-less jobs and bounded owner inputs. The pipeline records skipped source stages, hashes notes/owner content, refreshes profiles before stages and resolves configured TTS providers.

The script, scene, factcheck and inspection modules support owner authority and short forms while preserving existing generated-script checks. Shared artifact writers expose generated/owner_script mode, and the old voice stub is replaced by the real stage.

CLI adds styles, voices and job-input commands and doctor reports edge_tts import status. platform_utils gains atomic binary replacement, fixtures isolate profiles, and README/SCENE_PLAN/DECISIONS document the new boundaries and contracts.

### `docs/PART5_ACCEPTANCE.md`

Records all ten requested checks with exact commands and observed live/offline results. It includes the real voice summaries, the first twelve caption timing entries, owner-mode artifacts and confirmed Sonia profile selection.

## Part 6 files

### guideforge/core/gpu.py
Registers model releasers and frees Python/device caches before and after GPU stages. Parts 7–9 can use the same lifetime boundary when adding GPU workloads.

### guideforge/providers/llm/codex_runner.py
Owns shared Codex executable lookup, login preflight, secret scrubbing, environment handling, isolated working directories and the process lock. Both the existing Part 2 text provider and the Part 6 image provider use it.

### guideforge/providers/image/codex_imagegen.py
Runs the imagegen tool through the saved Codex login with prompts on stdin, validates produced pixels, and records charged attempts. Later rendering parts consume its persisted images through visuals.json, without starting Codex again.

### guideforge/providers/image/diffusers_local.py
Implements the explicitly optional local SDXL provider with lazy loading, device/offload selection, memory recovery and flat-image recovery. Installing GuideForge normally does not install Diffusers or download its weights.

### guideforge/providers/depth/__init__.py
Marks the new depth-provider package and its near-white convention. Later parallax consumers receive ordinary PNGs independent of which estimator created them.

### guideforge/providers/depth/depth_anything.py
Loads the configured relative-depth model lazily and normalizes its raw predictions to an input-sized grayscale PNG. Unavailable models produce a warned gradient for that call so local visual preparation can still finish.

### guideforge/providers/depth/gradient.py
Creates a smooth vertical far-to-near gradient without a model. It is selectable by configuration and is the unavailable-model fallback.

### guideforge/providers/depth/fake.py
Produces a deterministic radial near-center depth map for offline dry runs. Tests exercise real layer extraction using this simple depth input.

### guideforge/visual_utils.py
Contains difference hashing, prompt cleanup, resizing, seeds, strength schedules, image cache keys and contact-sheet generation. These pure operations keep stage 08 small and supply stable image contracts for Parts 7–9.

### guideforge/layers.py
Extracts an alpha foreground from depth using morphological cleanup and builds an inpainted background. Part 7 uses the two optional layers for separated parallax motion.

### guideforge/assets.py
Provides the owner-facing asset inventory, background add/set/list operations, and deterministic music/SFX selection. Part 10 can call the same functions from Telegram; Part 9 will use the recorded audio files.

### guideforge/image_cli.py
Implements images setup/test using the configured provider and active style. It writes portable previews and the Codex availability report without silently selecting a fallback provider.

### guideforge/stages/s08_visuals.py
Builds each final-size scene image, optional depth/layers, per-scene metadata, the contact sheet and the visuals manifest. Parts 7–9 read the finished artifacts rather than this stage's implementation details.

### prompts/image_gen.md
Contains the exact editable single-image tool instruction and its three variables. Its contents participate in visual cache invalidation so editing generation wording takes effect.

### requirements-depth.txt
Lists the small depth-model Python stack installed by normal setup. Torch is installed separately from PyPI; model weights remain lazy.

### requirements-image.txt
Lists the optional Diffusers stack installed only with the local-images setup flag. SDXL weights are downloaded only when the explicitly configured local provider is first used.

### assets/README.md
Explains supported media, ownership requirements, SFX names and the optional music index. Owners edit this folder's actual media files directly and keep their repository sizes reasonable.

### tests/test_part6.py
Verifies synthetic image/depth/layer math, asset selection, provider limits, reference retries, cache reuse and end-to-end offline jobs. The existing local Codex stub produces deterministic images so no test needs the network or real image models.

### docs/COPYRIGHT_NOTES.md
Explains that difference-hash restyle checks are heuristics without a legal guarantee. It asks owners to prefer generated visuals and footage/assets they own or have permission to use.

### docs/CODEX_IMAGEGEN.md
Records the actual Codex setup attempt, invocation, discovery location and login/version availability. It is generated by images setup so the target PC can record its own result.

### docs/PART6_ACCEPTANCE.md
Records exact acceptance commands, observed outputs, file inventory and unavailable hardware checks. It keeps real service checks separate from offline tests.

The modified files are config/default.json, guideforge/config.py, requirements.txt, guideforge/providers/base.py, guideforge/providers/registry.py, guideforge/providers/image/fake.py, guideforge/providers/llm/codex_cli.py, guideforge/providers/transcribe/faster_whisper.py, guideforge/core/stage.py, guideforge/core/quota.py, guideforge/platform_utils.py, guideforge/subprocess_utils.py, guideforge/core/pipeline.py, guideforge/stages/s02_transcribe.py, guideforge/stages/visuals.py, guideforge/stages/_fake.py, guideforge/owner_checks.py, guideforge/cli.py, guideforge/job_display.py, tests/fakes/codex_stub.py, scripts/setup_mac.sh, scripts/setup_windows.ps1, docs/GPU.md, docs/INPUTS.md, docs/SCENE_PLAN.md, docs/DECISIONS.md and README.md. Existing entry points remain intact; stage 08's compatibility module now imports the real implementation, and render/QC remain later-part stubs.


### assets/backgrounds/test_one.png
This small deterministic gradient is one of the two requested background-add acceptance fixtures. It is ordinary editable owner media, with no active default selection left behind.

### assets/backgrounds/test_two.png
This second small gradient verifies listing and selection among multiple backgrounds. Neither fixture is used in the real Codex-generated Part 4–6 job unless the owner selects it later.

## Part 7 files

### guideforge/render_assets.py
Copies validated scene files into a render-local public directory and creates black blurred-alpha shadows. It also derives subject centroids and supplies default motion settings; Part 8 will reuse this asset layout for fonts and text-related files.

### guideforge/render_manifest.py
Joins the scene plan, actual voice timeline, words and visuals into validated composition frames. It caps transition overlaps and reports field-level errors before starting Remotion; Parts 8–9 extend its existing contracts.

### guideforge/schemas/render_manifest.json
Defines the portable manifest structure, paths, camera settings, motion fields and frame-based word entries. The Python layer validates every generated manifest against it before use.

### guideforge/render.py
Finds Node and the installed package's CLI entry, constructs list arguments, streams progress and retries one GL failure with software rendering. It also verifies the final media with ffprobe; Part 9 will build audio mixing around the silent output.

### guideforge/stages/s09_render.py
Implements stage 09 through the shared run_job path, including a public directory, silent MP4, per-scene stills, sheet and human/JSON reports. It cleans public files only after success and leaves text/audio features to the later specified parts.

### guideforge/motion_demo.py
Builds deterministic gradient, depth, foreground and shadow examples without a job or external generation service. Every configured camera appears in full-image and split layouts so future effects can be tuned consistently.

### guideforge/motion_cli.py
Implements motion demo, job previews and explicit render commands using the same manifest and process helpers. Previews load finished prerequisites without changing their stage artifacts; explicit renders retain version history.

### remotion/package.json
Pins React 19, Fiber 9, Three, TypeScript, Vitest and the exact matching Remotion 4.x packages. It exposes the requested test, typecheck and vocabulary commands.

### remotion/package-lock.json
Locks the complete dependency graph, including platform-specific optional packages, for npm ci on both operating systems. It must stay with package.json when the repository is committed or synced.

### remotion/tsconfig.json
Enables strict TypeScript, React JSX and JSON-module imports. The motion library shares the committed vocabulary through this configuration.

### remotion/scripts/check-vocab.mjs
Checks registered implementation keys against the configured layouts, sources, depth hints, camera moves, focuses and transitions. It prints missing and extra keys and fails the command, giving future effect additions a synchronization check.

### remotion/scripts/browser-status.mjs
Uses the pinned renderer's local revision lookup to report whether the browser is installed. Doctor runs this read-only check rather than triggering a network download.

### remotion/src/vocab.ts
Imports config/motion_vocab.json and defines the exhaustive motion value types. Its never-check helper makes incomplete switches fail type checking.

### remotion/src/types.ts
Describes the exact manifest, scenes, style and word timing props passed to the renderer. Part 8 receives its text/caption inputs through the same types.

### remotion/src/index.ts
Registers the Remotion root from the required CLI entry path. Setup, previews and stage rendering all use this entry.

### remotion/src/Root.tsx
Registers composition Video and derives its size, frame rate and duration from manifest props. Its sample defaults allow Studio to open before any job exists.

### remotion/src/sample.ts
Contains a tiny built-in background manifest for Studio. It uses the same scene/style contract as real jobs and leaves text slots empty.

### remotion/public/sample.svg
Provides the sample composition's small gradient picture without requiring generated assets. It is a built-in Studio fixture, not a replacement for real job pictures.

### remotion/src/Video.tsx
Creates ordered overlapping Sequences while keeping nominal scene intervals contiguous. It converts sequence-relative frames into clamped scene progress and keeps later scenes above earlier ones.

### remotion/src/motion/easing.ts
Provides deterministic cubic/back easing, clamping and a Remotion spring wrapper. Every camera and transition uses frame-derived progress rather than animation clocks.

### remotion/src/motion/zmap.ts
Exports the fixed background, foreground and four text depths. Part 8 relies on this contract for text in front of or behind a subject.

### remotion/src/motion/camera.ts
Computes perspective poses, focus points and frustum intersections using pure math. Its sampled margin calculation and bounded bisection prevent exposed image-plane edges across all supported cameras and aspects.

### remotion/src/motion/textures.ts
Delays rendering for loaded images, builds cover-cropped SRGB textures and samples depth bilinearly on the CPU. It disposes texture/geometry resources and shares the preloaded assets context with the scene barrier.

### remotion/src/motion/SceneAssets.tsx
Loads all scene pictures, depth, layers and shadows before allowing the canvas to mount. This avoids late-texture black frames under the manual headless frame renderer and preserves scene/path-specific errors.

### remotion/src/motion/Plane.tsx
Renders a reusable unlit plane with optional depth displacement, transparency, shadow opacity and position offset. Flat, displaced and layered scenes share this exact-color picture path.

### remotion/src/motion/SceneCanvas.tsx
Wraps ThreeCanvas with a frame-driven perspective camera and the measured no-edges cover margin. It exposes the children3D slot and frustum helper needed by Part 8.

### remotion/src/motion/DepthScene.tsx
Uses the image and depth map to displace a subdivided plane. The 3D text slot is mounted inside its canvas but remains empty in this part.

### remotion/src/motion/LayeredScene.tsx
Places the inpainted background, blurred shadow and alpha foreground at separate world depths. It preserves a 3D slot where later text can use the agreed Z positions.

### remotion/src/motion/FlatScene.tsx
Renders a single textured plane with the same camera system when no depth map is present. The perspective still produces the specified push/pull/orbit motion.

### remotion/src/motion/BackgroundScene.tsx
Renders owner backgrounds in 2D with frame-derived scale/translation and a separate transparent 3D slot. Its picture/video paths come from the copied manifest assets.

### remotion/src/motion/LoopingVideo.tsx
Waits for local video metadata and loops muted OffthreadVideo at the source's actual duration. Missing media errors include the scene and path.

### remotion/src/motion/SplitFrame.tsx
Computes the rounded split container and passes its measured dimensions to the picture canvas. It draws the configured copied backdrop or the specified primary/shadow gradient behind it.

### remotion/src/motion/Overlays.tsx
Adds the configurable vignette and diagonal light sweep as CSS overlays. Both follow scene progress and need no real-time animation loop.

### remotion/src/motion/Transitions.tsx
Implements cut, fade, the feathered depth wipe and whip as pure frame/progress styles. Its overlap helper matches the Python cap rule for testing.

### remotion/src/motion/TextSlot.tsx
Exports empty 3D and 2D slots with the requested scene/words/fps/style/size props. Part 8 can fill these exports without changing picture components.

### remotion/src/motion/SceneRenderer.tsx
Selects the picture implementation from kind, depth and available layers, then applies the layout and overlays. Its registries cover all configured layout and depth-hint values.

### remotion/src/motion/index.ts
Exports the complete reusable motion library from one place. Later components can import camera helpers, Z depths and slots without relying on individual internal paths.

### remotion/tests/motion.test.ts
Verifies all camera/focus/intensity/aspect combinations, frustum coverage, determinism, easing, transition caps and contiguity. These Node tests run offline and do not need Chromium or a GPU.

### tests/test_part7.py
Checks copied assets/shadows, schema errors, overlaps, command lists, progress, GL fallback, timeout cleanup, demo coverage and Node-free behavior. Its marked local-Node integration also checks a three-second render and visible pixels from large textures.

### tests/fakes/node
This executable launcher runs the local Python Node fixture on macOS instead of real Node. It preserves the same argument-list interface used by the render wrapper.

### tests/fakes/node.cmd
This batch launcher runs the same local fixture on Windows. It lets timeout, stderr and GL-retry tests exercise portable process invocation without a browser.

### tests/fakes/node_stub.py
This fixture emits deterministic progress, selected errors and bounded fake output files. It never imports real Node, downloads assets or calls an external service.

### docs/MOTION.md
Documents the library, props, vocabulary coverage, Z contract, no-edges math and preview commands. It also records the effect-extension recipe and the quiet CLI's progress behavior.

### docs/PART7_ACCEPTANCE.md
Records exact acceptance commands, real artifact paths, timings and limitations. It distinguishes offline tests from actual browser rendering and notes the source-video job's pre-existing Part 6 block.

The modified files are config/default.json, style/visual.json, guideforge/config.py, guideforge/errors.py, guideforge/subprocess_utils.py, guideforge/core/context.py, guideforge/core/pipeline.py, guideforge/stages/render.py, guideforge/stages/_fake.py, guideforge/cli.py, guideforge/job_display.py, .gitignore, all four setup/update scripts, pytest.ini, tests/conftest.py, tests/test_part5.py, remotion/README.md, README.md, docs/DECISIONS.md and docs/SCENE_PLAN.md. The Part 1 render stub was replaced; QC, mixed audio, text and captions remain reserved for their later parts.

## Part 8 files

### guideforge/fonts.py
Resolves selected heading/body fonts, lists/adds/sets files and checks character coverage with fontTools. The functions are shared Python entry points for the Part 10 bot, with safe names and profile overrides.

### guideforge/font_cli.py
Implements the font commands and builds a real extruded glyph-test still through the existing renderer. It uses temporary public assets and preserves the owner's source style during one-off tests.

### guideforge/text_schedule.py
Computes deterministic absolute appearance/exit frames by matching scene text to spoken words. It also supplies the requested built-in caption/text defaults for older style profiles.

### assets/fonts/default_heading.woff
Bundles the Latin Anton 400 WOFF1 heading font under SIL OFL. It is used when heading is empty and does not require a runtime font download.

### assets/fonts/default_body.woff
Bundles the Latin Montserrat 700 WOFF1 body font under SIL OFL. Captions can select it through captions.font, and an empty body selection resolves to this file.

### assets/fonts/LICENSES.md
Contains the full copyright/OFL notices and package sources for both default fonts. It also identifies the optional renamed acceptance conversion so synced assets retain their licence information.

### assets/fonts/acceptance_body.ttf
Provides a renamed TTF conversion of the bundled body font for the requested add/set/preview acceptance test. It remains an optional OFL test font; the default heading selection was restored after the test.

### remotion/src/text/fontCache.ts
Caches delayed OpenType fetch/parsing by public path and exposes parse-ready font data. Its CSS FontFace path supports flat captions/fallback text without requiring OpenType geometry.

### remotion/src/text/geometry.ts
Converts kerning-aware OpenType contours to Y-flipped even-odd shapes and real extruded geometry with cap-height scaling. Rounded cache keys reuse the same geometry while preserving letter counters.

### remotion/src/text/textLayout.ts
Contains pure role fitting, ordered stack positioning, greedy phrase wrapping and caption anchors. Tests cover overlap, clamping, behind-subject Z values and layout-specific positions.

### remotion/src/text/textMotion.ts
Implements every configured text entrance/exit as a pure transform with exact endpoints. Its registries join the shared vocabulary check, including the specified scale-pop overshoot.

### remotion/src/text/TextLighting.tsx
Mounts ambient, directional key/fill and rim lights for the extruded materials. The picture planes remain unlit and retain their existing colors.

### remotion/src/text/Text3D.tsx
Renders face/side materials, timed transforms, emphasis depth/pulse and three soft-shadow copies. Its explicit draw order allows behind-subject and front text to share the same scene camera.

### remotion/src/text/TextStack3D.tsx
Fits and positions the scheduled scene items without reordering them. It uses the real camera's visible text-plane bounds and the Part 7 Z map to avoid cropping holding text and to preserve subject occlusion.

### remotion/src/text/captionChunks.ts
Splits the full word stream at punctuation, count/character limits, gaps and scene/beat boundaries. The phrase windows reserve word positions before each word is spoken.

### remotion/src/text/CaptionLayer3D.tsx
Renders one fixed-camera caption canvas above all scenes with per-word pop/tilt/depth timing. It keeps future words invisible in their final positions and applies active/emphasis colors and sizes.

### remotion/src/text/CaptionFlat.tsx
Provides the inexpensive HTML caption style using the same phrase/word timing. It loads the selected copied font with delayRender and is the first text-error fallback.

### remotion/src/text/CaptionLayer.tsx
Registers and selects pop3d, flat and off caption styles once at the video root. It avoids duplicate captions during overlapping scene transitions.

### remotion/src/text/FlatTextStack.tsx
Renders scene items as HTML only when the final all-flat fallback is selected. It retains their schedule, order, colors and entrance/exit transforms.

### remotion/src/text/GlyphTest.tsx
Renders the requested counter-glyph string at a 25-degree angle, plus a supplementary lowercase a. Its shallow diagnostic bevel/extrusion keeps narrow openings inspectable without changing normal video settings.

### remotion/tests/text.test.ts
Tests every text motion endpoint, chunks, layout math, overshoot, geometry caching and both real WOFF1 files. The geometry tests explicitly require holes in the requested glyphs and verify the behind-subject Z contract.

### tests/test_part8.py
Covers scheduling, font safety/profile selection, missing glyphs, manifest/public font fields, bounded fallback retries and the render version bump. The local stub Node supplies controlled text failures without network or real service use.

### docs/PART8_ACCEPTANCE.md
Records the exact acceptance commands, generated artifacts, timings, glyph inspection and font-switch results. It also identifies unavailable Windows/Git/source-job checks without treating them as passed.

Modified files are requirements.txt, style/visual.json, config/motion_vocab.json, guideforge/motion_vocab.py, guideforge/render_manifest.py, guideforge/schemas/render_manifest.json, guideforge/schemas/__init__.py, guideforge/render.py, guideforge/core/pipeline.py, guideforge/stages/s09_render.py, guideforge/motion_demo.py, guideforge/motion_cli.py, guideforge/cli.py, remotion/package.json, remotion/package-lock.json, remotion/scripts/check-vocab.mjs, remotion/src/types.ts, remotion/src/sample.ts, remotion/src/Video.tsx, the existing motion slots/canvas/assets/picture components, tests/conftest.py, tests/fakes/node_stub.py, README.md, remotion/README.md, docs/MOTION.md, docs/SCENE_PLAN.md and docs/DECISIONS.md. Stage 09 is version 2; audio mixing, QC and redo remain in Part 9.

## Part 9

### guideforge/audio_mix.py
This builds the narration, ducked music and delayed SFX graph, then muxes AAC audio with the silent video. QC reuses it for one optional gain correction, and Part 10 receives the final file.

### guideforge/qc.py
This contains pure ffmpeg diagnostic parsers and final media checks. It writes covers, review frames and reports that the Part 10 reviewer and packaging step will inspect.

### guideforge/stages/s10_qc.py
This registers the real QC stage with its dependency and configuration contract. The compatibility `stages/qc.py` entry keeps the established stage registry working.

### guideforge/versions.py
This lists stage versions, manages explicit version pins and writes immutable patched versions. Redo uses it now; the Part 10 bot can call the same functions.

### guideforge/job_runtime.py
This opens an existing job with its snapshot, effective style, providers and current pinned outputs. Editing services use this context without executing stages, and Part 10 can use it too.

### guideforge/feedback.py
This classifies and validates owner feedback with one repair attempt and adds explicitly remembered rules. It supplies plain Python functions for the CLI and later Telegram bot.

### guideforge/redo.py
This applies actions, patches one scene, manages rerolls and voice overrides, and records attempt history. All actual stage execution calls the existing pipeline; Part 10 uses these same entry points.

### guideforge/stylefrom.py
This measures a reference video's pacing, palette, speech and loudness, then saves a new style profile. It clips extracted settings to supported limits and reports effects a later developer could add.

### guideforge/fixtures.py
This provides small valid offline feedback, scene patch and style extraction replies. It keeps dry configurations independent of real Codex and image services.

### prompts/feedback.md
This is the architect's feedback-classification instruction template. Owner feedback becomes validated actions used now by redo and later by the bot.

### prompts/scene_patch.md
This requests a complete replacement for exactly one existing scene. The code checks the unchanged id and beat mapping before committing a new plan version.

### prompts/style_extract.md
This asks for style settings and unsupported effects from measurements and contact sheets. Extracted settings create a new profile without copying source content.

### guideforge/schemas/feedback.json
This defines the exact feedback action and suggested-rule object shapes. Python adds limits, current-scene membership and voice-format checks.

### guideforge/schemas/scene_patch.json
This stores the single-scene schema template. Runtime scene patching reuses the plan schema with vocabulary enums freshly injected.

### guideforge/schemas/style_extract.json
This defines the extracted profile shape. Style extraction adds current vocabulary enums before requesting structured output and clips editable numeric settings in Python.

### tests/test_part9.py
These tests cover audio graphs and cache reuse, QC diagnostics and real ffmpeg artifacts, fresh output hashes, pins, patches, feedback repairs, rerolls, remembered rules and profile measurements. Network calls remain blocked, so Part 10 can retain these checks as regression coverage.

### docs/AUDIO.md
This documents the final mix filter graph, compressor calibration, encoding and editable gains. Later audio changes can follow the same contract.

### docs/QC.md
This explains every check, severity, gain correction and review output location. It gives the later human-review interface a clear diagnostic contract.

### docs/REDO.md
This describes modification commands, version pins, hand edits, rerolls and style extraction. It also identifies the plain Python services for the Part 10 bot.

### docs/PART9_ACCEPTANCE.md
This records every Part 9 acceptance command, result, artifact location and remaining verification limit. It also lists the implementation files so Part 10 can review the delivered contract.

### style/profiles/tryout/style_guide.md
This is the new guide extracted during the real local-video acceptance check. Future jobs can choose it with `--style tryout`.

### style/profiles/tryout/visual.json
This contains the root visual defaults with only validated extracted settings merged in. Existing font settings remain unchanged for later render jobs.

### style/profiles/tryout/voice.json
This contains the extracted speaking-rate preference for the tryout profile. A later per-job voice override still takes precedence.

### style/profiles/tryout/STYLEFROM_REPORT.md
This records the measured style, supported settings and effects that were not represented by the extraction vocabulary. It includes the requested legal rule and motion-library extension advice.


## Part 10

### guideforge/packaging_checks.py

Checks posting-text limits, repairs the copied hook and removes invalid hashtags. It adds disclosure and source credit deterministically, keeping platform limits and required text intact.

### guideforge/publishing.py

Validates the owner’s chosen platform modes and routes a deliberate publication through the existing pipeline. Telegram and the CLI share these approval and publishing rules.

### guideforge/auth.py

Runs the owner-authorized Google and TikTok browser setup and refreshes stored tokens. Status commands report configuration or expiry without displaying credential values.

### guideforge/settings.py

Writes validated machine-local config changes without replacing unrelated settings. Bot model, style and schedule choices use the same committed defaults and strict configuration rules.

### guideforge/discovery.py

Maintains editable source lists and filters, ranks and deduplicates candidate links. Optional Codex selection falls back to deterministic score order, and discovery itself never publishes.

### guideforge/operations.py

Creates consistent SQLite backups and inspects Git status. Updates refuse running work or local changes before using the existing fast-forward update scripts.

### guideforge/operations_cli.py

Connects Part 10 argparse commands to the same functions used by Telegram. Public publication and updates require explicit confirmation in the command line flow.

### guideforge/bot/__init__.py

Defines the completed bot package. The application entry point imports it through the CLI while tests can import individual command functions.

### guideforge/bot/messenger.py

Defines the small messaging interface used by command logic. FakeMessenger records text, media, edits and buttons for offline tests and the executable selftest.

### guideforge/bot/telegram_adapter.py

Implements Messenger with python-telegram-bot on its event loop. Synchronous command and worker threads use this thin boundary to send media, copyable text and buttons.

### guideforge/bot/handlers.py

Contains plain owner-command functions for ideas, drafts, review, approval, redo, assets and settings. It rejects unauthorized users before handling their content and shares the existing GuideForge services.

### guideforge/bot/runner.py

Runs the oldest queued job with one worker and throttled status edits. It keeps the machine awake, checks cancellation and recovers an interrupted job once without discarding completed stages.

### guideforge/bot/scheduler.py

Checks the configured local time and records one daily discovery run. It queues capped jobs for human review and performs daily backups without approving any publication.

### guideforge/bot/drafts.py

Stores the owner’s single persistent draft in SQLite. Source, notes, owner script, style and model choice survive a bot restart until the owner runs or drops the draft.

### guideforge/bot/formatting.py

Builds the short help and review messages. Its splitter respects a conservative Telegram text limit, including emoji represented by two UTF-16 units.

### guideforge/bot/app.py

Wires polling, authorized updates, the worker, scheduled maintenance and settings reload. It also supplies interactive bot setup and a real offline FakeMessenger workflow through the CLI selftest.

### guideforge/providers/discovery/ytdlp_discovery.py

Lists editable profile and search sources with flat yt-dlp extraction. It uses the existing cookie preference and isolates each failing source so the others still contribute candidates.

### guideforge/providers/publish/http.py

Provides bounded requests and transient-only retries for publisher protocols. It checks returned upload hosts and polls remote processing with a deadline while keeping errors free of token-bearing payloads.

### guideforge/providers/publish/youtube.py

Uploads approved YouTube videos in resumable eight-megabyte chunks through a bounded requests-backed Google SDK transport. It reports returned privacy and treats an unavailable thumbnail as a warning.

### guideforge/providers/publish/facebook.py

Implements Facebook Page Reel session creation, binary upload, status polling and draft/public finish. It remains marked untested with real credentials until the owner verifies their Page permissions.

### guideforge/providers/publish/instagram.py

Requests a resumable Reel container and publishes only after explicit public approval. It refuses clearly when the current login cannot obtain an upload URI, reflecting the documented Meta capability limitation.

### guideforge/providers/publish/tiktok.py

Uploads sequential chunks to TikTok’s inbox draft endpoint. The owner completes editing and posting in TikTok; direct posting is absent.

### guideforge/stages/s11_packaging.py

Makes Codex look at the QC review sheet and first cover alongside the script. It validates one package per enabled platform and writes copyable text plus the pinned comment.

### guideforge/stages/s13_publish.py

Processes only approved targets, isolates failures and records per-platform results. Local exports stay available and fake runs cannot call an API publisher.

### guideforge/db/migrations/002_part10.sql

Adds persistent drafts, daily schedule records, approvals and publish notes. The existing transactional migration runner applies it once and safely skips it on subsequent runs.

### config/discovery.json

Provides an intentionally empty committed example of profile and search lists. The owner’s machine-specific lists are stored in the ignored local override file.

### prompts/discovery_pick.md

Requests useful, recent GTA tips from candidate data inside untrusted markers. Selection failure leaves deterministic scoring in control.

### guideforge/schemas/packaging.json

Defines the exact pinned-comment and platform-package response shape. The packaging checker applies current platform limits and deterministic post-processing after the structured reply.

### scripts/install_autostart_windows.ps1

Creates or updates the hidden GuideForge Bot logon task with the correct working directory and virtual-environment Python. It permits battery operation and retries failures without installing or changing platform credentials.

### scripts/uninstall_autostart_windows.ps1

Stops and removes the GuideForge Bot Scheduled Task if it exists. Re-running it is safe when the task has already been removed.

### scripts/install_autostart_mac.sh

Writes and loads the user LaunchAgent using paths discovered from the script location. Conditional KeepAlive restarts failures without duplicating a successful detached update restart.

### scripts/uninstall_autostart_mac.sh

Unloads and removes the user’s GuideForge LaunchAgent when present. It leaves source code, jobs and credentials intact.

### scripts/keep_awake_windows.ps1

Reads the current plugged-in sleep settings and asks for YES before changing them to never. It prints exact restore commands and leaves battery settings unchanged.

### docs/TELEGRAM.md

Explains every phone command with examples and describes review, text copying and the extra public confirmation. It also explains offline selftest use and upload size limits.

### docs/DISCOVERY.md

Explains source lists, ranking, deduplication and the local-time daily schedule. It makes clear that discovered jobs still need human approval.

### docs/PUBLISHING.md

Gives numbered account-setup steps and describes each supported mode. It records external API limitations, safe export defaults and which real credential tests remain for the owner.

### docs/OPERATIONS.md

Explains autostart, keeping awake, updates, backups and interrupted-job recovery. It identifies the Git remote prerequisite and how to avoid running one token on two computers.

### docs/PART10_ACCEPTANCE.md

Records final commands, test results, artifacts and owner-only setup steps. It also lists files added or changed and the verification limits of this Mac-only, credential-free implementation run.

### tests/test_part10.py

Checks packaging, approval safety, mocked upload protocols, discovery, scheduling and the phone workflow. It also covers recovery, token refresh, backup retention, safe process arguments and asset limits without real accounts.

## Part 11 — engine improvements

Every path below is a new or changed file. The supplied background is identified separately as preserved owner input.

### `README.md`

Explains the readme workflow in plain language. It records usage, results or decisions for the owner and later dashboard work.

### `config/default.json`

Supplies editable defaults for the new settings and empty model choices for new tasks. Machine-specific settings still belong in ignored local config.

### `docs/DECISIONS.md`

Explains the decisions workflow in plain language. It records usage, results or decisions for the owner and later dashboard work.

### `docs/DISCOVERY.md`

Explains the discovery workflow in plain language. It records usage, results or decisions for the owner and later dashboard work.

### `docs/REDO.md`

Explains the redo workflow in plain language. It records usage, results or decisions for the owner and later dashboard work.

### `docs/TELEGRAM.md`

Explains the telegram workflow in plain language. It records usage, results or decisions for the owner and later dashboard work.

### `guideforge/assets.py`

Adds profile background fields and automatic optional music analysis to existing asset services. Failed analysis warns while keeping a successfully installed track.

### `guideforge/audio_mix.py`

Reads per-job track and gain choices when creating the final mix. It saves audio settings for before/after comparisons.

### `guideforge/bot/app.py`

Collects photo albums before sending them to the shared upload service. Its offline selftest now prints style, attachment, frame and redo-change events.

### `guideforge/bot/formatting.py`

Explains the new draft, frame, source and music commands in help. Approval and export instructions remain visible.

### `guideforge/bot/handlers.py`

Connects draft choices, attachments, style buttons and checked redo reports to existing commands. Completed jobs still wait for explicit owner approval.

### `guideforge/bot/scheduler.py`

Carries each discovery source’s style into the job and explains it in the daily message. It also syncs known own-channel titles with the existing daily backup.

### `guideforge/cli.py`

Adds the new flags and commands, prints routing before redo and expands doctor checks. It keeps human console output on Rich and preserves portable entry-point behavior.

### `guideforge/config.py`

Validates the new media limits, style choices, audio selection settings and feedback bounds. New model tasks accept the same free-text model names as existing tasks.

### `guideforge/core/hashing.py`

Loads profile topics and binary reference pictures without treating image bytes as text. It fingerprints primary outputs without including upstream row versions, paths or audit timing.

### `guideforge/core/jobs.py`

Creates a job with a saved style choice, reason, overrides and optional pictures. It records an available title for topic checks while keeping exact source-duplicate and approval rules.

### `guideforge/core/pipeline.py`

Runs every stage through the existing single execution path and honors explicit invalidation markers. Normal caches now use upstream useful contents, and job-specific choices enter only relevant inputs.

### `guideforge/core/stage.py`

Keeps the stage result contract and records the producing contract version for inspection. That audit field does not enter upstream content hashes.

### `guideforge/discovery.py`

Accepts old source strings and new source/style objects and exposes a dropped-candidate report. Topic checks run after the existing ranking and source-duplicate checks.

### `guideforge/errors.py`

Adds clear technical-reference and safety-rejection error types. Callers can retry supported format failures without treating a safety block as a technical failure.

### `guideforge/image_cli.py`

Uses the active profile’s references for image smoke tests through the same provider. Setup remains optional and does not download the large image model.

### `guideforge/job_display.py`

Shows a job’s saved profile, selection reason and per-video choices. It keeps existing stage inspection and output links.

### `guideforge/job_runtime.py`

Loads effective job overrides while opening a finished job for services. Editing commands and the future dashboard see the same inputs as the pipeline.

### `guideforge/prompts.py`

Injects topic fields and a clearly marked owner-feedback block into editable templates. Default topic text stays the existing GTA guide wording.

### `guideforge/providers/discovery/ytdlp_discovery.py`

Reads each profile or search object using existing flat extraction. Each candidate retains its source style for the daily run.

### `guideforge/providers/image/codex_imagegen.py`

Attaches scene and sorted style references, logs redacted failures and charges one logical fallback attempt. It recognizes explicit safety blocks and reports them without another request.

### `guideforge/providers/image/fake.py`

Uses the supplied seed when making repeatable fixture pictures. This lets offline reroll tests detect whether the requested image really changed.

### `guideforge/providers/tts/fake.py`

Uses the supplied speaking rate when writing fixture audio and timings. Slower and faster feedback can therefore be verified offline.

### `guideforge/redo.py`

Routes owner edits through one invalidation service, clears affected pins and approval, and runs the pipeline. It compares useful outputs afterward so a completed process does not falsely promise a changed video.

### `guideforge/render_manifest.py`

Maps owner-image and reference modes into the existing rendered image scene type. No new map or layout renderer is added in this part.

### `guideforge/scene_checks.py`

Warns when an image prompt is too vague or lacks time, lighting and camera clues. Existing strict scene-plan validation remains in force.

### `guideforge/schemas/feedback.json`

Accepts visuals and audio as feedback targets alongside existing targets. The router still cross-checks the model’s answer before acting.

### `guideforge/stages/s05_script.py`

Updates the script stage to consume Part 11 choices and report meaningful output. It remains registered in the same pipeline and is reused by CLI, Telegram and later dashboard work.

### `guideforge/stages/s06_scene_plan.py`

Updates the scene plan stage to consume Part 11 choices and report meaningful output. It remains registered in the same pipeline and is reused by CLI, Telegram and later dashboard work.

### `guideforge/stages/s08_visuals.py`

Updates the visuals stage to consume Part 11 choices and report meaningful output. It remains registered in the same pipeline and is reused by CLI, Telegram and later dashboard work.

### `guideforge/stages/s09_render.py`

Updates the render stage to consume Part 11 choices and report meaningful output. It remains registered in the same pipeline and is reused by CLI, Telegram and later dashboard work.

### `guideforge/stages/s11_packaging.py`

Updates the packaging stage to consume Part 11 choices and report meaningful output. It remains registered in the same pipeline and is reused by CLI, Telegram and later dashboard work.

### `guideforge/stages/s13_publish.py`

Updates the publish stage to consume Part 11 choices and report meaningful output. It remains registered in the same pipeline and is reused by CLI, Telegram and later dashboard work.

### `guideforge/stylefrom.py`

Adds screenshots, folders and video frames to style extraction while retaining the old command. It saves code-measured colours, small references and an overwrite-safe report.

### `guideforge/styles.py`

Extends the existing copy and inheritance helpers to topic files and reference pictures. Profiles remain ordinary editable folders for later dashboard editing.

### `guideforge/visual_utils.py`

Adds avoid looks and style-reference contents to image prompt and cache helpers. It retains deterministic image sizing, hashes and contact sheets.

### `prompts/discovery_pick.md`

Holds editable instructions for discovery pick. Part 11 supplies topic, feedback or reference data to this template, and later tools reuse it without hard-coded wording.

### `prompts/image_gen.md`

Holds editable instructions for image gen. Part 11 supplies topic, feedback or reference data to this template, and later tools reuse it without hard-coded wording.

### `prompts/packaging.md`

Holds editable instructions for packaging. Part 11 supplies topic, feedback or reference data to this template, and later tools reuse it without hard-coded wording.

### `prompts/scene_plan.md`

Holds editable instructions for scene plan. Part 11 supplies topic, feedback or reference data to this template, and later tools reuse it without hard-coded wording.

### `prompts/script.md`

Holds editable instructions for script. Part 11 supplies topic, feedback or reference data to this template, and later tools reuse it without hard-coded wording.

### `prompts/style_extract.md`

Holds editable instructions for style extract. Part 11 supplies topic, feedback or reference data to this template, and later tools reuse it without hard-coded wording.

### `style/profiles/calm/visual.json`

Stores the editable look, reference avoidance and reusable background rules. The owner’s current background selection is retained where it was already present.

### `style/profiles/tryout/visual.json`

Stores the editable look, reference avoidance and reusable background rules. The owner’s current background selection is retained where it was already present.

### `style/visual.json`

Stores the editable look, reference avoidance and reusable background rules. The owner’s current background selection is retained where it was already present.

### `tests/conftest.py`

Checks the changed engine behavior using fakes and local fixtures. Existing expectations were changed only for the new migration, required defaults and content-based caching contract; media-tool tests remain explicitly marked.

### `tests/test_cli.py`

Checks the changed engine behavior using fakes and local fixtures. Existing expectations were changed only for the new migration, required defaults and content-based caching contract; media-tool tests remain explicitly marked.

### `tests/test_foundation.py`

Checks the changed engine behavior using fakes and local fixtures. Existing expectations were changed only for the new migration, required defaults and content-based caching contract; media-tool tests remain explicitly marked.

### `tests/test_part10.py`

Checks the changed engine behavior using fakes and local fixtures. Existing expectations were changed only for the new migration, required defaults and content-based caching contract; media-tool tests remain explicitly marked.

### `tests/test_part5.py`

Checks the changed engine behavior using fakes and local fixtures. Existing expectations were changed only for the new migration, required defaults and content-based caching contract; media-tool tests remain explicitly marked.

### `tests/test_part6.py`

Checks the changed engine behavior using fakes and local fixtures. Existing expectations were changed only for the new migration, required defaults and content-based caching contract; media-tool tests remain explicitly marked.

### `tests/test_part9.py`

Checks the changed engine behavior using fakes and local fixtures. Existing expectations were changed only for the new migration, required defaults and content-based caching contract; media-tool tests remain explicitly marked.

### `assets/backgrounds/sunset_palms.png`

This is the owner’s already supplied background, preserved from before Part 11. It is not a newly generated replacement.

### `docs/MEDIA.md`

Explains the media workflow in plain language. It records usage, results or decisions for the owner and later dashboard work.

### `docs/MUSIC.md`

Explains the music workflow in plain language. It records usage, results or decisions for the owner and later dashboard work.

### `docs/OWNER_VIDEO_REQUIREMENTS.md`

Preserves the owner’s requested background, exact reference detail, map views and caption corrections. It explicitly keeps that follow-up separate from the architect’s Part 11 work.

### `docs/PART11_ACCEPTANCE.md`

Explains the part11 acceptance workflow in plain language. It records usage, results or decisions for the owner and later dashboard work.

### `docs/PART11_FILES.md`

Explains the part11 files workflow in plain language. It records usage, results or decisions for the owner and later dashboard work.

### `docs/PART11_TELEGRAM_TRANSCRIPT.md`

Explains the part11 telegram transcript workflow in plain language. It records usage, results or decisions for the owner and later dashboard work.

### `docs/STYLES.md`

Explains the styles workflow in plain language. It records usage, results or decisions for the owner and later dashboard work.

### `guideforge/api.py`

Provides typed JSON-friendly wrappers for job creation, inspection, edits, approval, profiles, assets and scheduling. A future dashboard can call these functions without a new execution path.

### `guideforge/api_surface.md`

Lists importable engine functions and their inputs for the future dashboard. It describes an API surface only and does not start a web server.

### `guideforge/bot/part11.py`

Adapts Telegram commands and uploads to the shared profile, media and draft functions. It formats owner-facing draft counts and choices without starting a dashboard.

### `guideforge/changes.py`

Compares old and new script, plan, voice, picture, audio, render and package values. It writes the same structured and readable report that CLI, Telegram and the future dashboard can show.

### `guideforge/db/migrations/003_part11.sql`

Adds covered topics, per-job media and recently used music tables. The existing tracked migration runner can apply it safely more than once.

### `guideforge/draft_inputs.py`

Stores draft attachments and per-video choices independently of Telegram delivery. It copies pictures into jobs and applies the same ownership and count limits.

### `guideforge/feedback_effect.py`

Checks normalized script wording against the previous version using edit distance. A real model gets one repair chance before the report marks an ignored request as no change.

### `guideforge/image_references.py`

Retries only distinct technical reference failures in the specified reference-removal order. Explicit safety rejections stop instead of being evaded.

### `guideforge/job_overrides.py`

Validates and saves one job’s voice, background, music, fonts, model and profile choices. The pipeline reads these choices without changing global defaults.

### `guideforge/music.py`

Measures tracks with FFmpeg and numpy and keeps mood suggestions separate from owner tags. It chooses repeatable tracks while avoiding recent jobs and honoring overrides.

### `guideforge/owner_media.py`

Stores pictures, ownership, modes and explicit or automatic scene assignments. It enforces the ownership guard and fits owner images without image-generation calls.

### `guideforge/palette.py`

Measures deterministic colours with median-cut, luma filtering and nearby-colour merging. It chooses profile colours and creates a small swatch without asking a model for colours.

### `guideforge/part11_cli.py`

Dispatches new CLI commands to plain engine functions. It prints JSON-friendly results without hiding pipeline logic in argparse.

### `guideforge/redo_router.py`

Matches feedback words to all relevant stages and explains a vague guess. It turns voice and audio requests into bounded code-only settings.

### `guideforge/style_profiles.py`

Lists profile topics and resolves a job’s choice once using the agreed precedence. It passes a short source summary to automatic selection and falls back safely when the reply is invalid.

### `guideforge/topics.py`

Records covered titles, syncs own-channel titles and checks topic overlap. Its model duplicate pass has failure fallback, validated IDs and a seventy-percent limit.

### `guideforge/video_frames.py`

Scores video samples for sharpness and usable light, spreads choices across time and removes near-duplicates. It saves full-resolution selected frames, scores, timestamps and contact sheets.

### `prompts/style_pick.md`

Holds editable instructions for style pick. Part 11 supplies topic, feedback or reference data to this template, and later tools reuse it without hard-coded wording.

### `prompts/topic_dedupe.md`

Holds editable instructions for topic dedupe. Part 11 supplies topic, feedback or reference data to this template, and later tools reuse it without hard-coded wording.

### `style/profiles/calm/topic.json`

Defines the profile’s video kind, structure, scene needs and post wording. It is editable and inherited when missing from an older profile.

### `style/profiles/car-guide/examples/README.md`

Explains a copied profile or the measured acceptance style. It gives the owner a readable starting point for later editing.

### `style/profiles/car-guide/feedback_rules.md`

Stores explicitly remembered writing or appearance rules. It starts from the existing copied profile and remains owner-editable.

### `style/profiles/car-guide/pronunciation.json`

Stores the profile’s pronunciation substitutions. The voice stage uses them while making speech and aligning captions.

### `style/profiles/car-guide/style_guide.md`

Sets the profile’s writing voice, pacing, hooks and structure. The script and planning prompts read it at job time.

### `style/profiles/car-guide/topic.json`

Defines the profile’s video kind, structure, scene needs and post wording. It is editable and inherited when missing from an older profile.

### `style/profiles/car-guide/visual.json`

Stores the editable look, reference avoidance and reusable background rules. The owner’s current background selection is retained where it was already present.

### `style/profiles/car-guide/voice.json`

Stores the profile’s speech defaults. Per-job choices can override them without editing the profile.

### `style/profiles/tryout-images/STYLEFROM_REPORT.md`

Explains a copied profile or the measured acceptance style. It gives the owner a readable starting point for later editing.

### `style/profiles/tryout-images/feedback_rules.md`

Stores explicitly remembered writing or appearance rules. It starts from the existing copied profile and remains owner-editable.

### `style/profiles/tryout-images/palette.png`

Provides a small reference or palette preview created from generated acceptance screenshots. It demonstrates the editable style-reference workflow without copying a real character or logo.

### `style/profiles/tryout-images/pronunciation.json`

Stores the profile’s pronunciation substitutions. The voice stage uses them while making speech and aligning captions.

### `style/profiles/tryout-images/refs/01.jpg`

Provides a small reference or palette preview created from generated acceptance screenshots. It demonstrates the editable style-reference workflow without copying a real character or logo.

### `style/profiles/tryout-images/refs/02.jpg`

Provides a small reference or palette preview created from generated acceptance screenshots. It demonstrates the editable style-reference workflow without copying a real character or logo.

### `style/profiles/tryout-images/style_guide.md`

Sets the profile’s writing voice, pacing, hooks and structure. The script and planning prompts read it at job time.

### `style/profiles/tryout-images/style_report.md`

Explains a copied profile or the measured acceptance style. It gives the owner a readable starting point for later editing.

### `style/profiles/tryout-images/topic.json`

Defines the profile’s video kind, structure, scene needs and post wording. It is editable and inherited when missing from an older profile.

### `style/profiles/tryout-images/visual.json`

Stores the editable look, reference avoidance and reusable background rules. The owner’s current background selection is retained where it was already present.

### `style/profiles/tryout-images/voice.json`

Stores the profile’s speech defaults. Per-job choices can override them without editing the profile.

### `style/profiles/tryout/topic.json`

Defines the profile’s video kind, structure, scene needs and post wording. It is editable and inherited when missing from an older profile.

### `style/profiles/update-news/examples/README.md`

Explains a copied profile or the measured acceptance style. It gives the owner a readable starting point for later editing.

### `style/profiles/update-news/feedback_rules.md`

Stores explicitly remembered writing or appearance rules. It starts from the existing copied profile and remains owner-editable.

### `style/profiles/update-news/pronunciation.json`

Stores the profile’s pronunciation substitutions. The voice stage uses them while making speech and aligning captions.

### `style/profiles/update-news/style_guide.md`

Sets the profile’s writing voice, pacing, hooks and structure. The script and planning prompts read it at job time.

### `style/profiles/update-news/topic.json`

Defines the profile’s video kind, structure, scene needs and post wording. It is editable and inherited when missing from an older profile.

### `style/profiles/update-news/visual.json`

Stores the editable look, reference avoidance and reusable background rules. The owner’s current background selection is retained where it was already present.

### `style/profiles/update-news/voice.json`

Stores the profile’s speech defaults. Per-job choices can override them without editing the profile.

### `style/topic.json`

Defines the profile’s video kind, structure, scene needs and post wording. It is editable and inherited when missing from an older profile.

### `tests/test_part11.py`

Checks the changed engine behavior using fakes and local fixtures. Existing expectations were changed only for the new migration, required defaults and content-based caching contract; media-tool tests remain explicitly marked.

### `tests/test_part11_redo.py`

Checks the changed engine behavior using fakes and local fixtures. Existing expectations were changed only for the new migration, required defaults and content-based caching contract; media-tool tests remain explicitly marked.

## Part 12 — live activity and local server

These files were created or changed after Part 11. Existing owner assets and deferred video requirements were preserved.

### `.env.example`

Documents the empty dashboard-token setting for non-loopback access. It contains no secret value.

### `README.md`

Explains the readme workflow or recorded implementation result in plain language. It gives the owner and the later dashboard work a stable reference.

### `config/activity_messages.json`

Contains the owner-editable human message templates and per-stage start sentences. Changing wording here does not require editing Python.

### `config/default.json`

Adds the agreed server and activity defaults plus separate job-log retention. Machine-specific overrides still belong in ignored local config.

### `config/prompt_variables.json`

Records the required variables of each editable prompt. Saving a prompt checks this contract even after an app restart.

### `docs/ACTIVITY.md`

Explains the activity workflow or recorded implementation result in plain language. It gives the owner and the later dashboard work a stable reference.

### `docs/API.md`

Explains the api workflow or recorded implementation result in plain language. It gives the owner and the later dashboard work a stable reference.

### `docs/DASHBOARD.md`

Explains the dashboard workflow or recorded implementation result in plain language. It gives the owner and the later dashboard work a stable reference.

### `docs/DECISIONS.md`

Explains the decisions workflow or recorded implementation result in plain language. It gives the owner and the later dashboard work a stable reference.

### `docs/EXPLAINED.md`

Explains the explained workflow or recorded implementation result in plain language. It gives the owner and the later dashboard work a stable reference.

### `docs/PART12_ACCEPTANCE.md`

Explains the part12 acceptance workflow or recorded implementation result in plain language. It gives the owner and the later dashboard work a stable reference.

### `docs/PART12_FILES.md`

Explains the part12 files workflow or recorded implementation result in plain language. It gives the owner and the later dashboard work a stable reference.

### `docs/TELEGRAM.md`

Explains the telegram workflow or recorded implementation result in plain language. It gives the owner and the later dashboard work a stable reference.

### `guideforge/activity.py`

Saves safe human events to SQLite and a job history file, with editable wording and keyed progress throttling. Scoped routing and heartbeats let every entry point report work without a global current-job variable.

### `guideforge/activity_cli.py`

Adapts serve and log-replay commands to the shared service. Following a log polls the durable source and stops cleanly on keyboard interruption.

### `guideforge/api_surface.md`

Explains the api surface workflow or recorded implementation result in plain language. It gives the owner and the later dashboard work a stable reference.

### `guideforge/audio_mix.py`

Supports the Part 12 live-log and shared-service implementation. It keeps the existing engine boundaries for future parts.

### `guideforge/bot/app.py`

Starts the shared service and optional local server beside Telegram. The service owns the scheduler so the bot does not start a second scheduler loop.

### `guideforge/bot/formatting.py`

Adds the dashboard command to Telegram help. The existing plain text and safe message splitting remain unchanged.

### `guideforge/bot/handlers.py`

Delegates make, go, redo, posting and queue choices to the shared service. It adds the dashboard address and recent human events while keeping Telegram messaging in the bot package.

### `guideforge/bot/runner.py`

Uses the latest human message in the one live status message and supports front-of-queue and requested resume stages. It keeps one worker and the existing recovery behavior.

### `guideforge/bot/scheduler.py`

Emits the daily-run event through the same activity engine. Existing source selection and owner approval remain in force.

### `guideforge/cleanup.py`

Removes expired event rows, stage runs and job logs using job-log retention. Existing source-media cleanup remains separate.

### `guideforge/cli.py`

Adds serve, queue-only make and both log-history/follow commands. Doctor can now return structured rows as well as its console table.

### `guideforge/config.py`

Validates dashboard, activity and job-log-retention settings with the existing strict models. Their schema is exposed to future generic settings screens.

### `guideforge/core/context.py`

Gives stages a small progress method and records Codex task timing and selected models. It preserves existing stage inputs and provider behavior.

### `guideforge/core/jobs.py`

Emits creation, style-selection and approval events from the shared job functions. Jobs made from the CLI or bot therefore appear in the same durable feeds.

### `guideforge/core/pipeline.py`

Automatically records activity and stage-run outcomes around every executed or reused stage. It keeps the same resumable pipeline and emits warnings, review waits and failures.

### `guideforge/core/quota.py`

Reports usage after a successful quota increment. It leaves quota checking and local-day boundaries unchanged.

### `guideforge/db/migrations/004_part12.sql`

Adds indexed human events and stage-run history using the existing safe migration runner. The migration can be applied again without duplicating tables or records.

### `guideforge/editing.py`

Validates owner changes and writes new script, scene or packaging versions while retaining old work. It also protects editable files and prompt variables and keeps previous content in history.

### `guideforge/health.py`

Exposes the existing doctor checks as readable JSON and adds server dependency, token and port checks. It keeps the CLI table and HTTP health view based on the same results.

### `guideforge/humanize.py`

Renders short messages and readable durations from catalog data. Missing fields fall back to safe wording rather than failing the pipeline.

### `guideforge/image_references.py`

Supports the Part 12 live-log and shared-service implementation. It keeps the existing engine boundaries for future parts.

### `guideforge/logging_setup.py`

Keeps the old rotating and job logs and tees records into terminal history. Independent logger instances prevent a job reader from closing the running worker’s handlers.

### `guideforge/operations.py`

Emits a backup completion event from the shared backup operation. It retains safe SQLite backups and the existing update safeguards.

### `guideforge/platform_utils.py`

Adds the allowlisted operating-system folder opener using argument lists. Tests check the macOS, Linux and Windows branches without launching those tools.

### `guideforge/progress.py`

Records stage starts, outcomes, timings, warnings and cache reuse. It calculates weighted progress and historical ETA, and can backfill or close interrupted runs.

### `guideforge/providers/download/ytdlp.py`

Connects the existing provider boundary to the human or terminal logs. It preserves provider selection and avoids exposing credentials or prompt text in live output.

### `guideforge/providers/llm/codex_cli.py`

Connects the existing provider boundary to the human or terminal logs. It preserves provider selection and avoids exposing credentials or prompt text in live output.

### `guideforge/providers/llm/codex_runner.py`

Connects the existing provider boundary to the human or terminal logs. It preserves provider selection and avoids exposing credentials or prompt text in live output.

### `guideforge/providers/transcribe/faster_whisper.py`

Connects the existing provider boundary to the human or terminal logs. It preserves provider selection and avoids exposing credentials or prompt text in live output.

### `guideforge/redo.py`

Emits the redo start and verified changes report to human history. Its stage routing and output checks remain the Part 11 engine.

### `guideforge/render.py`

Streams normal Remotion output so real rendering progress is visible. Review stills no longer reset full-video progress back to zero.

### `guideforge/server/__init__.py`

Marks the server adapter package. Its documentation points business logic back to the shared service.

### `guideforge/server/app.py`

Builds the FastAPI transport, error boundary, static diagnostic page and server lifecycle. It combines the endpoint groups while keeping work in the service.

### `guideforge/server/routes_assets.py`

Maps the assets endpoint group to AppService calls. It handles HTTP input and output without owning pipeline business logic.

### `guideforge/server/routes_events.py`

Maps the events endpoint group to AppService calls. It handles HTTP input and output without owning pipeline business logic.

### `guideforge/server/routes_files.py`

Maps the files endpoint group to AppService calls. It handles HTTP input and output without owning pipeline business logic.

### `guideforge/server/routes_jobs.py`

Maps the jobs endpoint group to AppService calls. It handles HTTP input and output without owning pipeline business logic.

### `guideforge/server/routes_media.py`

Maps the media endpoint group to AppService calls. It handles HTTP input and output without owning pipeline business logic.

### `guideforge/server/routes_schedule.py`

Maps the schedule endpoint group to AppService calls. It handles HTTP input and output without owning pipeline business logic.

### `guideforge/server/routes_settings.py`

Maps the settings endpoint group to AppService calls. It handles HTTP input and output without owning pipeline business logic.

### `guideforge/server/routes_state.py`

Maps the state endpoint group to AppService calls. It handles HTTP input and output without owning pipeline business logic.

### `guideforge/server/routes_styles.py`

Maps the styles endpoint group to AppService calls. It handles HTTP input and output without owning pipeline business logic.

### `guideforge/server/security.py`

Checks tokens, allowed hosts, loopback access and real file paths. It rejects private files and traversal or linked escapes before delivery.

### `guideforge/server/sse.py`

Replays durable human/file history before polling for live rows and heartbeat comments. It resumes from row IDs or byte offsets after reconnects.

### `guideforge/server/uploads.py`

Streams accepted uploads under opaque IDs and enforces purpose and size limits. JSON and multipart transports then refer to those same stored files.

### `guideforge/service.py`

Owns the single app runner, scheduler and draft and exposes the shared engine operations. CLI helpers, Telegram and the HTTP server can use the same business rules, including approval and owner-edit protection.

### `guideforge/stages/s07_voice.py`

Adds activity or owner-edit handling to the voice stage. It remains in the same ordered, resumable pipeline.

### `guideforge/stages/s08_visuals.py`

Adds activity or owner-edit handling to the visuals stage. It remains in the same ordered, resumable pipeline.

### `guideforge/stages/s10_qc.py`

Adds activity or owner-edit handling to the qc stage. It remains in the same ordered, resumable pipeline.

### `guideforge/stages/s11_packaging.py`

Adds activity or owner-edit handling to the packaging stage. It remains in the same ordered, resumable pipeline.

### `guideforge/stages/s13_publish.py`

Adds activity or owner-edit handling to the publish stage. It remains in the same ordered, resumable pipeline.

### `guideforge/style_validation.py`

Checks editable profile JSON against its field types and limits. It rejects invalid colours, voice formats, topic fields and visual settings before saving them.

### `guideforge/subprocess_utils.py`

Streams stdout and stderr concurrently while retaining captured UTF-8 results and timeouts. It handles progress lines and removes echoed Codex prompt input before terminal persistence.

### `guideforge/terminal.py`

Writes redacted, tagged raw lines while preserving ANSI and stable byte positions. It provides file replay, a bounded live tail and size-limit behavior for later clients.

### `requirements-dev.txt`

Adds a pinned HTTPX test client compatible with the existing Telegram package. The compatibility decision is documented rather than silently changing the bot dependency.

### `requirements.txt`

Pins the new server dependencies at the checked stable versions supporting Python 3.11. Existing content-generation dependencies are retained.

### `tests/fakes/node_stub.py`

Checks the new logging, service or server behavior using offline fakes and isolated files. Existing expectations change only where the new migration count or explicitly added behavior requires it.

### `tests/test_foundation.py`

Checks the new logging, service or server behavior using offline fakes and isolated files. Existing expectations change only where the new migration count or explicitly added behavior requires it.

### `tests/test_part10.py`

Checks the new logging, service or server behavior using offline fakes and isolated files. Existing expectations change only where the new migration count or explicitly added behavior requires it.

### `tests/test_part12.py`

Checks the new logging, service or server behavior using offline fakes and isolated files. Existing expectations change only where the new migration count or explicitly added behavior requires it.

### `web_builtin/live.html`

Provides the small, phone-readable two-log diagnostic page with progress and stage status. It uses only the local API and fetch-based SSE, without adding Part 13 screens.


## Part 13A: server groundwork (completed before the screens)

### `guideforge/dashboard_service.py`

Adapts existing engine functions for dashboard counts, voices, platform choices, duplicate warnings, override files, remembered rules and live preview images. It does not bypass approval or automatically resume a job when its settings change. The Part 13A screens will call these operations through HTTP.

### `guideforge/server/routes_dashboard.py`

Exposes the new dashboard operations as small HTTP handlers. It also serves locally generated voice preview files through the same safe-path boundary. The future dashboard uses these routes for real controls.

### `guideforge/server/sessions.py`

Stores expiring browser session digests and limits login attempts. The browser receives an opaque HttpOnly cookie rather than the owner’s secret. This lets future EventSource connections authenticate normally.

### `tests/test_part13a_server.py`

Checks the new routes with fake providers and temporary storage. It exercises cookie and Bearer authentication, rate limiting, limits and modes, duplicate links, override files, rules, previews and safe folder opening. These are server tests, not a substitute for the required future browser walkthrough.

### `docs/ui_demo/guideforge-demo.html`

Preserves the complete design supplied by the owner. It is a visual reference containing demonstration behaviour and is not an implemented application. The structured dashboard must reproduce its appearance while replacing its sample actions.

### `docs/PART13A_ACCEPTANCE.md`

Records the current implementation boundary and actual verification results. It explicitly distinguishes completed server groundwork from the dashboard and browser checks still outstanding. Update it as those screens are implemented.


## Part 13A: the complete dashboard

### `web/index.html`

Hosts the dashboard’s page, navigation and overlay areas. It loads only local styles and modules, and later screens reuse the same shell.

### `web/css/tokens.css`

Keeps the colours, typefaces and shared design variables from the approved demo. Later screens use these same variables for a consistent appearance.

### `web/css/app.css`

Styles the dashboard, cards, timeline, logs and responsive phone layout. It also supplies keyboard focus, reduced motion and safe spacing around the fixed bars.

### `web/js/main.js`

Starts the router, shared live feed and five-second status refresh. It connects the header menu, queue control, usage chips and login handling to the server.

### `web/js/api.js`

Handles JSON requests, upload progress and plain server errors. It keeps cookies on same-origin requests and notifies the job screen after changes.

### `web/js/store.js`

Holds shared state and subscriptions in one place. Screens update their own existing nodes when the relevant state changes.

### `web/js/router.js`

Parses hash routes and supports browser back and forward navigation. It also manages guarded navigation and safely stored tab/filter preferences.

### `web/js/sse.js`

Reconnects live streams using durable cursors and replay deduplication. It backs off failed connections and falls back to polling history.

### `web/js/dom.js`

Builds real DOM elements and inserts strings as text. It also supplies labelled fields, keyed updates, readable stage results and retry panels.

### `web/js/format.js`

Formats durations, file sizes, relative times and posting limits. It also normalizes changes reports for a shared before-and-after renderer.

### `web/js/ansi.js`

Parses supported terminal colours and emphasis into safe text spans. Other escape sequences cannot become browser markup.

### `web/js/views/index.js`

Maps routes to screen modules. Part 13B can add a screen with one module and one route entry.

### `web/js/views/home.js`

Shows real counts, the quick creation form, running-job lanes and video cards. It updates those items from the live feed without replacing the entire screen.

### `web/js/views/new.js`

Hosts the complete video creation form. The form reads the shared server draft and keeps inputs when an action fails.

### `web/js/views/jobs.js`

Provides server-side search, status counts and paginated job rows. Keyboard users can open rows and review waiting videos.

### `web/js/views/job.js`

Coordinates the full job header, preview, pipeline, logs, detail tabs and feedback dock. It refreshes saved versions safely and protects unsaved edits.

### `web/js/views/login.js`

Shows the remote dashboard token field and submits login to the server. It clears that field after a successful login and never saves the token in browser storage.

### `web/js/views/stub.js`

Clearly labels the six next-step destinations as coming later. It contains no pretend settings or action buttons.

### `web/js/views/job/shared.js`

Supplies job-tab loading, error handling and confirmed reruns. Editors can retain unsaved work while clean tabs refresh.

### `web/js/views/job/video.js`

Displays the saved playable video, cover, contact sheet and quality results. Downloads use the current render version and the server’s file endpoints.

### `web/js/views/job/script.js`

Lets the owner edit script beats with word and spoken-length counts. Saving validates on the server and offers an explicit rerun of dependent stages.

### `web/js/views/job/scenes.js`

Shows saved scene pictures, plans, prompts and media assignments. Previewing, regenerating, using owner images and cutting frames call real engine operations.

### `web/js/views/job/audio.js`

Plays narration and draws its decoded waveform. Voice and mix changes write validated overrides and rerun only after confirmation.

### `web/js/views/job/texts.js`

Edits each platform’s posting fields with live limits and copy controls. It saves owner edits and asks before a rewrite can replace them.

### `web/js/views/job/versions.js`

Lists immutable saved stage versions and their current or pinned state. The owner can compare two outputs or explicitly choose a saved version.

### `web/js/views/job/files.js`

Lists actual job files with size and type. Its controls open folders, copy paths, download files and show supported previews.

### `web/js/components/toast.js`

Shows temporary plain-language action and error messages in the live announcement area. It is reused by the core dashboard screens instead of duplicating controls.

### `web/js/components/modal.js`

Creates native focus-trapped dialogs and confirmed actions, restoring focus on close. It is reused by the core dashboard screens instead of duplicating controls.

### `web/js/components/badge.js`

Displays job status with a coloured marker and a readable label. It is reused by the core dashboard screens instead of duplicating controls.

### `web/js/components/tabs.js`

Builds accessible job tabs with arrow-key, Home and End navigation. It is reused by the core dashboard screens instead of duplicating controls.

### `web/js/components/switch.js`

Provides labelled boolean controls with real change callbacks. It is reused by the core dashboard screens instead of duplicating controls.

### `web/js/components/dropdown.js`

Creates native select controls from server-provided or fixed allowed choices. It is reused by the core dashboard screens instead of duplicating controls.

### `web/js/components/filepicker.js`

Uploads selected files through the server and shows actual transfer progress. It is reused by the core dashboard screens instead of duplicating controls.

### `web/js/components/progress.js`

Updates the visual progress fill and its accessible numeric value. It is reused by the core dashboard screens instead of duplicating controls.

### `web/js/components/timeline.js`

Displays all thirteen real stages, their timings, versions, warnings and overall progress. It is reused by the core dashboard screens instead of duplicating controls.

### `web/js/components/phone.js`

Keeps a real video player or latest scene image inside the phone preview. It is reused by the core dashboard screens instead of duplicating controls.

### `web/js/components/logpanel.js`

Loads both durable log histories, follows live changes and offers filtering, copying and older chunks. It is reused by the core dashboard screens instead of duplicating controls.

### `web/js/components/card.js`

Updates a keyed video card with real status, thumbnail and applicable actions. It is reused by the core dashboard screens instead of duplicating controls.

### `web/js/components/approve.js`

Collects explicit platform targets and YES confirmation, then follows publishing or export results. It is reused by the core dashboard screens instead of duplicating controls.

### `web/js/components/files.js`

Opens safe folders and displays images, video, audio or bounded text previews. It is reused by the core dashboard screens instead of duplicating controls.

### `web/js/components/changes.js`

Renders normalized before-and-after reports and lets the owner save suggested rules. It is reused by the core dashboard screens instead of duplicating controls.

### `web/js/components/jobform.js`

Owns source inputs, overrides, uploads and the shared autosaved draft. It is reused by the core dashboard screens instead of duplicating controls.

### `web/js/components/qc.js`

Turns quality-check records into a readable checklist and warning count. It is reused by the core dashboard screens instead of duplicating controls.

### `tests/ui/unit.test.mjs`

Checks the pure UI helpers with Node’s built-in test runner. It covers ANSI, formatting, state, routing, log replacement, limits, changes and executable-looking text.

### `tests/test_part13a_browser.py`

Runs the owner workflow against a local fake-provider server at desktop and phone sizes. It verifies real rendered video and exports and saves screenshots without contacting publishing accounts.

### `tests/ui/readonly_review.py`

Checks a saved real job through a disposable read-only snapshot. It opens all job tabs and proves that the original job files were not changed.

### `docs/UI.md`

Explains dashboard usage, module structure, safe DOM rendering and live updates. It also gives the optional browser-test commands and extension instructions.


### `tests/ui/static_scan.py`

Checks the browser source and Python runtime for unsafe HTML, remote UI dependencies, shell execution and machine-specific paths. It compares configured secrets against UI source and checked logs without printing those secrets.

### `docs/PART13A_FILES.md`

Lists the files created and changed for this part. It distinguishes the dashboard work from the earlier uncommitted Parts 11 and 12 changes.

### `docs/ui_screens/home-desktop.png`

Captures the actual home desktop screen during browser acceptance. It records the approved dark-and-lime layout using real API output rather than a visual mock.

### `docs/ui_screens/home-phone.png`

Captures the actual home phone screen during browser acceptance. It records the approved dark-and-lime layout using real API output rather than a visual mock.

### `docs/ui_screens/job-finished-desktop.png`

Captures the actual job finished desktop screen during browser acceptance. It records the approved dark-and-lime layout using real API output rather than a visual mock.

### `docs/ui_screens/job-finished-phone.png`

Captures the actual job finished phone screen during browser acceptance. It records the approved dark-and-lime layout using real API output rather than a visual mock.

### `docs/ui_screens/job-running-desktop.png`

Captures the actual job running desktop screen during browser acceptance. It records the approved dark-and-lime layout using real API output rather than a visual mock.

### `docs/ui_screens/job-running-phone.png`

Captures the actual job running phone screen during browser acceptance. It records the approved dark-and-lime layout using real API output rather than a visual mock.

### `docs/ui_screens/jobs-desktop.png`

Captures the actual jobs desktop screen during browser acceptance. It records the approved dark-and-lime layout using real API output rather than a visual mock.

### `docs/ui_screens/jobs-phone.png`

Captures the actual jobs phone screen during browser acceptance. It records the approved dark-and-lime layout using real API output rather than a visual mock.

### `docs/ui_screens/new-desktop.png`

Captures the actual new desktop screen during browser acceptance. It records the approved dark-and-lime layout using real API output rather than a visual mock.

### `docs/ui_screens/new-phone.png`

Captures the actual new phone screen during browser acceptance. It records the approved dark-and-lime layout using real API output rather than a visual mock.

### `docs/ui_screens/real-job-desktop.png`

Captures the actual real job desktop screen during browser acceptance. It records the approved dark-and-lime layout using real API output rather than a visual mock.

### `docs/ui_screens/real-review.json`

Records the saved real job selected for read-only inspection and the checks that passed. The review used an isolated copy and verified that original job files stayed unchanged.

### `web/package.json`

Declares that the UI’s JavaScript files are ES modules when Node runs their unit tests. It contains no dependencies, scripts or build step, so the dashboard still runs directly from local files.
