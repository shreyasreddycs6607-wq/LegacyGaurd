"""SQLite store: Gemini calls, tests, runs, rounds."""
import json
import os
import sqlite3
import threading
from pathlib import Path

from engine.guard.schema import SCHEMA as GUARD_SCHEMA
from engine.pipeline.schema import SCHEMA as PIPELINE_SCHEMA

ROOT = Path(__file__).resolve().parent.parent
# LG_DATA_DIR: a folder that outlives a deploy, such as a mounted disk. The default goes away with the container.
DB_PATH = Path(os.getenv("LG_DATA_DIR") or ROOT / "data") / "legacyguard.db"
_lock = threading.Lock()
_ready: set[Path] = set()  # databases whose schema this process has already applied

SCHEMA = """
CREATE TABLE IF NOT EXISTS understandings (
  module TEXT, result TEXT, created_at TEXT DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS generated_translations (
  id TEXT PRIMARY KEY, module TEXT, path TEXT, result TEXT, created_at TEXT DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS gemini_calls (
  id INTEGER PRIMARY KEY, ts TEXT DEFAULT (datetime('now')), task TEXT, model TEXT,
  tokens_in INTEGER, tokens_out INTEGER, latency_ms INTEGER, cache_hit INTEGER,
  retries INTEGER, error TEXT, prompt_sha256 TEXT);
CREATE TABLE IF NOT EXISTS tests (
  id TEXT PRIMARY KEY, module TEXT, job_id TEXT, round INTEGER, target_arm TEXT,
  rationale TEXT, inputs TEXT, status TEXT, decision TEXT DEFAULT 'pending',
  provenance TEXT, edits INTEGER DEFAULT 0, shown_at TEXT, decided_at TEXT, review_seconds REAL);
CREATE TABLE IF NOT EXISTS runs (
  run_id TEXT PRIMARY KEY, test_id TEXT, source TEXT, rc INTEGER, duration_ms INTEGER,
  outputs TEXT, lines_hit TEXT, arms_hit TEXT, stdout TEXT, error TEXT,
  created_at TEXT DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS rounds (
  job_id TEXT, round INTEGER, targets TEXT, tests INTEGER, verified INTEGER,
  encode_errors INTEGER, line_pct REAL, arm_pct REAL, created_at TEXT DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS modules (
  id TEXT PRIMARY KEY, name TEXT, source_path TEXT, copy_dir TEXT, status TEXT, reason TEXT,
  created_at TEXT DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS mutations (
  module TEXT, result TEXT, created_at TEXT DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS cobol_mutations (
  module TEXT, result TEXT, created_at TEXT DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS lost_digits (
  module TEXT, result TEXT, created_at TEXT DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS executable_lines (
  module TEXT PRIMARY KEY, lines TEXT);
CREATE TABLE IF NOT EXISTS jobs (
  job_id TEXT PRIMARY KEY, module TEXT, status TEXT, stop_reason TEXT, line_pct REAL,
  arm_pct REAL, rounds INTEGER, gemini_calls INTEGER, tokens_in INTEGER, tokens_out INTEGER,
  seconds REAL, error TEXT, snapshot TEXT, created_at TEXT DEFAULT (datetime('now')));
"""
# Columns added after a table existed: CREATE TABLE IF NOT EXISTS does not add them to old databases.
MIGRATIONS = ("ALTER TABLE jobs ADD COLUMN snapshot TEXT",)


def conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=30)
    c.row_factory = sqlite3.Row
    if DB_PATH not in _ready or not DB_PATH.exists():
        c.executescript(SCHEMA + PIPELINE_SCHEMA + GUARD_SCHEMA)
        for m in MIGRATIONS:
            try:
                c.execute(m)
            except sqlite3.OperationalError:
                pass  # already applied
        _ready.add(DB_PATH)
    return c


def execute(sql: str, params=()) -> None:
    with _lock, conn() as c:
        c.execute(sql, params)


def query(sql: str, params=()) -> list[dict]:
    with _lock, conn() as c:
        return [dict(r) for r in c.execute(sql, params).fetchall()]


def next_id(table: str, col: str, prefix: str, width: int) -> str:
    rows = query(f"SELECT {col} AS v FROM {table} WHERE {col} LIKE ?", (prefix + "%",))
    n = max((int(r["v"][len(prefix):]) for r in rows if r["v"][len(prefix):].isdigit()), default=0)
    return f"{prefix}{n + 1:0{width}d}"


def dumps(x) -> str:
    return json.dumps(x, default=str)
