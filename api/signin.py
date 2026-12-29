"""Sign-in, the gate in front of the API, and the activity log. New routes only; no other contract changes."""
import json
import logging
import re
from datetime import datetime, timezone

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from starlette.concurrency import run_in_threadpool

from engine import accounts, activity

router = APIRouter(prefix="/api", tags=["Sign-in"])
COOKIE = "lg_session"
OPEN = {("GET", "/api/health"), ("GET", "/api/session"), ("POST", "/api/session"), ("DELETE", "/api/session"), ("POST", "/api/accounts")}
KNOWLEDGE = re.compile(r"/api/(projects/[^/]+/(analyze|business-rules|knowledge|policies|feedback)\b|samples/)")
log = logging.getLogger("legacyguard")


def _refuse(status: int, message: str, code: str = "sign_in"):
    return JSONResponse(status_code=status, content={"error": code, "message": message})


def _stamp(path: str, body: dict, who: str) -> dict:
    """The name on a decision is the signed-in person's, whatever the request says."""
    if KNOWLEDGE.match(path):  # these refuse fields they do not know
        return {**body, "reviewer_id": who} if "reviewer_id" in body or path.endswith(("/analyze", "/load")) else body
    return {**body, "actor": who} if path.startswith("/api/projects") else body


class Gate:
    """Lets signed-in people through, puts their ID on what they send, and writes every action to the log."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        path, method = scope.get("path", ""), scope.get("method", "")
        if scope["type"] != "http" or not path.startswith("/api/") or method == "OPTIONS" or (method, path) in OPEN or not accounts.on():
            return await self.app(scope, receive, send)
        request = Request(scope, receive)
        who = await run_in_threadpool(accounts.who, request.cookies.get(COOKIE))
        if not who:
            return await _refuse(401, "Sign in first.")(scope, receive, send)
        told = activity.words(method, path)
        if told and method == "GET" and told[0].startswith("Downloaded") and path.endswith(("/report", "/portfolio")) and request.query_params.get("format", "json") == "json":
            told = None  # the screen itself, not a download
        if not told:
            return await self.app(scope, receive, send)

        started, body, fields = datetime.now(timezone.utc), await request.body(), dict(request.query_params)
        try:
            sent = json.loads(body) if body else None
        except ValueError:
            sent = None
        if isinstance(sent, dict):
            fields, body = {**fields, **sent}, json.dumps(_stamp(path, sent, who)).encode()
            scope = {**scope, "headers": [(k, v) for k, v in scope["headers"] if k != b"content-length"] + [(b"content-length", str(len(body)).encode())]}
        elif m := re.search(rb'name="file"; filename="([^"\r\n]{1,100})"', body[:5000]):
            fields["file_name"] = m[1].decode("utf8", "replace")
        given, status, answer = False, 500, b""

        async def replay():
            nonlocal given
            if not given:
                given = True
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()

        async def watch(message):
            nonlocal status, answer
            if message["type"] == "http.response.start":
                status = message["status"]
            elif len(answer) < 2_000_000 and (status >= 400 or path in ("/api/projects", "/api/modules")):
                answer += message.get("body", b"")
            await send(message)

        try:
            await self.app(scope, replay, watch)
        finally:
            try:
                await run_in_threadpool(_write, who, told, fields, status, answer, started)
            except Exception:  # the action is done; a full disk must not turn it into an error
                log.exception("The activity log could not be written")


def _write(who, told, fields, status, answer, started):
    try:
        got = json.loads(answer) if answer else {}
    except ValueError:
        got = {}
    got = got if isinstance(got, dict) else {}
    action, parts = told
    parts = {**parts, **({"p": got["project_id"]} if "project_id" in got else {"m": got["module_id"]} if "module_id" in got else {})}
    message = str(got.get("message") or got.get("detail") or f"error {status}")
    activity.add(who, action, activity.place(parts), activity.detail(parts, fields), "Done" if status < 400 else f"Not done: {' '.join(message.split())[:300]}", started)


# --- routes ---------------------------------------------------------------------------------------------------------

@router.get("/session")
def session(request: Request):
    if accounts.on():
        accounts.seed()
    return {"login": accounts.on(), "id": accounts.who(request.cookies.get(COOKIE)) if accounts.on() else None}


@router.post("/session")
def start(body: dict, request: Request):
    try:
        rid, token = accounts.sign_in(body.get("id"), body.get("password"))
    except accounts.Refused as e:
        activity.add(accounts.known(body.get("id")) or "Unknown ID", "Tried to sign in", outcome=f"Not done: {e}")
        return _refuse(401, str(e))
    activity.add(rid, "Signed in")
    out = JSONResponse({"login": True, "id": rid})
    https = request.url.scheme == "https" or request.headers.get("x-forwarded-proto", "").split(",")[0].strip() == "https"
    out.set_cookie(COOKIE, token, max_age=accounts.HOURS * 3600, httponly=True, samesite="lax", secure=https)
    return out


@router.delete("/session")
def end(request: Request):
    token = request.cookies.get(COOKIE)
    if who := accounts.who(token):
        accounts.sign_out(token)
        activity.add(who, "Signed out")
    out = JSONResponse({"login": accounts.on(), "id": None})
    out.delete_cookie(COOKIE)
    return out


@router.post("/accounts")
def create(body: dict):
    try:
        rid = accounts.create(body.get("id"), body.get("password"), body.get("code"))
    except accounts.Refused as e:
        activity.add("Not signed in", "Tried to create an account", outcome=f"Not done: {e}")
        return _refuse(400, str(e), "invalid_input")
    activity.add(rid, "Created this account")
    return {"id": rid}


def _moment(v: str) -> str:
    try:
        t = datetime.fromisoformat(v.replace("Z", "+00:00"))
        return (t if t.tzinfo else t.replace(tzinfo=timezone.utc)).astimezone(timezone.utc).isoformat(timespec="seconds")
    except (ValueError, OverflowError):
        return ""


@router.get("/activity")
def listing(who: str = "", action: str = "", text: str = "", since: str = "", until: str = "", before: int = 0, limit: int = 50):
    limit = max(1, min(limit, 200))
    found = activity.rows(who, action, text, _moment(since), _moment(until), before, limit + 1)
    return {"rows": found[:limit], "more": len(found) > limit, **activity.choices()}


@router.get("/activity/export")
def export(who: str = "", action: str = "", text: str = "", since: str = "", until: str = "", minutes: int = 0):
    minutes = max(-840, min(minutes, 840))
    data = activity.workbook(activity.rows(who, action, text, _moment(since), _moment(until), limit=50_000), activity.history(), minutes)
    return Response(data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="legacyguard-activity-{datetime.now(timezone.utc):%Y-%m-%d}.xlsx"'})
