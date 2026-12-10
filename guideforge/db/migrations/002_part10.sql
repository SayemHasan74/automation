CREATE TABLE drafts(id INTEGER PRIMARY KEY CHECK(id=1), source TEXT, source_kind TEXT, notes TEXT, script TEXT, style TEXT, model_override TEXT, files_json TEXT, updated_at TEXT);
CREATE TABLE schedule_runs(day TEXT PRIMARY KEY, started_at TEXT, found INTEGER, made INTEGER, note TEXT);
CREATE TABLE approvals(job_id TEXT PRIMARY KEY REFERENCES jobs(id), targets_json TEXT, approved_at TEXT);
ALTER TABLE posts ADD COLUMN notes TEXT;
