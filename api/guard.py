"""Who is asking, for every request: session, project access, roles, size limits and security headers; and the routes of
the Privacy screen (docs/security-architecture.md).

Guard runs before any route, so a new route under /api/projects/{id} is covered without having to think of it.
"""
import json
import os
import re
from http.cookies import CookieError, SimpleCookie
from urllib.parse import urlsplit

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from engine import db, gemini_client
from engine.guard import accounts, detect, ingest, lifecycle, policy
from engine.guard.accounts import APPROVE, AUDIT, CLASSIFY, CONVERT, EXPORT, MANAGE, READ, REVIEW, RUN, WRITE
from engine.pipeline import execute, store
from engine.pipeline.store import Problem

COOKIE = "lg_session"
MAX_BODY = ingest.limits()["upload_bytes"] + 1024 * 1024  # an upload of the allowed size and the form around it
DEV = ("http://localhost:5173", "http://127.0.0.1:5173")
PROJECT = re.compile(r"^/api/projects/([^/]+)(/.*)?$")
JOB = re.compile(r"^/api/translate/([^/]+)(/.*)?$")
NAMED = ("actor", "reviewer_id")  # who did it, as the page says; for a signed-in user the server says it
HEADERS = {"x-content-type-options": "nosniff", "x-frame-options": "DENY", "referrer-policy": "same-origin", "cross-origin-opener-policy": "same-origin",
           "permissions-policy": "camera=(), microphone=(), geolocation=()",
           "content-security-policy": "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' data: https://fonts.gstatic.com; "
                                      "img-src 'self' data: blob:; connect-src 'self' https:; worker-src 'self' blob:; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"}
# The first line that fits says which right a request to a project needs. What is not listed needs the right to change things.
RIGHTS = [
    ("GET", r"/export|/documentation/download", EXPORT), ("GET", r"/audit|/feedback", READ), ("GET", r".*", READ),
    ("POST", r"/knowledge/(search|ask)|/diagnose", READ), ("DELETE", r"", MANAGE), ("POST", r"/privacy", CLASSIFY),
    ("POST", r"/approval", APPROVE), ("POST", r"/conversions/\d+/decision|/business-rules/[^/]+/review|/rules(/[^/]+/review)?|/policies(/decide)?|/feedback|/knowledge/ingest", REVIEW),
    ("PATCH", r"/business-rules/[^/]+", REVIEW), ("POST", r"/convert|/regenerate|/business-rules/extract", CONVERT),
    ("POST", r"/pipeline/(start|cancel)|/tests(/generate)?|/execute/\w+|/parity/run|/regression|/documentation/generate|/analyze|/knowledge/index", RUN),
]


def right(method: str, rest: str) -> str:
    return next((r for m, p, r in RIGHTS if m == method and re.fullmatch(p, rest)), WRITE)


class _TooLarge(Exception):
    pass


class Guard:
    """Plain ASGI, so that what it notes about the caller reaches the routes and the threads they start."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}
        method, path, started = scope["method"], scope["path"], False

        async def out(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                have = {k.lower() for k, _ in message["headers"]}
                message["headers"] = [*message["headers"], *((k.encode(), v.encode()) for k, v in HEADERS.items()
                                                                  if k.encode() not in have and not (path == "/docs" and k.startswith("content-s")))]  # its page loads from a CDN
                if path.startswith("/api/") and b"cache-control" not in have:
                    message["headers"].append((b"cache-control", b"no-store"))
            await send(message)

        async def refuse(status, code, text):
            await JSONResponse({"error": code, "message": text}, status)(scope, receive, out)
        if not path.startswith("/api/"):
            return await self.app(scope, receive, out)
        try:
            if int(headers.get("content-length") or 0) > MAX_BODY:
                return await refuse(413, "too_large", f"A request holds at most {MAX_BODY // 1024 // 1024} MB.")
        except ValueError:
            return await refuse(400, "invalid_input", "The length of the request is not a number.")
        token = _token(headers.get("cookie", ""))
        user = accounts.who(token)
        if user and method not in ("GET", "HEAD", "OPTIONS") and (origin := headers.get("origin")) and origin not in DEV and urlsplit(origin).netloc != headers.get("host"):
            return await refuse(403, "forbidden", "This request came from another site.")
        about, m = {"user": user}, PROJECT.match(path)
        if m and m[1] not in ("upload",):
            pid, need = m[1], right(method, m[2] or "")
            own = accounts.owner(pid)
            if own and not accounts.visible(pid, user):
                return await refuse(404, "not_found", f"There is no project {pid[:40]}.")
            if own and own["workspace_id"]:
                if not accounts.may(user, need):
                    accounts.audit(own["workspace_id"], user["login"], "REFUSED", f"{method} {pid}{m[2] or ''}", f"needs the right to {need}")
                    return await refuse(403, "forbidden", f"Your role ({accounts.ROLE_NAMES[user['role']]}) does not allow this.")
                if need not in (READ,):
                    accounts.touch(pid)
                if need == EXPORT:
                    accounts.audit(own["workspace_id"], user["login"], "DOWNLOADED", f"{pid}{m[2]}")
            about["project_id"] = pid
        elif m := JOB.match(path):
            from engine import translate
            job = translate.JOBS.get(m[1])
            if job and job.get("_workspace") and job["_workspace"] != (user or {}).get("workspace_id"):
                return await refuse(404, "not_found", "That translation is not on this server any more. Start it again.")
        mark, size = policy.SCOPE.set(about), 0
        rename = user and "project_id" in about and accounts.owner(about["project_id"]) and headers.get("content-type", "").startswith("application/json")

        async def bounded():
            nonlocal size
            message = await receive()
            size += len(message.get("body", b""))
            if size > MAX_BODY:
                raise _TooLarge
            return message

        async def answer(message):  # a route turns the failed read into an answer of its own; ours says what was wrong
            if size <= MAX_BODY or started:
                await out(message)
        try:
            if rename:
                body, more = b"", True
                while more:
                    message = await bounded()
                    if message["type"] == "http.disconnect":
                        return
                    body, more = body + message.get("body", b""), message.get("more_body", False)
                body = _signed(body, user["login"])
                scope = {**scope, "headers": [(k, v) for k, v in scope["headers"] if k.lower() != b"content-length"] + [(b"content-length", str(len(body)).encode())]}
                given = False

                async def again():
                    nonlocal given
                    if given:
                        return await receive()
                    given = True
                    return {"type": "http.request", "body": body, "more_body": False}
                await self.app(scope, again, answer)
            else:
                await self.app(scope, bounded, answer)
        except _TooLarge:
            pass
        finally:
            policy.SCOPE.reset(mark)
        if size > MAX_BODY and not started:
            await refuse(413, "too_large", f"A request holds at most {MAX_BODY // 1024 // 1024} MB.")


def _signed(body: bytes, login: str) -> bytes:
    """The request with the signed-in user as the person who acts, whatever name the page sent."""
    try:
        data = json.loads(body or b"{}")
    except ValueError:
        return body
    if not isinstance(data, dict):
        return body
    return json.dumps({k: login if k in NAMED else v for k, v in data.items()}).encode()


def _token(cookie: str) -> str | None:
    try:
        c = SimpleCookie(cookie).get(COOKIE)
        return c.value if c else None
    except CookieError:
        return None


def caller() -> dict | None:
    return policy.SCOPE.get().get("user")


# --- routes -------------------------------------------------------------------------------------------------------

router = APIRouter(tags=["Privacy"])
OFF = "Accounts are off on this server. Start it with LG_ACCOUNTS=1 for private workspaces."


def _on() -> None:
    if not accounts.on():
        raise Problem(OFF, 404, "accounts_off")


def _me(user: dict | None) -> dict | None:
    return user and {k: user[k] for k in ("login", "role", "workspace")} | {"role_name": accounts.ROLE_NAMES[user["role"]], "rights": sorted(accounts.ROLES[user["role"]])}


def _where(r: Request) -> str:
    return r.client.host if r.client else "?"


@router.get("/api/ready")
def ready():
    """What works on this server. It names no secret and no path."""
    db.query("SELECT 1")
    own = execute.anylang.own_code()
    return {"core": True, "accounts": accounts.on(), "durable_storage": lifecycle.durable(), "isolation": {k: execute.isolation()[k] for k in ("level", "safe")},
            "uploaded_code": {"runs": own, "text": "Uploaded programs run in the isolation shown." if own else execute.NO_WORKER},
            "worker": {"configured": False, "text": "There is no separate worker for uploaded code. Programs run on this server or not at all."},
            "model": {"provider": gemini_client.provider(), "destination": gemini_client.destination(), "ready": gemini_client.backend_problem() is None}}


@router.get("/api/privacy")
def privacy():
    """The rules in force and the last requests to a model that the caller may know about."""
    user = caller()
    ws = user["workspace_id"] if user else None
    rows = db.query("SELECT at, project_id, task, provider, model, mode, classification, decision, masked, characters FROM gd_model_requests WHERE workspace_id IS ? ORDER BY id DESC LIMIT 50", (ws,))
    return {"mode": policy.mode(), "modes": policy.ABOUT, "destination": gemini_client.destination(), "provider": gemini_client.provider(), "limits": ingest.limits(), "accounts": accounts.on(), "me": _me(user),
            "workspace_policy": user and user["model_policy"], "requests": [{**r, "masked": json.loads(r["masked"])} for r in rows],
            "note": "Masking finds fixed patterns. It can miss a secret that looks like ordinary text, so do not bring code here that must not leave your company unless the mode is private."}


@router.post("/api/privacy/check")
def privacy_check(body: dict, request: Request):
    """What would be found and masked in a text. The text is not stored and goes nowhere."""
    lifecycle.slow_down("check:" + _where(request), 30)
    text = body.get("text")
    if not isinstance(text, str) or not text.strip() or len(text) > 200_000:
        raise Problem("Send up to 200,000 characters of text.")
    found = detect.classify({"text": text})
    return {**found, "sent_as": detect.mask(text)[0]}


@router.post("/api/workspace")
def new_workspace(body: dict, request: Request):
    _on()
    lifecycle.slow_down("new:" + _where(request), 5, 3600)
    accounts.create_workspace(body.get("name"), body.get("login"), body.get("password"))
    return _enter(body, request)


@router.post("/api/session")
def sign_in(body: dict, request: Request):
    _on()
    lifecycle.slow_down("in:" + str(body.get("login"))[:80].lower(), 10)
    lifecycle.slow_down("from:" + _where(request), 60)
    return _enter(body, request)


def _enter(body: dict, request: Request) -> JSONResponse:
    token = accounts.sign_in(body.get("login"), body.get("password"))
    r = JSONResponse({"me": _me(accounts.who(token))})
    https = request.url.scheme == "https" or request.headers.get("x-forwarded-proto", "").split(",")[0].strip() == "https"
    r.set_cookie(COOKIE, token, max_age=accounts.HOURS * 3600, httponly=True, samesite="strict", secure=https, path="/")
    return r


@router.delete("/api/session")
def sign_out(request: Request):
    accounts.sign_out(request.cookies.get(COOKIE))
    r = JSONResponse({"me": None})
    r.delete_cookie(COOKIE, path="/")
    return r


@router.get("/api/workspace")
def workspace():
    _on()
    user = accounts.need(caller(), READ)
    manage, audit = accounts.may(user, MANAGE), accounts.may(user, AUDIT)
    rows = db.query("SELECT g.project_id, p.name, g.classification, g.decided_by, g.state, g.created_at, g.touched_at, g.findings FROM gd_projects g LEFT JOIN pl_projects p ON p.project_id=g.project_id"
                    " WHERE g.workspace_id=? ORDER BY g.rowid DESC", (user["workspace_id"],))
    return {"me": _me(user), "policy": user["model_policy"], "retention_days": user["retention_days"], "roles": accounts.ROLE_NAMES,
            "projects": [{**r, "findings": len(json.loads(r["findings"]))} for r in rows], "storage": lifecycle.storage(user["workspace_id"]),
            "members": accounts.members(user["workspace_id"]) if manage else None, "cleanup": lifecycle.cleanup(user["workspace_id"]) if manage else None,
            "history": db.query("SELECT at, actor, action, resource, result FROM gd_audit WHERE workspace_id=? ORDER BY seq DESC LIMIT 100", (user["workspace_id"],)) if audit else None}


@router.patch("/api/workspace")
def change_workspace(body: dict):
    _on()
    user = accounts.need(caller(), MANAGE)
    model, days = body.get("policy", user["model_policy"]), body.get("retention_days", user["retention_days"])
    if model not in ("server", "local"):
        raise Problem("policy is server or local.")
    if days is not None and (not isinstance(days, int) or isinstance(days, bool) or not 1 <= days <= 3650):
        raise Problem("retention_days is 1 to 3650, or null to keep projects.")
    db.execute("UPDATE gd_workspaces SET model_policy=?, retention_days=? WHERE id=?", (model, days, user["workspace_id"]))
    accounts.audit(user["workspace_id"], user["login"], "POLICY_CHANGED", f"model {model}, keep {days or 'without end'}")
    return {"policy": model, "retention_days": days}


@router.post("/api/workspace/cleanup")
def run_cleanup():
    _on()
    user = accounts.need(caller(), MANAGE)
    accounts.audit(user["workspace_id"], user["login"], "CLEANUP_STARTED")
    return lifecycle.cleanup(user["workspace_id"], dry_run=False)


@router.post("/api/workspace/members")
def add_member(body: dict):
    _on()
    return accounts.add_member(accounts.need(caller(), MANAGE), body.get("login"), body.get("password"), body.get("role"))


@router.patch("/api/workspace/members/{uid}")
def change_member(uid: str, body: dict):
    _on()
    user = accounts.need(caller(), MANAGE)
    accounts.change_member(user, uid, body.get("role"), body.get("active"))
    return {"members": accounts.members(user["workspace_id"])}


# --- one project --------------------------------------------------------------------------------------------------

@router.post("/api/projects/upload")
async def upload(request: Request):
    """Files or ZIP archives. Each COBOL program becomes a project with the copybooks that came along."""
    from fastapi.concurrency import run_in_threadpool

    from api import pipeline
    user = caller()
    if accounts.on():
        accounts.need(user, WRITE)
    elif not execute.anylang.own_code():
        raise Problem(pipeline.OWN_CODE_OFF)
    lifecycle.slow_down("upload:" + (user["workspace_id"] if user else _where(request)), 20)
    async with request.form(max_files=ingest.limits()["files"], max_fields=10) as form:
        sent = [(f.filename or "", f.file) for f in form.getlist("files") if hasattr(f, "file")]
        public = form.get("public") == "yes"
        if not sent:
            raise Problem("Attach the files in the form field files.")
        return await run_in_threadpool(_projects, sent, public, user)


def _projects(sent, public: bool, user: dict | None) -> dict:
    from api import pipeline
    files = ingest.take(sent)
    programs = [f for f in files if f["kind"] == "source"]
    if not programs:
        raise Problem("There is no COBOL program (.cbl or .cob) in the upload.")
    if len(programs) > 10:
        raise Problem("At most 10 programs at a time.")
    if user:
        lifecycle.check_space(user["workspace_id"], sum(f["bytes"] for f in files))
    books = {f["file_name"]: f["content"] for f in files if f["kind"] == "copybook"}
    made, refused = [], []
    for f in programs:
        try:
            p = pipeline.create_project({"source": f["content"], "file_name": f["file_name"], "copybooks": books, "actor": user["login"] if user else "not given", "public": public})
        except Problem as e:
            refused.append({"file_name": f["path"], "reason": str(e)})
            continue
        store.add(p["project_id"], "manifest", {"source_revision": p["source_revision"], "files": [{k: x[k] for k in ("path", "kind", "bytes", "sha256")} for x in (f, *(x for x in files if x["kind"] == "copybook"))]})
        made.append({"project_id": p["project_id"], "name": p["name"], "kind": p["kind"], "missing": p["analysis"]["unresolved"]})
    if not made:
        raise Problem(" ".join(f"{r['file_name']}: {r['reason']}" for r in refused))
    return {"projects": made, "refused": refused, "not_used": [f["path"] for f in files if f["kind"] not in ("source", "copybook")]}


@router.get("/api/projects/{pid}/privacy")
def project_privacy(pid: str):
    p, o, user = store.project(pid), accounts.owner(pid), caller()
    ok, why = policy.decide(gemini_client.destination(), policy._project(pid))
    return {"classification": o["classification"] if o else "public", "decided_by": o and o["decided_by"], "private": bool(o and o["workspace_id"]), "findings": json.loads(o["findings"]) if o else [],
            "model_allowed": ok, "why": why, "destination": gemini_client.destination(), "mode": policy.mode(), "classes": detect.CLASSES, "source_revision": p["source_revision"],
            "may_decide": bool(o) and (not o["workspace_id"] or accounts.may(user, CLASSIFY)), "may_delete": bool(o and o["workspace_id"]) and accounts.may(user, MANAGE)}


@router.post("/api/projects/{pid}/privacy")
def classify(pid: str, body: dict):
    """An engineer or an administrator corrects how sensitive the project is."""
    store.project(pid)
    o, user, kind = accounts.owner(pid), caller(), body.get("classification")
    if not o:
        raise Problem("This project holds published sample code only. There is nothing to decide.")
    if kind not in detect.CLASSES:
        raise Problem(f"Choose one of: {', '.join(detect.CLASSES)}.")
    by = user["login"] if user else str(body.get("actor") or "").strip()[:80]
    if not by:
        raise Problem("Say who decides this.")
    if kind == "public" and body.get("confirm") is not True:
        raise Problem("Confirm that this code is open source or made up, and that nobody's secrets or data are in it.")
    db.execute("UPDATE gd_projects SET classification=?, decided_by=? WHERE project_id=?", (kind, by, pid))
    store.emit(pid, "PRIVACY_CLASSIFIED", "project", pid, None, by, before=o["classification"], after=kind, identity="stated, not signed in")
    if o["workspace_id"]:
        accounts.audit(o["workspace_id"], by, "CLASSIFIED", pid, f"{o['classification']} to {kind}")
    return project_privacy(pid)


@router.delete("/api/projects/{pid}")
def delete_project(pid: str, confirm: str = ""):
    user, p = accounts.need(caller(), MANAGE), store.project(pid)
    if confirm != p["name"]:
        raise Problem("Type the name of the project to delete it.")
    return lifecycle.delete_project(pid, user["workspace_id"], user["login"])


def start() -> None:
    if accounts.on() and os.getenv("LG_CLEANUP", "1") == "1":
        lifecycle.start_cleaning()
