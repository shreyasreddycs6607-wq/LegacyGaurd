"""Decides, for every request to a model, whether it may leave this server and what is masked first.

engine/gemini_client.py calls gate() before the cache and before any client, so no feature can go around it.

LG_PRIVACY_MODE
  public_demo       (default) open-source or made-up code may go to the configured provider. A private project may not.
  enterprise_cloud  also unknown and confidential code, but only through the provider the operator approved
                    (LG_APPROVED_PROVIDER=vertex, the client's own Google Cloud project). Restricted code never.
  private           only a model on this machine or a private network (LG_BACKEND=ollama). Nothing goes anywhere else.
A workspace can be stricter than the server ("local only"), never looser.
"""
import json
import os
from contextvars import ContextVar
from datetime import datetime, timezone

from engine import db
from engine.guard import detect

MODES = ("public_demo", "enterprise_cloud", "private")
ABOUT = {"public_demo": "Only open-source or made-up code goes to the AI model. A private project stays here until someone allowed to decide says that it is public.",
         "enterprise_cloud": "Private code may go to the provider that the operator approved, with secrets and personal data masked. Restricted code stays here.",
         "private": "Only a model on this machine or a private network is used. Nothing goes to a cloud service."}
# Who asks, set for each web request (api/guard.py) and carried into background threads by carry().
SCOPE: ContextVar[dict] = ContextVar("lg_scope", default={})


def carry(fn):
    """fn for a new thread, with the scope of the caller. Plain threads would start without one."""
    scope = SCOPE.get()

    def run(*args, **kwargs):
        SCOPE.set(scope)
        return fn(*args, **kwargs)
    return run


def mode() -> str:
    """An unknown name is a mistake in the settings: the strictest mode then counts."""
    m = os.getenv("LG_PRIVACY_MODE", "public_demo").strip().lower() or "public_demo"
    return m if m in MODES else "private"


def approved(destination: str) -> bool:
    return destination == os.getenv("LG_APPROVED_PROVIDER", "").strip().lower() == "vertex"


def _project(pid: str | None) -> dict | None:
    rows = db.query("SELECT p.*, w.model_policy FROM gd_projects p LEFT JOIN gd_workspaces w ON w.id=p.workspace_id WHERE project_id=?", (pid,)) if pid else []
    return rows[0] if rows else None


def decide(destination: str, project: dict | None) -> tuple[bool, str]:
    """(may it be sent, why). destination: local, vertex, gemini or openai."""
    if destination == "local":
        return True, "The model runs on this machine or its private network."
    if mode() == "private":
        return False, "This server works in private mode: only a local model may read code (LG_BACKEND=ollama)."
    if not project:
        return True, "Not part of a private project."
    kind = project["classification"]
    if project["workspace_id"] and project["model_policy"] == "local":
        return False, "This workspace allows a local model only."
    if kind == "public":
        return True, "Marked as open source or made up" + (f" by {project['decided_by']}." if project["decided_by"] else ".")
    if mode() == "enterprise_cloud" and approved(destination) and kind in ("unknown", "confidential"):
        return True, "Sent to the approved provider."
    if not project["workspace_id"] and kind == "unknown":
        return True, "Brought without an account, after the notice that the AI model reads it."
    return False, (f"This project is {'private' if kind == 'unknown' else kind}, so its code stays here. "
                   "If it is open source or made up, someone who may decide that can say so under Privacy.")


class Blocked(Exception):
    pass


def gate(task: str, prompt: str, destination: str, provider: str, model: str) -> tuple[str, dict[str, str], bool]:
    """(the prompt to send, placeholder -> value, may the answer be kept in the shared cache). Blocked when it may not go out."""
    scope = SCOPE.get()
    pid = scope.get("project_id")
    project = _project(pid)
    if project and project["state"] != "active":
        raise Blocked("This project was deleted.")
    ok, why = decide(destination, project)
    text, values = (prompt, {}) if destination == "local" or not ok else detect.mask(prompt)
    counts = {}
    for p in values:
        c = p[1:].rsplit("_", 1)[0]
        counts[c] = counts.get(c, 0) + 1
    if project or values or not ok:  # an ordinary request about the public sample is in gemini_calls already
        db.execute("INSERT INTO gd_model_requests (at, workspace_id, project_id, task, provider, model, mode, classification, decision, masked, characters) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                   (datetime.now(timezone.utc).isoformat(timespec="seconds"), project and project["workspace_id"], pid, task, provider, model, mode(),
                    project["classification"] if project else "public", "sent" if ok else "blocked", json.dumps(counts), len(text) if ok else 0))
    if not ok:
        raise Blocked(why)
    return text, values, not project or (project["classification"] == "public" and not project["workspace_id"])
