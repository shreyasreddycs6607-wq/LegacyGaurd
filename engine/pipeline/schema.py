"""Tables of the modernization pipeline. Only CREATE ... IF NOT EXISTS: an existing database keeps everything it has."""
SCHEMA = """
CREATE TABLE IF NOT EXISTS pl_projects (
  project_id TEXT PRIMARY KEY, name TEXT, kind TEXT, module TEXT, example TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS pl_artifacts (
  project_id TEXT, kind TEXT, artifact_id TEXT, version INTEGER, body TEXT, created_at TEXT,
  PRIMARY KEY (project_id, kind, artifact_id, version));
CREATE TABLE IF NOT EXISTS pl_runs (
  pipeline_run_id TEXT PRIMARY KEY, project_id TEXT, body TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS pl_events (
  seq INTEGER PRIMARY KEY AUTOINCREMENT, event_id TEXT UNIQUE, project_id TEXT, pipeline_run_id TEXT, event_type TEXT,
  actor_id TEXT, artifact_type TEXT, artifact_id TEXT, artifact_version INTEGER, timestamp TEXT, metadata TEXT);
CREATE INDEX IF NOT EXISTS pl_events_project ON pl_events (project_id, seq);
CREATE TRIGGER IF NOT EXISTS pl_events_keep BEFORE UPDATE ON pl_events BEGIN SELECT RAISE(ABORT, 'audit events are append-only'); END;
CREATE TRIGGER IF NOT EXISTS pl_events_stay BEFORE DELETE ON pl_events BEGIN SELECT RAISE(ABORT, 'audit events are append-only'); END;
"""
