"""Projects, versioned artifacts and the audit trail.

An artifact is never changed: a change is a new version. What each one was made from is stored with it (`basis`), so
whether it is out of date is worked out by comparing, never by a flag that somebody could forget to set.
"""
import hashlib
import json
import uuid
from contextlib import closing
from datetime import datetime, timezone

from engine import db
from engine.guard import blobs
from engine.pipeline.contracts import AuditEvent


class Problem(ValueError):
    """Something the caller can put right, in plain English."""

    def __init__(self, message: str, status: int = 400, code: str = "invalid_input"):
        super().__init__(message)
        self.status, self.code = status, code


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def short_hash(x) -> str:
    return hashlib.sha256(json.dumps(x, sort_keys=True, default=str).encode()).hexdigest()[:12]


# --- artifacts ----------------------------------------------------------------------------------------------------

def add(pid: str, kind: str, body: dict, artifact_id: str | None = None) -> dict:
    """Store the next version of an artifact and return it. Long texts are kept once (engine/guard/blobs.py)."""
    artifact_id, at = artifact_id or kind, now()
    with db._lock, closing(db.conn()) as c, c:
        c.execute("BEGIN IMMEDIATE")
        version = c.execute("INSERT INTO pl_artifacts SELECT ?,?,?,COALESCE(MAX(version),0)+1,?,? FROM pl_artifacts"
                            " WHERE project_id=? AND kind=? AND artifact_id=? RETURNING version",
                            (pid, kind, artifact_id, blobs.pack(c, pid, body), at, pid, kind, artifact_id)).fetchone()[0]
    return {**body, "artifact_id": artifact_id, "version": version, "created_at": at}


def _select(sql: str, args: tuple) -> list[dict]:
    """The rows with their bodies, read in one transaction so that a deletion cannot come between a row and its texts."""
    with db._lock, closing(db.conn()) as c:
        c.execute("BEGIN")
        rows = c.execute(sql, args).fetchall()
        bodies = blobs.unpack_all(c, args[0], [r["body"] for r in rows])
    return [{**b, "artifact_id": r["artifact_id"], "version": r["version"], "created_at": r["created_at"]} for r, b in zip(rows, bodies)]


def versions(pid: str, kind: str, artifact_id: str | None = None) -> list[dict]:
    """Every version, oldest first."""
    more, args = (" AND artifact_id=?", (pid, kind, artifact_id)) if artifact_id else ("", (pid, kind))
    return _select(f"SELECT * FROM pl_artifacts WHERE project_id=? AND kind=?{more} ORDER BY rowid", args)


def latest(pid: str, kind: str, artifact_id: str | None = None) -> dict | None:
    more, args = (" AND artifact_id=?", (pid, kind, artifact_id)) if artifact_id else ("", (pid, kind))
    rows = _select(f"SELECT * FROM pl_artifacts WHERE project_id=? AND kind=?{more} ORDER BY rowid DESC LIMIT 1", args)
    return rows[0] if rows else None


# --- audit --------------------------------------------------------------------------------------------------------

def emit(pid: str, event_type: str, artifact_type: str, artifact_id: str, version: int | None = None, actor: str = "system",
         run: str | None = None, event_id: str | None = None, **metadata) -> dict:
    """Add one event. Both development tracks use this. Events cannot be changed or removed; the database refuses it."""
    from engine.guard.policy import SCOPE
    user = SCOPE.get().get("user")
    if user and actor != "system":  # who is signed in counts, not the name the page sent
        actor, metadata = user["login"], {**metadata, "identity": f"signed in, {user['role']}"}
    e = AuditEvent(event_id=event_id or uuid.uuid4().hex, project_id=pid, pipeline_run_id=run, event_type=event_type, actor_id=actor, artifact_type=artifact_type,
                   artifact_id=artifact_id, artifact_version=version, timestamp=now(), metadata=metadata)
    db.execute("INSERT INTO pl_events (event_id, project_id, pipeline_run_id, event_type, actor_id, artifact_type, artifact_id, artifact_version,"
               " timestamp, metadata) VALUES (?,?,?,?,?,?,?,?,?,?)",
               (e.event_id, pid, run, event_type, actor, artifact_type, artifact_id, version, e.timestamp, db.dumps(metadata)))
    return e.model_dump()


def events(pid: str, event_type: str = "", actor: str = "", artifact_type: str = "", limit: int = 500) -> list[dict]:
    """Newest first."""
    sql, args = "SELECT * FROM pl_events WHERE project_id=?", [pid]
    for col, v in (("event_type", event_type), ("actor_id", actor), ("artifact_type", artifact_type)):
        if v:
            sql, args = sql + f" AND {col}=?", args + [v]
    rows = db.query(sql + " ORDER BY seq DESC LIMIT ?", (*args, limit))
    return [{**{k: v for k, v in r.items() if k != "seq"}, "metadata": json.loads(r["metadata"])} for r in rows]


# --- projects -----------------------------------------------------------------------------------------------------

def file_id(name: str) -> str:
    return "F-" + short_hash(name.upper())[:8]


def new_project(name: str, kind: str, module: str | None, example: str | None) -> str:
    pid = "P-" + uuid.uuid4().hex[:10]
    db.execute("INSERT INTO pl_projects VALUES (?,?,?,?,?,?)", (pid, name, kind, module, example, now()))
    return pid


def set_kind(pid: str, kind: str, module: str | None) -> None:
    db.execute("UPDATE pl_projects SET kind=?, module=? WHERE project_id=?", (kind, module, pid))


def add_source(pid: str, files: list[dict], actor: str, reason: str = "", own: bool = False) -> dict:
    """files: [{file_name, kind, content}], the program first. A new revision, unless nothing changed."""
    files = [{"file_id": file_id(f["file_name"]), **f} for f in files]
    before = latest(pid, "source")
    if before and before["files"] == files:
        return before
    n = (before["version"] if before else 0) + 1
    rev = add(pid, "source", {"source_revision": f"r{n}-{short_hash([f['content'] for f in files])[:8]}", "files": files, "reason": reason, "own": own})
    emit(pid, "SOURCE_MODIFIED" if before else "SOURCE_UPLOADED", "source", rev["source_revision"], n, actor,
         files=[f["file_name"] for f in files], **({"previous": before["source_revision"]} if before else {}))
    return rev


def projects() -> list[dict]:
    return db.query("SELECT * FROM pl_projects ORDER BY rowid DESC")


def project(pid: str) -> dict:
    """The project with its current source. {.., source_revision, files, source}"""
    rows = db.query("SELECT * FROM pl_projects WHERE project_id=?", (pid,))
    if not rows:
        raise Problem(f"There is no project {pid[:40]}.", 404, "not_found")
    rev = latest(pid, "source")
    return {**rows[0], "source_revision": rev["source_revision"], "files": rev["files"], "source": rev["files"][0]["content"], "own": rev["own"]}
