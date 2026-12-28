"""Workspaces, users, roles and who a project belongs to. Off unless LG_ACCOUNTS=1.

A project without an owner is open to everyone who can open this server, as before. A project of a workspace exists only
for its members: to anyone else it answers as if it were not there. Passwords are kept as scrypt hashes and session
tokens as SHA-256, both from Python's standard library.
"""
import base64
import hashlib
import hmac
import os
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from engine import db
from engine.pipeline.store import Problem, now

READ, WRITE, RUN, CONVERT, REVIEW, APPROVE, EXPORT, AUDIT, CLASSIFY, MANAGE = "read", "write", "run", "convert", "review", "approve", "export", "audit", "classify", "manage"
ROLES = {
    "admin": {READ, WRITE, RUN, CONVERT, REVIEW, APPROVE, EXPORT, AUDIT, CLASSIFY, MANAGE},
    "engineer": {READ, WRITE, RUN, CONVERT, REVIEW, APPROVE, EXPORT, CLASSIFY},
    "developer": {READ, WRITE, RUN, CONVERT, EXPORT},
    "qa": {READ, RUN, EXPORT},
    "analyst": {READ, EXPORT},
    "auditor": {READ, AUDIT, EXPORT},
}
ROLE_NAMES = {"admin": "Administrator", "engineer": "Mainframe engineer", "developer": "Modernization developer", "qa": "QA engineer", "analyst": "Business analyst", "auditor": "Auditor"}
HOURS = 12
LOGIN = re.compile(r"[a-z0-9][a-z0-9._@+-]{2,79}")
_N, _R, _P = 2 ** 14, 8, 5  # OWASP's scrypt setting for 16 MB


def on() -> bool:
    return os.getenv("LG_ACCOUNTS", "0") == "1"


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    h = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, maxmem=64 * 1024 * 1024)
    return "scrypt$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(h).decode()


def _same(password: str, stored: str) -> bool:
    return hmac.compare_digest(hash_password(password, base64.b64decode(stored.split("$")[1])), stored)


_NOBODY = None


def _check(login, password, role: str = "admin") -> str:
    login = str(login or "").strip().lower()
    if not LOGIN.fullmatch(login):
        raise Problem("Choose a sign-in name of 3 to 80 letters, digits, dots or dashes, or an email address.")
    if not isinstance(password, str) or not 12 <= len(password) <= 200:
        raise Problem("A password has 12 to 200 characters.")
    if role not in ROLES:
        raise Problem(f"Choose a role: {', '.join(ROLES)}.")
    return login


def audit(workspace: str | None, actor: str, action: str, resource: str = "", result: str = "done") -> None:
    """What happened and to what, never the content."""
    db.execute("INSERT INTO gd_audit (at, workspace_id, actor, action, resource, result) VALUES (?,?,?,?,?,?)", (now(), workspace, actor, action, resource[:120], result))


def _add(workspace: str, login: str, password: str, role: str) -> dict:
    uid = "U-" + uuid.uuid4().hex[:12]
    if not db.query("INSERT INTO gd_users VALUES (?,?,?,?,?,1,?) ON CONFLICT(login) DO NOTHING RETURNING id", (uid, workspace, login, hash_password(password), role, now())):
        raise Problem("That sign-in name is taken.", 409)
    return {"user_id": uid, "login": login, "role": role}


def create_workspace(name, login, password) -> dict:
    login = _check(login, password)
    if not isinstance(name, str) or not name.strip() or len(name) > 80:
        raise Problem("Give the workspace a name of up to 80 characters.")
    wid = "W-" + uuid.uuid4().hex[:12]
    u = _add(wid, login, password, "admin")
    db.execute("INSERT INTO gd_workspaces (id, name, created_at) VALUES (?,?,?)", (wid, name.strip(), now()))
    audit(wid, login, "WORKSPACE_CREATED", wid)
    return {**u, "workspace_id": wid}


def sign_in(login, password) -> str:
    """A new session token. The answer is the same for an unknown name and a wrong password."""
    global _NOBODY
    login = str(login or "").strip().lower()[:80]
    rows = db.query("SELECT * FROM gd_users WHERE login=?", (login,))
    _NOBODY = _NOBODY or hash_password(secrets.token_hex(8))
    good = _same(str(password or "")[:200], rows[0]["password"] if rows else _NOBODY)  # the same work either way
    if not rows or not good or not rows[0]["active"]:
        if rows:
            audit(rows[0]["workspace_id"], login, "SIGN_IN", result="refused")
        raise Problem("The sign-in name or the password is wrong.", 401, "unauthorized")
    token = secrets.token_urlsafe(32)
    db.execute("DELETE FROM gd_sessions WHERE expires_at<?", (now(),))
    db.execute("INSERT INTO gd_sessions VALUES (?,?,?)", (_sha(token), rows[0]["id"], (datetime.now(timezone.utc) + timedelta(hours=HOURS)).isoformat(timespec="milliseconds")))
    audit(rows[0]["workspace_id"], login, "SIGN_IN")
    return token


def _sha(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def who(token: str | None) -> dict | None:
    """The signed-in user, read from the database each time, so a change of role or a removal counts at once."""
    if not token or not on():
        return None
    rows = db.query("SELECT u.id AS user_id, u.login, u.role, u.workspace_id, w.name AS workspace, w.model_policy, w.retention_days FROM gd_sessions s JOIN gd_users u ON u.id=s.user_id"
                    " JOIN gd_workspaces w ON w.id=u.workspace_id WHERE s.token_sha256=? AND s.expires_at>? AND u.active=1", (_sha(token), now()))
    return rows[0] if rows else None


def sign_out(token: str | None) -> None:
    if token:
        db.execute("DELETE FROM gd_sessions WHERE token_sha256=?", (_sha(token),))


def may(user: dict | None, what: str) -> bool:
    return bool(user) and what in ROLES[user["role"]]


def need(user: dict | None, what: str) -> dict:
    if not user:
        raise Problem("Sign in first.", 401, "unauthorized")
    if not may(user, what):
        raise Problem(f"Your role ({ROLE_NAMES[user['role']]}) does not allow this.", 403, "forbidden")
    return user


# --- members ------------------------------------------------------------------------------------------------------

def members(workspace: str) -> list[dict]:
    return [{**r, "active": bool(r["active"])} for r in db.query("SELECT id AS user_id, login, role, active, created_at FROM gd_users WHERE workspace_id=? ORDER BY rowid", (workspace,))]


def add_member(user: dict, login, password, role) -> dict:
    out = _add(user["workspace_id"], _check(login, password, role), password, role)
    audit(user["workspace_id"], user["login"], "MEMBER_ADDED", f"{out['login']} as {role}")
    return out


def change_member(user: dict, uid: str, role: str | None, active: bool | None) -> None:
    rows = [m for m in members(user["workspace_id"]) if m["user_id"] == uid]
    if not rows:
        raise Problem("There is no such member.", 404, "not_found")
    m = rows[0]
    role, active = role or m["role"], m["active"] if active is None else active
    if role not in ROLES or not isinstance(active, bool):
        raise Problem(f"Choose a role: {', '.join(ROLES)}.")
    # One statement, so that two administrators cannot remove each other at the same moment
    if not db.query("UPDATE gd_users SET role=?, active=? WHERE id=? AND (?='admin' AND ? OR EXISTS (SELECT 1 FROM gd_users WHERE workspace_id=? AND role='admin' AND active=1 AND id<>?)) RETURNING id",
                    (role, int(active), uid, role, int(active), user["workspace_id"], uid)):
        raise Problem("A workspace needs at least one administrator.", 409)
    if not active or role != m["role"]:
        db.execute("DELETE FROM gd_sessions WHERE user_id=?", (uid,))
    audit(user["workspace_id"], user["login"], "MEMBER_CHANGED", f"{m['login']}: {role}{'' if active else ', removed'}")


# --- projects -----------------------------------------------------------------------------------------------------

def owner(pid: str) -> dict | None:
    rows = db.query("SELECT * FROM gd_projects WHERE project_id=?", (pid,))
    return rows[0] if rows else None


def visible(pid: str, user: dict | None) -> bool:
    o = owner(pid)
    return not o or o["state"] == "active" and (not o["workspace_id"] or bool(user) and o["workspace_id"] == user["workspace_id"])


def hidden_projects(user: dict | None) -> set[str]:
    mine = user["workspace_id"] if user else ""
    return {r["project_id"] for r in db.query("SELECT project_id FROM gd_projects WHERE state<>'active' OR (workspace_id IS NOT NULL AND workspace_id<>?)", (mine,))}


def touch(pid: str) -> None:
    db.execute("UPDATE gd_projects SET touched_at=? WHERE project_id=?", (now(), pid))
