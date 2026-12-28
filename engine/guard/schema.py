"""Tables of accounts, ownership, privacy and storage. Only CREATE ... IF NOT EXISTS: an existing database keeps everything."""
SCHEMA = """
CREATE TABLE IF NOT EXISTS gd_workspaces (
  id TEXT PRIMARY KEY, name TEXT, model_policy TEXT DEFAULT 'server', retention_days INTEGER, created_at TEXT);
CREATE TABLE IF NOT EXISTS gd_users (
  id TEXT PRIMARY KEY, workspace_id TEXT, login TEXT UNIQUE, password TEXT, role TEXT, active INTEGER DEFAULT 1, created_at TEXT);
CREATE TABLE IF NOT EXISTS gd_sessions (
  token_sha256 TEXT PRIMARY KEY, user_id TEXT, expires_at TEXT);
CREATE TABLE IF NOT EXISTS gd_projects (
  project_id TEXT PRIMARY KEY, workspace_id TEXT, classification TEXT, decided_by TEXT, findings TEXT, state TEXT DEFAULT 'active',
  created_at TEXT, touched_at TEXT);
CREATE INDEX IF NOT EXISTS gd_projects_workspace ON gd_projects (workspace_id);
CREATE TABLE IF NOT EXISTS gd_model_requests (
  id INTEGER PRIMARY KEY, at TEXT, workspace_id TEXT, project_id TEXT, task TEXT, provider TEXT, model TEXT, mode TEXT,
  classification TEXT, decision TEXT, masked TEXT, characters INTEGER);
CREATE TABLE IF NOT EXISTS gd_audit (
  seq INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT, workspace_id TEXT, actor TEXT, action TEXT, resource TEXT, result TEXT);
CREATE INDEX IF NOT EXISTS gd_audit_workspace ON gd_audit (workspace_id, seq);
CREATE TRIGGER IF NOT EXISTS gd_audit_keep BEFORE UPDATE ON gd_audit BEGIN SELECT RAISE(ABORT, 'audit events are append-only'); END;
CREATE TRIGGER IF NOT EXISTS gd_audit_stay BEFORE DELETE ON gd_audit BEGIN SELECT RAISE(ABORT, 'audit events are append-only'); END;
CREATE TABLE IF NOT EXISTS gd_blobs (
  scope TEXT, sha256 TEXT, data BLOB, raw_bytes INTEGER, PRIMARY KEY (scope, sha256));
"""
