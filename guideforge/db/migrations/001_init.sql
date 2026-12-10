CREATE TABLE ideas(id INTEGER PRIMARY KEY, url TEXT, url_key TEXT UNIQUE, source TEXT, note TEXT, status TEXT CHECK(status IN ('new','queued','used','dismissed')), created_at TEXT, job_id TEXT REFERENCES jobs(id));
CREATE TABLE jobs(id TEXT PRIMARY KEY, idea_id INTEGER REFERENCES ideas(id), source_url TEXT, source_key TEXT, status TEXT CHECK(status IN ('queued','running','awaiting_review','approved','publishing','published','failed','cancelled')), current_stage TEXT, style_name TEXT, model_override_json TEXT, config_snapshot_json TEXT, created_at TEXT, updated_at TEXT, error TEXT);
CREATE TABLE job_stages(job_id TEXT REFERENCES jobs(id), stage TEXT, version INTEGER, status TEXT CHECK(status IN ('pending','running','done','failed','skipped')), input_hash TEXT, started_at TEXT, finished_at TEXT, error TEXT, result_path TEXT, PRIMARY KEY(job_id,stage,version));
CREATE TABLE posts(id INTEGER PRIMARY KEY, job_id TEXT REFERENCES jobs(id), platform TEXT, mode TEXT, external_id TEXT, url TEXT, status TEXT, created_at TEXT, UNIQUE(job_id,platform,mode));
CREATE TABLE seen_sources(source_key TEXT PRIMARY KEY, url TEXT, title TEXT, first_seen TEXT, meta_json TEXT);
CREATE TABLE usage(day TEXT, kind TEXT, count INTEGER, PRIMARY KEY(day,kind));
CREATE TABLE kv(key TEXT PRIMARY KEY, value TEXT);
