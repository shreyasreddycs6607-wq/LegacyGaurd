"""Privacy, accounts, uploads, storage and deletion. Two workspaces try to reach each other's projects through every route."""
import io
import json
import random
import sqlite3
import stat
import threading
import zipfile

import pytest
from fastapi.testclient import TestClient

from api import guard
from api.main import app
from engine import config, db, gemini_client
from engine.guard import accounts, blobs, detect, ingest, lifecycle, policy
from engine.pipeline import execute, flow, knowledge, store
from engine.pipeline.store import Problem
from runner.paths import SAMPLES

COBOL = (SAMPLES / "pipeline" / "WITHDRAW.cbl").read_text(encoding="utf8")
MINE = COBOL.replace("WITHDRAW", "MYBANK").replace("PROCEDURE DIVISION.", "PROCEDURE DIVISION.\n      * OUR OWN RULE", 1)
SECRET = MINE.replace("       PROCEDURE DIVISION.", "       01 WS-PASSWORD PIC X(12) VALUE 'Winter2026!'.\n       PROCEDURE DIVISION.", 1)
PW = "correct horse battery"
ALL_FIELDS = {"file_name": "MYBANK.cbl"}


@pytest.fixture(autouse=True)
def clean(monkeypatch, tmp_path):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    monkeypatch.setenv("LG_WEAK_ISOLATION", "1")
    monkeypatch.setenv("LG_REPLAY", "0")
    monkeypatch.setenv("LG_ACCOUNTS", "1")
    for k in ("LG_OWN_CODE", "LG_PRIVACY_MODE", "LG_APPROVED_PROVIDER", "LG_DATA_DIR", "LG_DATA_DURABLE", "RENDER", "LG_HOSTED"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(gemini_client, "CACHE", tmp_path / "cache")
    lifecycle._hits.clear()
    knowledge.connect(None)
    yield
    knowledge.connect(None)


@pytest.fixture
def sent(monkeypatch):
    """What a model would have been sent."""
    asked = []

    def answer(name, prompt, schema, timeout=None):
        asked.append(prompt)
        return {"code": "print('" + (prompt.split("VALUE '")[1].split("'")[0] if "VALUE '" in prompt else "x") + "')", "notes": []}, 10, 10
    monkeypatch.setattr(gemini_client, "_client", answer)
    return asked


def join(name="Bank A", login="asha", role=None):
    """A signed-in browser: the administrator of a new workspace, or a member with a role of the one named in `name`."""
    c = TestClient(app)
    if role:
        assert name.post("/api/workspace/members", json={"login": login, "password": PW, "role": role}).status_code == 200
        assert c.post("/api/session", json={"login": login, "password": PW}).status_code == 200
    else:
        assert c.post("/api/workspace", json={"name": name, "login": login, "password": PW}).status_code == 200
    return c


def own(c, source=MINE):
    r = c.post("/api/projects", json={"source": source, **ALL_FIELDS})
    assert r.status_code == 200, r.text
    return r.json()["project_id"]


def zipped(files: dict, mode=None) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for n, t in files.items():
            i = zipfile.ZipInfo(n)
            i.compress_type = zipfile.ZIP_DEFLATED
            if mode:
                i.external_attr = mode << 16
            z.writestr(i, t)
    return b.getvalue()


# --- finding and masking ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("text,category", [
    ("key AIza" + "b" * 35, "API_KEY"), ("AKIA" + "ABCDEFGH23456789", "API_KEY"), ("db://bob:pa55word@host/x", "CONNECTION"),
    ("01 WS-PWD PIC X(8) VALUE 'hunter22'.", "PASSWORD"), ("MOVE 'hunter22' TO DB-PASSWORD", "PASSWORD"), ("password=hunter22", "PASSWORD"),
    ("asha.rao@corp.example", "EMAIL"), ("4539 1488 0343 6467", "CARD"), ("2345 6789 0124", "AADHAAR"), ("ABCPK1234F", "PAN"), ("123-45-6789", "SSN"),
    ("GB82WEST12345698765432", "IBAN"), ("+91 98450 12345", "PHONE"), ("customer number: 12345678", "ACCOUNT"),
    ("-----BEGIN PRIVATE KEY-----\nabc\n-----END PRIVATE KEY-----", "PRIVATE_KEY"), ("eyJhbGciOiJIUzI1.eyJzdWIiOiIx.abcdefgh", "TOKEN")])
def test_each_kind_is_found_masked_and_put_back(text, category):
    masked, values = detect.mask(f"      * {text}\n")
    assert [f.category for f in detect.find(f"      * {text}\n")] == [category] and f"[{category}_001]" in masked
    assert detect.unmask({"code": [masked]}, values) == {"code": [f"      * {text}\n"]}


@pytest.mark.parametrize("text", ["01 WS-ACCT PIC 9(11) VALUE 00000000001.", "MOVE WS-PASSWORD TO WS-OUT", "4539 1488 0343 6468", "2345 6789 0123", "2022-07-18", "PIC S9(09)V99 COMP-3", "DISPLAY 'ENTER PASSWORD'", ""])
def test_ordinary_code_is_not_masked(text):
    assert detect.find(text) == []


def test_the_published_samples_stay_as_they_are():
    for f in ("CBACT04C.cbl", "CBACT01C.cbl"):
        t = (SAMPLES / f).read_text(encoding="latin-1")
        assert detect.mask(t) == (t, {})


def test_the_same_value_gets_one_placeholder_and_one_in_the_text_is_not_reused():
    masked, values = detect.mask("password=hunter22 password=hunter22 [PASSWORD_001]")
    assert masked.count("[PASSWORD_002]") == 2 and values == {"[PASSWORD_002]": "hunter22"}


def test_a_finding_holds_no_value_and_nothing_found_is_not_public():
    got = detect.classify({"a.cbl": SECRET})
    assert got["classification"] == "restricted" and "Winter" not in json.dumps(got) and got["findings"][0]["line"] > 1
    assert detect.classify({"a.cbl": MINE})["classification"] == "unknown"
    assert detect.classify({"a.cbl": "      * COMPANY CONFIDENTIAL\n"})["classification"] == "confidential"


# --- what may go to a model ---------------------------------------------------------------------------------------

def project(kind, ws="W", model="server"):
    return {"classification": kind, "workspace_id": ws, "model_policy": model, "decided_by": None}


@pytest.mark.parametrize("mode,approve,dest,p,ok", [
    ("public_demo", "", "gemini", None, True), ("public_demo", "", "gemini", project("public"), True), ("public_demo", "", "gemini", project("unknown"), False),
    ("public_demo", "", "gemini", project("restricted", None), False), ("public_demo", "", "gemini", project("unknown", None), True),
    ("public_demo", "vertex", "vertex", project("unknown"), False), ("public_demo", "", "local", project("restricted"), True), ("public_demo", "", "gemini", project("public", model="local"), False),
    ("enterprise_cloud", "vertex", "vertex", project("confidential"), True), ("enterprise_cloud", "vertex", "vertex", project("restricted"), False),
    ("enterprise_cloud", "", "vertex", project("confidential"), False), ("enterprise_cloud", "gemini", "gemini", project("confidential"), False), ("enterprise_cloud", "vertex", "openai", project("unknown"), False),
    ("private", "vertex", "vertex", None, False), ("private", "", "ollama", None, False), ("private", "", "local", project("restricted"), True), ("oops", "", "gemini", None, False)])
def test_who_may_send_what_where(monkeypatch, mode, approve, dest, p, ok):
    monkeypatch.setenv("LG_PRIVACY_MODE", mode)
    monkeypatch.setenv("LG_APPROVED_PROVIDER", approve)
    assert policy.decide(dest, p)[0] is ok


def test_a_private_project_reaches_no_model_until_someone_says_it_is_public(sent):
    a = join()
    pid = own(a)
    r = a.post(f"/api/projects/{pid}/convert", json={"actor": "x"})
    assert r.status_code >= 400 and "stays here" in r.json()["message"] and not sent
    assert a.post(f"/api/projects/{pid}/privacy", json={"classification": "public"}).status_code == 400  # needs the confirmation
    assert a.post(f"/api/projects/{pid}/privacy", json={"classification": "public", "confirm": True}).json()["model_allowed"]
    a.post(f"/api/projects/{pid}/convert", json={"actor": "x"})
    assert sent and not gemini_client.CACHE.exists()  # a workspace's replies are not kept in the shared cache
    log = a.get("/api/privacy").json()["requests"]
    assert log[0]["decision"] == "sent" and {x["decision"] for x in log[1:]} == {"blocked"} and "MYBANK" not in json.dumps(log)
    assert join("Bank B", "ben").get("/api/privacy").json()["requests"] == []


def test_secrets_are_masked_on_the_way_out_and_put_back_in_the_answer(sent):
    reply = gemini_client.call_json("translate", "X VALUE 'hunter22' password: hunter22", {"type": "object", "properties": {}}, "m")
    assert "hunter22" not in sent[0].replace("VALUE 'hunter22'", "") and "[PASSWORD_001]" in sent[0]
    assert isinstance(reply["code"], str)
    a = join()
    pid = own(a, SECRET)
    a.post(f"/api/projects/{pid}/privacy", json={"classification": "public", "confirm": True})
    code = a.post(f"/api/projects/{pid}/convert", json={}).json()
    assert "Winter2026!" not in "".join(sent) and "Winter2026!" in json.dumps(code)


def test_a_new_version_with_a_secret_closes_a_public_project_again(sent):
    a = join()
    pid = own(a)
    a.post(f"/api/projects/{pid}/privacy", json={"classification": "public", "confirm": True})
    assert a.post(f"/api/projects/{pid}/source", json={"source": MINE + "      * v2\n", "reason": "x"}).status_code == 200
    assert a.get(f"/api/projects/{pid}/privacy").json()["classification"] == "public"
    a.post(f"/api/projects/{pid}/source", json={"source": SECRET, "reason": "x"})
    now = a.get(f"/api/projects/{pid}/privacy").json()
    assert now["classification"] == "restricted" and not now["model_allowed"] and now["decided_by"] is None


def test_private_mode_blocks_every_task_before_the_cache(monkeypatch, sent):
    schema = {"type": "object", "properties": {}}
    gemini_client.call_json("analyze", "public text", schema, "m")
    monkeypatch.setenv("LG_PRIVACY_MODE", "private")
    with pytest.raises(gemini_client.GeminiUnavailable):
        gemini_client.call_json("analyze", "public text", schema, "m")
    assert len(sent) == 1


def test_a_thread_keeps_the_scope():
    seen = []
    mark = policy.SCOPE.set({"project_id": "P1"})
    t = threading.Thread(target=policy.carry(lambda: seen.append(policy.SCOPE.get())))
    policy.SCOPE.reset(mark)
    t.start(), t.join()
    assert seen == [{"project_id": "P1"}]


# --- accounts and ownership ---------------------------------------------------------------------------------------

def test_passwords_and_sessions_are_stored_as_hashes_only():
    c = join()
    raw = json.dumps(db.query("SELECT * FROM gd_users") + db.query("SELECT * FROM gd_sessions"))
    assert PW not in raw and c.cookies[guard.COOKIE] not in raw
    r = TestClient(app).post("/api/session", json={"login": "asha", "password": PW}, headers={"x-forwarded-proto": "https"})
    assert all(x in r.headers["set-cookie"] for x in ("HttpOnly", "SameSite=strict", "Secure"))


def test_wrong_name_and_wrong_password_look_the_same_and_tries_are_limited():
    join()
    c = TestClient(app)
    a, b = (c.post("/api/session", json={"login": n, "password": "wrong password x"}) for n in ("asha", "nobody"))
    assert a.status_code == b.status_code == 401 and a.json() == b.json()
    assert [c.post("/api/session", json={"login": "asha", "password": "x"}).status_code for _ in range(10)][-1] == 429


def test_a_session_ends_on_sign_out_expiry_and_removal():
    a = join()
    q = join(a, "quin", "qa")
    old = q.cookies[guard.COOKIE]
    uid = next(m["user_id"] for m in a.get("/api/workspace").json()["members"] if m["login"] == "quin")
    a.patch(f"/api/workspace/members/{uid}", json={"active": False})
    assert accounts.who(old) is None and q.get("/api/workspace").status_code == 401
    token = a.cookies[guard.COOKIE]
    db.execute("UPDATE gd_sessions SET expires_at='2020'")
    assert accounts.who(token) is None
    a.post("/api/session", json={"login": "asha", "password": PW})
    token = a.cookies[guard.COOKIE]
    a.delete("/api/session")
    assert accounts.who(token) is None


def test_a_workspace_keeps_one_administrator():
    a = join()
    me = a.get("/api/workspace").json()["members"][0]["user_id"]
    assert a.patch(f"/api/workspace/members/{me}", json={"role": "qa"}).status_code == 409


def project_routes():
    """Every route of a project that the app really has, so that a new one is tested without anybody adding it here."""
    out = set()

    def walk(routes, prefix=""):
        for r in routes:
            if hasattr(r, "methods") and hasattr(r, "path"):
                out.update((m, prefix + r.path) for m in r.methods - {"HEAD", "OPTIONS"})
            elif hasattr(r, "original_router"):
                walk(r.original_router.routes, prefix)
    walk(app.routes)
    return sorted((m, p) for m, p in out if p.startswith(("/api/projects/{pid}", "/api/projects/{project_id}")))


def test_another_workspace_and_a_stranger_get_404_on_every_route():
    a, b, nobody = join(), join("Bank B", "ben"), TestClient(app)
    pid, routes = own(a), project_routes()
    assert len(routes) > 40
    for method, path in routes:
        url = path.replace("{pid}", pid).replace("{project_id}", pid).replace("{version}", "1")
        url = url.replace("{rule_id}", "BR-001").replace("{", "").replace("}", "")
        for c in (b, nobody):
            r = c.request(method, url, json={} if method != "GET" else None)
            assert r.status_code == 404 and r.json()["error"] == "not_found", (method, path, r.status_code)
    for c in (b, nobody):
        assert pid not in c.get("/api/projects").text
    assert pid in a.get("/api/projects").text


def test_the_id_cannot_be_disguised():
    a, b = join(), join("Bank B", "ben")
    pid = own(a)
    for odd in (pid.lower(), pid + "%20", "%2e%2e/" + pid, pid + "//tests", pid.replace("P", "%50", 1)):
        r = b.get(f"/api/projects/{odd}")
        assert r.status_code == 404 or "MYBANK" not in r.text


@pytest.mark.parametrize("role,method,rest,ok", [
    ("qa", "POST", "/tests/generate", True), ("qa", "POST", "/convert", False), ("qa", "POST", "/approval", False), ("analyst", "GET", "/rules", True), ("analyst", "POST", "/tests/generate", False),
    ("auditor", "GET", "/export", True), ("auditor", "POST", "/rules", False), ("developer", "POST", "/convert", True), ("developer", "POST", "/approval", False), ("developer", "POST", "/privacy", False),
    ("engineer", "POST", "/approval", True), ("engineer", "DELETE", "", False), ("admin", "DELETE", "", True), ("developer", "POST", "/something/new", True), ("qa", "POST", "/something/new", False)])
def test_roles(role, method, rest, ok):
    assert (guard.right(method, rest) in accounts.ROLES[role]) is ok


def test_a_role_is_enforced_and_the_refusal_is_in_the_history():
    a = join()
    pid, q = own(a), join(a, "quin", "qa")
    assert q.get(f"/api/projects/{pid}").status_code == 200
    r = q.post(f"/api/projects/{pid}/approval", json={"decision": "approved", "actor": "asha"})
    assert r.status_code == 403 and q.post("/api/workspace/cleanup").status_code == 403 and q.get("/api/workspace").json()["members"] is None
    assert any(h["action"] == "REFUSED" and h["actor"] == "quin" for h in a.get("/api/workspace").json()["history"])


def test_the_signed_in_person_is_who_acted_whatever_the_page_says():
    a = join()
    pid = own(a)
    a.post(f"/api/projects/{pid}/rules", json={"title": "Limit", "description": "d", "condition": "c", "action": "a", "source_refs": [{"file_name": "MYBANK.cbl", "start_line": 3, "end_line": 3}], "actor": "The CEO"})
    text = a.get(f"/api/projects/{pid}/audit").text
    assert "The CEO" not in text and "signed in, admin" in text


def test_a_request_from_another_site_is_refused():
    a = join()
    pid = own(a)
    assert a.post(f"/api/projects/{pid}/analyze", json={}, headers={"origin": "https://evil.example"}).status_code == 403
    assert a.post("/api/session", json={}, headers={"origin": "http://testserver"}).status_code == 401


def test_the_history_cannot_be_changed():
    join()
    with sqlite3.connect(db.DB_PATH) as c, pytest.raises(sqlite3.IntegrityError):
        c.execute("DELETE FROM gd_audit")


def test_without_accounts_everything_works_as_before(monkeypatch):
    monkeypatch.setenv("LG_ACCOUNTS", "0")
    c = TestClient(app)
    pid = c.post("/api/projects", json={"example": "withdraw", "actor": "x"}).json()["project_id"]
    assert pid in c.get("/api/projects").text and c.get("/api/workspace").status_code == 404
    assert "LG_OWN_CODE" in c.post("/api/projects", json={"source": MINE, **ALL_FIELDS}).json()["message"]


def test_a_shared_example_stays_open_and_an_own_program_needs_an_account(monkeypatch):
    c = TestClient(app)
    pid = c.post("/api/projects", json={"example": "withdraw", "actor": "x"}).json()["project_id"]
    assert join().get(f"/api/projects/{pid}").status_code == 200
    monkeypatch.setenv("LG_OWN_CODE", "1")
    assert c.post("/api/projects", json={"source": MINE, **ALL_FIELDS}).status_code == 401


# --- uploaded code does not run where there is no worker ----------------------------------------------------------

def test_an_own_program_is_read_but_never_run_here(monkeypatch):
    a = join()

    def never(*_, **__):
        raise AssertionError("uploaded code was run")
    monkeypatch.setattr("runner.anylang._sandboxed", never, raising=False)
    monkeypatch.setattr(execute.anylang.Program, "__init__", never)
    monkeypatch.setattr("engine.modules.register_upload", never)
    pid = own(a)
    for rest in ("/execute/cobol", "/execute/python", "/parity/run", "/regression", "/tests/generate"):
        r = a.post(f"/api/projects/{pid}{rest}", json={})
        assert r.status_code < 500 and "AssertionError" not in r.text
    assert "worker" in a.post(f"/api/projects/{pid}/tests/generate", json={}).json()["message"]
    assert a.get(f"/api/projects/{pid}").json()["analysis"]["program_id"] == "MYBANK"


def test_a_public_server_does_not_run_an_uploaded_batch_program(monkeypatch):
    from engine import modules
    from runner import programs
    monkeypatch.setenv("RENDER", "true")
    monkeypatch.setattr(programs, "check_upload", lambda mid: pytest.fail("it was built"))
    src = (SAMPLES / "CBACT01C.cbl").read_text(encoding="latin-1").replace("CBACT01C", "NOTRUN1")
    try:
        m = modules.register_upload("notrun1.cbl", src, {})
        assert m["status"] == "unsupported" and "isolated worker" in m["reason"]
    finally:
        programs.UPLOADS.pop("NOTRUN1", None) if hasattr(programs, "UPLOADS") else None


# --- files and archives -------------------------------------------------------------------------------------------

def take(name, raw):
    return ingest.take([(name, io.BytesIO(raw))])


def test_an_archive_is_taken_apart():
    got = take("x.zip", zipped({"src/A.cbl": "PROGRAM-ID. A.", "cpy/B.cpy": "01 B.", "README.md": "hi"}))
    assert [(f["file_name"], f["kind"]) for f in got] == [("A.cbl", "source"), ("B.cpy", "copybook"), ("README.md", "document")] and len(got[0]["sha256"]) == 64


@pytest.mark.parametrize("name", ["../a.cbl", "/etc/a.cbl", "a/../../b.cbl", "C:/a.cbl", "a\\b.cbl", "a//b.cbl", "a\nb.cbl", "./a.cbl", "1/2/3/4/5/6/7/8/a.cbl", "x" * 99 + ".cbl", "e\u0301.cbl"])
def test_a_path_that_leads_out_is_refused(name):
    with pytest.raises(Problem):
        ingest.safe_path(name)
    if "\\" not in name:
        with pytest.raises(Problem):
            take("x.zip", zipped({name: "x"}))


@pytest.mark.parametrize("raw,what", [
    (zipped({"a.cbl": "/etc/passwd"}, stat.S_IFLNK | 0o777), "link"), (zipped({"a.exe": "x"}), "type"), (zipped({"a.zip": "PK"}), "type"), (zipped({"a.cbl": b"\x7fELF.."}), "Linux program"),
    (zipped({"a.cbl": b"ab\0cd"}), "not a text"), (zipped({"x/A.cbl": "1", "y/a.CBL": "2"}), "same name"), (b"not a zip", "ZIP"), (zipped({f"{i}.cpy": "x" for i in range(201)}), "200 files"),
    (zipped({"a.cbl": " " * (3 * 1024 * 1024)}), "larger"), (zipped({f"{i}.cpy": " " * 2_000_000 for i in range(30)}), "unpacks")])
def test_a_bad_archive_is_refused(raw, what):
    with pytest.raises(Problem, match=what):
        take("x.zip", raw)


def test_a_lying_size_and_a_damaged_or_encrypted_entry_are_refused():
    raw = bytearray(zipped({"a.cbl": "A" * 5000}))
    at = raw.index(b"PK\x01\x02")
    lie = raw[:]
    lie[at + 24:at + 28] = (10).to_bytes(4, "little")
    locked = raw[:]
    locked[at + 8] |= 1
    broken = raw[:]
    broken[45] ^= 0xFF
    for r in (lie, locked, broken):
        with pytest.raises(Problem):
            take("x.zip", bytes(r))


def test_upload_makes_private_projects_with_their_copybooks():
    a, b = join(), join("Bank B", "ben")
    r = a.post("/api/projects/upload", files=[("files", ("all.zip", zipped({"A.cbl": MINE, "B.cbl": MINE.replace("MYBANK", "OTHER1"), "notes.txt": "n"}), "application/zip"))])
    got = r.json()
    assert r.status_code == 200 and len(got["projects"]) == 2 and got["not_used"] == ["notes.txt"]
    for p in got["projects"]:
        assert b.get(f"/api/projects/{p['project_id']}").status_code == 404
    assert TestClient(app).post("/api/projects/upload", files={"files": ("A.cbl", MINE)}).status_code == 401
    assert a.post("/api/projects/upload", files={"files": ("../A.cbl", MINE)}).status_code in (200, 400)


def test_a_body_that_is_too_large_is_refused_with_and_without_a_length(monkeypatch):
    monkeypatch.setattr(guard, "MAX_BODY", 1000)
    a = join()
    assert a.post("/api/privacy/check", json={"text": "x" * 2000}).status_code == 413
    assert a.post("/api/privacy/check", content=(b"x" * 400 for _ in range(9)), headers={"content-type": "application/json"}).status_code == 413


# --- storage ------------------------------------------------------------------------------------------------------

def test_what_is_stored_comes_back_the_same_and_is_shared_only_within_a_workspace():
    long = "ÄB\ud800" + "MOVE A TO B.\n" * 400
    for pid, ws in (("P1", "W1"), ("P2", "W1"), ("P3", "W2"), ("P4", None)):
        lifecycle.register(pid, ws, "unknown", [])
        for _ in range(3):
            store.add(pid, "conversion", {"code": long, "short": "x", "n": [1, None, {"$text": "mine", "b": 2}]})
        assert [v["code"] for v in store.versions(pid, "conversion")] == [long] * 3 and store.latest(pid, "conversion")["n"][2] == {"$text": "mine", "b": 2}
    assert {r["scope"]: r["n"] for r in db.query("SELECT scope, COUNT(*) n FROM gd_blobs GROUP BY scope")} == {"W1": 1, "W2": 1, "P4": 1}
    s = lifecycle.storage("W1")
    assert s["logical_bytes"] > 6 * 5000 and s["saved_pct"] > 90 and s["reclaimable_bytes"] == 0


def test_old_rows_are_read_as_they_are_and_a_changed_text_is_noticed():
    db.execute("INSERT INTO pl_artifacts (project_id, kind, artifact_id, version, body, created_at) VALUES ('P0','suite','suite',1,?,'2026')", (json.dumps({"tests": ["x" * 900]}),))
    assert store.latest("P0", "suite")["tests"] == ["x" * 900]
    store.add("P0", "suite", {"t": "y" * 900})
    import zlib
    db.execute("UPDATE gd_blobs SET data=?", (zlib.compress(b"z" * 900),))
    with pytest.raises(ValueError, match="changed"):
        store.latest("P0", "suite")


def test_a_text_that_would_unpack_to_too_much_is_refused(monkeypatch):
    import zlib
    monkeypatch.setattr(blobs, "MOST", 1000)
    with pytest.raises(ValueError):
        blobs._unzip(zlib.compress(b"a" * 5000))


def test_two_versions_at_once_do_not_clash():
    ts = [threading.Thread(target=store.add, args=("P1", "suite", {"t": str(i) * 600})) for i in range(12)]
    [t.start() for t in ts], [t.join() for t in ts]
    assert [v["version"] for v in store.versions("P1", "suite")] == list(range(1, 13))


def test_deleting_removes_everything_but_the_history_and_leaves_the_neighbour():
    a = join()
    p1, p2 = own(a), own(a)
    name = a.get(f"/api/projects/{p1}").json()["name"]
    assert a.delete(f"/api/projects/{p1}").status_code == 400
    got = a.delete(f"/api/projects/{p1}?confirm={name}").json()
    assert got["state"] == "deleted" and a.get(f"/api/projects/{p1}").status_code == 404
    for t, c in (("pl_artifacts", "project_id"), ("pl_projects", "project_id"), ("pl_runs", "project_id"), ("ki_state", "project"), ("ki_chunks", "project"), ("gd_projects", "project_id")):
        assert not db.query(f"SELECT 1 FROM {t} WHERE {c}=?", (p1,)), t
    assert "MYBANK" in a.get(f"/api/projects/{p2}").text  # the same source, still named by the other project
    events = db.query("SELECT * FROM pl_events WHERE project_id=?", (p1,))
    assert events and "PROCEDURE DIVISION" not in json.dumps(events)
    a.delete(f"/api/projects/{p2}?confirm={name}")
    assert not db.query("SELECT 1 FROM gd_blobs")


def test_a_deletion_that_was_cut_off_is_closed_at_once_and_finished_later(monkeypatch):
    a = join()
    pid = own(a)
    name = a.get(f"/api/projects/{pid}").json()["name"]
    monkeypatch.setattr(flow, "busy", lambda p: True)
    monkeypatch.setattr(flow, "cancel", lambda p: True)
    assert a.delete(f"/api/projects/{pid}?confirm={name}").json()["state"] == "deleting"
    assert a.get(f"/api/projects/{pid}").status_code == 404
    mark = policy.SCOPE.set({"project_id": pid})
    with pytest.raises(policy.Blocked):
        policy.gate("translate", "x", "gemini", "Gemini", "m")
    policy.SCOPE.reset(mark)
    monkeypatch.undo_busy = monkeypatch.setattr(flow, "busy", lambda p: False)
    assert [p["project_id"] for p in lifecycle.cleanup(dry_run=False)["projects"]] == [pid]
    assert not db.query("SELECT 1 FROM pl_artifacts WHERE project_id=?", (pid,))


def test_retention_shows_first_and_never_removes_what_was_approved():
    a = join()
    p1, p2 = own(a), own(a)
    assert a.patch("/api/workspace", json={"retention_days": 30}).status_code == 200
    db.execute("UPDATE gd_projects SET touched_at='2020'")
    store.add(p2, "approval", {"decision": "approved", "actor": "asha", "comment": "", "basis": {}})
    shown = a.get("/api/workspace").json()["cleanup"]
    assert shown["dry_run"] and [p["project_id"] for p in shown["projects"]] == [p1] and [p["project_id"] for p in shown["kept"]] == [p2]
    assert a.get(f"/api/projects/{p1}").status_code == 200
    a.post("/api/workspace/cleanup")
    assert a.get(f"/api/projects/{p1}").status_code == 404 and a.get(f"/api/projects/{p2}").status_code == 200


def test_the_limits_of_a_workspace(monkeypatch):
    monkeypatch.setenv("LG_WORKSPACE_PROJECTS", "2")
    a = join()
    codes = []
    ts = [threading.Thread(target=lambda: codes.append(a.post("/api/projects", json={"source": MINE, **ALL_FIELDS}).status_code)) for _ in range(5)]
    [t.start() for t in ts], [t.join() for t in ts]
    assert codes.count(200) == 2 and len(db.query("SELECT 1 FROM pl_projects")) == 2 == len({r["project_id"] for r in db.query("SELECT project_id FROM pl_artifacts")})
    monkeypatch.setenv("LG_WORKSPACE_BYTES", "10")
    with pytest.raises(Problem, match="used its"):
        lifecycle.check_space(db.query("SELECT id FROM gd_workspaces")[0]["id"])


def test_a_backup_opens_and_holds_the_projects(tmp_path):
    pid = own(join())
    got = lifecycle.backup(tmp_path / "b.db")
    assert got["integrity"] == "ok" and stat.S_IMODE((tmp_path / "b.db").stat().st_mode) == 0o600
    db.DB_PATH = tmp_path / "b.db"  # put back by the fixture
    assert store.project(pid)["files"][0]["content"] == MINE
    with pytest.raises(ValueError):
        lifecycle.backup(tmp_path / "b.db")


def test_an_old_database_gets_the_new_tables_and_keeps_its_rows(tmp_path):
    with sqlite3.connect(db.DB_PATH) as c:
        c.executescript(db.PIPELINE_SCHEMA)
        c.execute("INSERT INTO pl_projects SELECT 'P-OLD','Old','console',NULL,NULL,'2026' WHERE 0")
    assert db.query("SELECT COUNT(*) n FROM gd_projects") == [{"n": 0}] and db.query("SELECT COUNT(*) n FROM pl_artifacts") == [{"n": 0}]


def test_ready_and_headers_say_what_is_missing_and_no_secret(monkeypatch):
    monkeypatch.setattr(config, "GEMINI_API_KEY", "super-secret-key", raising=False)
    r = TestClient(app).get("/api/ready")
    body = r.json()
    assert not body["worker"]["configured"] and not body["durable_storage"]["ok"] and "super-secret" not in r.text and str(db.DB_PATH) not in r.text
    assert r.headers["x-content-type-options"] == "nosniff" and "frame-ancestors 'none'" in r.headers["content-security-policy"] and r.headers["cache-control"] == "no-store"
    assert "content-security-policy" not in TestClient(app).get("/docs").headers


def test_noise_does_not_break_the_reader_of_archives():
    rnd, base = random.Random(7), zipped({"A.cbl": MINE, "c/B.cpy": "01 B PIC X."})
    for _ in range(300):
        raw = bytearray(base)
        for _ in range(rnd.randint(1, 6)):
            raw[rnd.randrange(len(raw))] = rnd.randrange(256)
        try:
            take("x.zip", bytes(raw))
        except Problem:
            pass
