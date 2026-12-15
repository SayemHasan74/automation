CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY AUTOINCREMENT, job_id TEXT, ts TEXT NOT NULL, stage TEXT, level TEXT NOT NULL CHECK(level IN ('info','success','warning','error')), kind TEXT NOT NULL, key TEXT, message TEXT NOT NULL, data_json TEXT);
CREATE INDEX IF NOT EXISTS events_job_id ON events(job_id,id);
CREATE INDEX IF NOT EXISTS events_id ON events(id);
CREATE TABLE IF NOT EXISTS stage_runs(id INTEGER PRIMARY KEY AUTOINCREMENT, job_id TEXT NOT NULL, stage TEXT NOT NULL, version INTEGER, status TEXT NOT NULL CHECK(status IN ('running','done','cached','skipped','failed')), started_at TEXT, finished_at TEXT, seconds REAL, cache_hit INTEGER DEFAULT 0, progress REAL DEFAULT 0, progress_text TEXT, warnings INTEGER DEFAULT 0, error TEXT);
CREATE INDEX IF NOT EXISTS stage_runs_job_stage ON stage_runs(job_id,stage);
