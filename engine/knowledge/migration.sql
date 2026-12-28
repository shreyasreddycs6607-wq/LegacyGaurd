CREATE TABLE IF NOT EXISTS ki_state (
 project TEXT PRIMARY KEY, revision TEXT NOT NULL, body TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ki_chunks (
 project TEXT, revision TEXT, id TEXT, hash TEXT, metadata TEXT,
 body TEXT, tokens TEXT, embedding TEXT, PRIMARY KEY(project,revision,id)
);
CREATE TABLE IF NOT EXISTS ki_events (
 seq INTEGER PRIMARY KEY, project TEXT, revision TEXT, event TEXT, delivered INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ki_history ON ki_events(project,revision);
