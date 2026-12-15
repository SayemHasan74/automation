# Activity and terminal logs

Each job has activity.jsonl for human events, terminal.log for technical output and the existing job.log. The events database table is the ordered source for the live human feed. The terminal file is the source for terminal history; its byte offsets stay valid after a restart. Application-wide events and logs are saved under data/logs.

Edit config/activity_messages.json to change wording. stage_started has one sentence per stage. Other entries are templates such as “Generating image {i} of {n}”. Missing placeholders fall back to a safe readable label instead of stopping work. Add a catalog entry, then call `emit(job_id, kind, data={...})` from the engine. Never put prompts, answers or credentials into a human event.

The shipped kinds cover job creation/start/resume/failure/cancellation/review, every stage's start/finish/cache/skip/failure, downloads, transcription, images, speech, rendering, audio mixing, QC, Codex calls, reference fallback, warnings, quotas, approval, posting, redo, style choice and app maintenance. warning and error accept an explicit plain message. Model-used notices record only the selected free-text name, without changing it.

Stages call `ctx.progress(percent=40)` or `ctx.progress(i=3, n=5)`. An optional text argument supplies a clearer message. This updates the running stage row even when the human event is throttled. Events sharing a job and key are replacement lines: identical percent/count values are dropped, and the configured minimum interval limits emissions. Clients keep the latest displayed line for each key while the database keeps every emitted event.

Use `activity.heartbeat(job_id, stage, what)` around long work. A stopped thread event ends the heartbeat when the operation exits. Pipeline stages and Codex operations already use it. The default interval is fifteen seconds. SQL/file event failures are caught and briefly retried, so a busy log database cannot fail the video pipeline.

stage_runs records timing, cache reuse, version, warnings, progress and errors. Overall progress uses activity.stage_weights. A stage's ETA uses the median duration of its last ten completed runs. A job ETA is null when a remaining weighted stage has no timing history. Cached and skipped stages count as finished. On restart, interrupted rows are closed with error “interrupted” before the existing recovery logic resumes jobs.

Old jobs have no invented human events. Their stage-version records can be backfilled into stage_runs, and their original job.log can be copied into terminal history the first time it is requested. That copy is labeled as application output and keeps the original text.

Every scoped external-process helper reads stdout and stderr concurrently, captures both for the caller and streams lines to the terminal file. Carriage-return progress is treated as lines but written at most four times per second per source stream. ANSI colour codes are retained; plain history strips them. Secret values and authorization headers are redacted before writing. Codex stdin is never written to this log, and echoed prompt lines are omitted.

The service keeps a bounded in-memory tail for each running job. Old history and cross-process replay read the file; a recent live cursor can read that same file-backed tail from memory. Above dashboard.terminal_max_mb, progress/debug lines are omitted with one notice; errors, warnings and stage markers continue. A job can still have a large technical log if it produces many warnings. Human event volume remains small through progress throttling.

`python run.py events JOB --follow`, `terminal JOB --follow --plain` and `logs app --follow` show the saved/live streams in a terminal. Omit --follow to print history and exit. Cleanup removes old event rows, stage runs and job logs using cleanup.keep_job_days, default thirty days; source-media retention remains separate.
