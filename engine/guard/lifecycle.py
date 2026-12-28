"""What a workspace stores, its limits, and how projects are deleted, kept and backed up."""
import json
import os
import shutil
import sqlite3
import tempfile
import threading
import time
from collections import defaultdict, deque
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from engine import db
from engine.guard import accounts, blobs
from engine.guard.ingest import _limit
from engine.knowledge.service import MIGRATION
from engine.pipeline.store import Problem, now

TEMP = ("lg-any-", "lg-any-run-")  # folders of programs that ran; each is removed after its run, unless the server was killed
_hits: dict[str, deque] = defaultdict(deque)
_hits_lock = threading.Lock()


# --- limits -------------------------------------------------------------------------------------------------------

def quotas() -> dict:
    return {"workspace_bytes": _limit("LG_WORKSPACE_BYTES", 200 * 1024 * 1024), "projects": _limit("LG_WORKSPACE_PROJECTS", 100)}


def slow_down(key: str, most: int, seconds: int = 60) -> None:
    """At most `most` calls with this key in so many seconds. Counted in this process, which is the only one."""
    t = time.monotonic()
    with _hits_lock:
        if len(_hits) > 10_000:
            _hits.clear()
        q = _hits[key]
        while q and q[0] < t - seconds:
            q.popleft()
        if len(q) >= most:
            raise Problem("Too many requests. Wait a minute and try again.", 429, "too_many_requests")
        q.append(t)


def _ids(c, workspace: str) -> list[str]:
    return [r[0] for r in c.execute("SELECT project_id FROM gd_projects WHERE workspace_id=?", (workspace,))]


def register(pid: str, workspace: str | None, classification: str, findings: list[dict], by: str | None = None) -> None:
    """Make a project belong to a workspace, or to nobody. The count and the row are one statement, so uploads at the same moment cannot pass the limit together."""
    row = (pid, workspace, classification, by, json.dumps(findings[:200]), now(), now())
    sql = "INSERT INTO gd_projects (project_id, workspace_id, classification, decided_by, findings, created_at, touched_at) SELECT ?,?,?,?,?,?,?"
    if not workspace:
        db.execute(sql, row)
    elif not db.query(sql + " WHERE (SELECT COUNT(*) FROM gd_projects WHERE workspace_id=?)<? RETURNING project_id", (*row, workspace, quotas()["projects"])):
        raise Problem(f"This workspace holds {quotas()['projects']} projects, the most it may. Delete one first.", 409, "quota")


def check_space(workspace: str, more: int = 0) -> None:
    if storage(workspace)["stored_bytes"] + more > quotas()["workspace_bytes"]:
        raise Problem(f"This workspace has used its {quotas()['workspace_bytes'] // 1024 // 1024} MB. Delete a project first.", 409, "quota")


# --- what is stored -----------------------------------------------------------------------------------------------

WHAT = {"source": "Source versions", "conversion": "Converted code", "suite": "Tests", "execution": "Runs", "parity": "Comparisons", "regression": "Comparisons", "document": "Documents"}


def storage(workspace: str) -> dict:
    """Measured from the rows. logical: what the versions hold in full. stored: what they take after sharing and compression."""
    with db._lock, closing(db.conn()) as c:
        c.executescript(MIGRATION)
        ids = _ids(c, workspace)
        logical, by, bodies = 0, defaultdict(int), 0
        sizes = {r[0]: (r[1], r[2]) for r in c.execute("SELECT sha256, raw_bytes, LENGTH(data) FROM gd_blobs WHERE scope=?", (workspace,))}
        used = set()
        marks = ",".join("?" * len(ids))
        for kind, body in c.execute(f"SELECT kind, body FROM pl_artifacts WHERE project_id IN ({marks})", ids):
            names = _count(body)
            plain = len(blobs._unzip(body).encode() if isinstance(body, bytes) else body.encode())
            bodies += len(body) if isinstance(body, bytes) else len(body.encode())
            full = plain + sum(sizes.get(s, (0, 0))[0] * n for s, n in names.items())
            logical, by[WHAT.get(kind, "Other")] = logical + full, by[WHAT.get(kind, "Other")] + full
            used |= names.keys()
        index = c.execute(f"SELECT COALESCE(SUM(LENGTH(body)+LENGTH(tokens)+LENGTH(COALESCE(embedding,''))),0) FROM ki_chunks WHERE project IN ({marks})", ids).fetchone()[0] \
            + c.execute(f"SELECT COALESCE(SUM(LENGTH(body)),0) FROM ki_state WHERE project IN ({marks})", ids).fetchone()[0]
    texts = sum(z for _, z in sizes.values())
    return {"projects": len(ids), "logical_bytes": logical, "stored_bytes": bodies + texts + index, "artifact_bytes": bodies + texts, "index_bytes": index,
            "saved_bytes": logical - bodies - texts, "saved_pct": round(100 * (1 - (bodies + texts) / logical), 1) if logical else None,
            "reclaimable_bytes": sum(z for s, (_, z) in sizes.items() if s not in used), "by_kind": dict(sorted(by.items(), key=lambda x: -x[1])), "quota": quotas(),
            "durable": durable()}


def _count(stored) -> dict[str, int]:
    n = defaultdict(int)

    def look(x):
        if isinstance(x, dict):
            if set(x) == {blobs.REF}:
                n[x[blobs.REF]] += 1
            for v in x.values():
                look(v)
        elif isinstance(x, list):
            for v in x:
                look(v)
    look(json.loads(blobs._unzip(stored) if isinstance(stored, bytes) else stored))
    return n


def durable() -> dict:
    """Whether what is stored here outlives a deploy. Only the operator can know, so they say so."""
    yes = bool(os.getenv("LG_DATA_DIR")) and os.getenv("LG_DATA_DURABLE", "0") == "1"
    return {"ok": yes, "text": "The operator set a folder that outlives a deploy." if yes else "On a hosted server, everything stored here is lost at the next deploy or restart. Set LG_DATA_DIR to a mounted disk and LG_DATA_DURABLE=1."}


# --- deleting -----------------------------------------------------------------------------------------------------

def delete_project(pid: str, workspace: str, actor: str) -> dict:
    """Close the project first, then remove it. A server that stops in between finishes with resume()."""
    from engine.pipeline import flow
    if not db.query("UPDATE gd_projects SET state='deleting' WHERE project_id=? AND workspace_id=? RETURNING project_id", (pid, workspace)):
        raise Problem("There is no such project.", 404, "not_found")
    accounts.audit(workspace, actor, "PROJECT_DELETE_ASKED", pid)
    if flow.cancel({"project_id": pid}):
        return {"project_id": pid, "state": "deleting", "message": "Its pipeline is stopping. The project is closed already and is removed when that has stopped."}
    return purge(pid, workspace)


def purge(pid: str, workspace: str) -> dict:
    from engine.pipeline import flow
    if flow.busy({"project_id": pid}):
        return {"project_id": pid, "state": "deleting", "message": "Waiting for its pipeline to stop."}
    with db._lock, closing(db.conn()) as c, c:
        c.executescript(MIGRATION)
        c.execute("BEGIN IMMEDIATE")
        n = c.execute("DELETE FROM pl_artifacts WHERE project_id=?", (pid,)).rowcount
        for table, col in (("pl_runs", "project_id"), ("pl_projects", "project_id"), ("ki_state", "project"), ("ki_chunks", "project"), ("ki_events", "project"), ("gd_model_requests", "project_id"), ("gd_projects", "project_id")):
            c.execute(f"DELETE FROM {table} WHERE {col}=?", (pid,))
        freed = blobs.sweep(c, workspace)
    accounts.audit(workspace, "system", "PROJECT_DELETED", pid, f"{n} artifacts")
    return {"project_id": pid, "state": "deleted", "artifacts": n, "freed_bytes": freed,
            "message": "Its source, code, tests, results, rules and search index are gone. The history keeps who did what and when, with file names, because it cannot be changed. Backups made before still hold the project until they are removed."}


def after_run(pid: str) -> None:
    """A project that was deleted while its pipeline ran goes now."""
    o = accounts.owner(pid)
    if o and o["state"] == "deleting":
        purge(pid, o["workspace_id"])


def cleanup(workspace: str | None = None, dry_run: bool = True) -> dict:
    """What is over its time: deletions cut off by a restart, projects past the workspace's retention, old sessions, folders of programs that were killed."""
    rows = db.query("SELECT p.project_id, p.workspace_id, p.state, p.touched_at, w.retention_days, n.name FROM gd_projects p JOIN gd_workspaces w ON w.id=p.workspace_id"
                    " LEFT JOIN pl_projects n ON n.project_id=p.project_id" + (" WHERE w.id=?" if workspace else ""), (workspace,) if workspace else ())
    old = lambda r: r["retention_days"] and r["touched_at"] < (datetime.now(timezone.utc) - timedelta(days=r["retention_days"])).isoformat(timespec="milliseconds")
    approved = {r["project_id"] for r in db.query("SELECT DISTINCT project_id FROM pl_artifacts WHERE kind='approval'")}
    due = [r for r in rows if r["state"] == "deleting" or (old(r) and r["project_id"] not in approved)]
    out = {"dry_run": dry_run, "projects": [{"project_id": r["project_id"], "name": r["name"], "why": "Its deletion was cut off." if r["state"] == "deleting" else f"Not used for {r['retention_days']} days."} for r in due],
           "kept": [{"project_id": r["project_id"], "name": r["name"], "why": "An engineer decided on it, so only a person may delete it."} for r in rows if r["state"] == "active" and old(r) and r["project_id"] in approved],
           "temp_folders": 0}
    if not workspace:
        for d in Path(tempfile.gettempdir()).iterdir():
            try:
                if d.name.startswith(TEMP) and not d.is_symlink() and d.is_dir() and d.stat().st_mtime < time.time() - 86_400 and d.stat().st_uid in (os.geteuid(), 0):
                    out["temp_folders"] += 1
                    if not dry_run:
                        shutil.rmtree(d, ignore_errors=True)
            except OSError:
                continue
    if not dry_run:
        db.execute("DELETE FROM gd_sessions WHERE expires_at<?", (now(),))
        for r in due:
            db.execute("UPDATE gd_projects SET state='deleting' WHERE project_id=?", (r["project_id"],))
            purge(r["project_id"], r["workspace_id"])
    return out


def start_cleaning(every: int = 3600) -> None:
    """Once now, which also finishes what a restart cut off, then every hour."""
    def loop():
        while True:
            try:
                cleanup(dry_run=False)
            except Exception as e:
                print(f"cleanup failed: {type(e).__name__}")
            time.sleep(every)
    threading.Thread(target=loop, daemon=True).start()


# --- backup -------------------------------------------------------------------------------------------------------

def backup(target: Path) -> dict:
    """A consistent copy of the database while the server runs. It holds private code: keep it encrypted and closed to others."""
    target = Path(target)
    if target.exists():
        raise ValueError(f"{target} exists already.")
    os.close(os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    with closing(sqlite3.connect(target)) as to, closing(db.conn()) as c:
        c.backup(to)
        ok = to.execute("PRAGMA integrity_check").fetchone()[0]
    return {"file": str(target), "bytes": target.stat().st_size, "integrity": ok}


if __name__ == "__main__":
    import sys
    if len(sys.argv) != 3 or sys.argv[1] != "backup":
        sys.exit("python -m engine.guard.lifecycle backup FILE")
    print(json.dumps(backup(Path(sys.argv[2]))))
