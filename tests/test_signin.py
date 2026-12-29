"""Sign-in, accounts, and the log of who did what."""
import io
import sqlite3
import zipfile
from xml.etree import ElementTree

import pytest
from fastapi.testclient import TestClient

from api import signin
from api.main import app
from engine import accounts, activity, db

PASSWORD = "demo@123"


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    monkeypatch.setenv("LG_LOGIN", "1")
    monkeypatch.delenv("LG_CREATION_CODE", raising=False)
    monkeypatch.delenv("LG_DEMO_PASSWORD", raising=False)
    accounts._failed.clear()


def client(rid="REV001", password=PASSWORD):
    c = TestClient(app)
    if rid:
        assert c.post("/api/session", json={"id": rid, "password": password}).status_code == 200
    return c


def log(c, **q):
    return c.get("/api/activity", params=q).json()["rows"]


def test_nothing_but_health_and_sign_in_answers_without_a_session():
    c = client(None)
    assert c.get("/api/health").status_code == 200 and c.get("/api/session").json() == {"login": True, "id": None}
    for method, path in (("GET", "/api/projects"), ("POST", "/api/projects"), ("GET", "/api/activity"), ("GET", "/api/activity/export"), ("GET", "/api/system"), ("PATCH", "/api/tests/T1")):
        assert c.request(method, path).status_code == 401, path


def test_the_four_accounts_sign_in_and_out():
    for rid in accounts.DEMO_IDS:
        c = client(rid.lower())
        assert c.get("/api/session").json()["id"] == rid and c.get("/api/projects").status_code == 200
        token = c.cookies[signin.COOKIE]
        c.delete("/api/session")
        assert c.get("/api/projects", headers={"cookie": f"{signin.COOKIE}={token}"}).status_code == 401
    assert len(accounts.DEMO_IDS) == 4


def test_the_cookie_is_out_of_reach_of_scripts_and_secure_behind_https():
    c = client(None)
    r = c.post("/api/session", json={"id": "REV001", "password": PASSWORD}, headers={"x-forwarded-proto": "https"})
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "secure" in cookie


def test_a_wrong_password_is_refused_and_logged_without_what_was_typed():
    c = client(None)
    for body in ({"id": "REV001", "password": "secret-typo"}, {"id": "my-password-by-mistake", "password": "x"}, {}, {"id": 5, "password": []}):
        r = c.post("/api/session", json=body)
        assert r.status_code == 401 and r.json()["message"] == "The reviewer ID or the password is wrong."
    text = str(log(client()))
    assert "Tried to sign in" in text and "secret-typo" not in text and "MISTAKE" not in text.upper()


def test_too_many_tries_have_to_wait():
    c = client(None)
    for _ in range(accounts.TRIES):
        c.post("/api/session", json={"id": "REV001", "password": "no"})
    assert "Wait" in c.post("/api/session", json={"id": "REV001", "password": PASSWORD}).json()["message"]
    assert client("REV002")


def test_an_old_session_ends():
    c = client()
    db.execute("UPDATE sessions SET expires_at='2020-01-01T00:00:00+00:00'")
    assert c.get("/api/projects").status_code == 401


def test_neither_passwords_nor_tokens_are_stored():
    c = client()
    raw = db.DB_PATH.read_bytes()
    assert PASSWORD.encode() not in raw and c.cookies[signin.COOKIE].encode() not in raw


def test_the_creation_code_adds_an_account():
    c = client(None)
    c.get("/api/session")
    code = (db.DB_PATH.parent / "creation_code.txt").read_text(encoding="utf8").strip()
    new = {"id": "asha.k", "password": "long enough", "code": code}
    assert code == accounts.creation_code() and len(code) > 12
    assert c.post("/api/accounts", json={**new, "code": "LG-AAAA"}).status_code == 400
    assert c.post("/api/accounts", json={**new, "password": "short"}).status_code == 400
    assert c.post("/api/accounts", json={**new, "id": "a b"}).status_code == 400
    assert c.post("/api/accounts", json=new).json() == {"id": "ASHA.K"}
    assert "already exists" in c.post("/api/accounts", json=new).json()["message"]
    text = str(log(client("asha.k", "long enough")))
    assert "Created this account" in text and code not in text and "long enough" not in text


def test_the_code_can_come_from_the_environment(monkeypatch):
    monkeypatch.setenv("LG_CREATION_CODE", "OUR-CODE")
    assert accounts.creation_code() == "OUR-CODE" and not (db.DB_PATH.parent / "creation_code.txt").exists()


def test_everyone_sees_who_did_what_and_nobody_can_sign_for_another():
    a, b = client("REV001"), client("REV002")
    pid = a.post("/api/projects", json={"example": "withdraw", "actor": "REV004"}).json()["project_id"]
    assert b.post(f"/api/projects/{pid}/convert", json={"bundled": "reference", "actor": "REV001"}).status_code == 200
    a.post(f"/api/projects/{pid}/conversions/9/decision", json={"accept": True, "actor": "x"})
    rows = log(b, text=pid)
    assert [(r["who"], r["action"]) for r in rows] == [("REV001", "Decided on a code version"), ("REV002", "Converted the code"), ("REV001", "Created a project")]
    assert rows[0]["outcome"].startswith("Not done") and rows[1]["outcome"] == "Done" and rows[1]["place"] == f"WITHDRAW ({pid})"
    assert {e["actor_id"] for e in a.get(f"/api/projects/{pid}/audit").json()["events"]} <= {"REV001", "REV002", "system"}


def test_a_review_in_knowledge_carries_the_signed_in_id():
    c = client("REV003")
    assert c.post("/api/samples/banking/load", json={"reviewer_id": "somebody"}).status_code == 200
    assert log(c, action="Loaded a sample company")[0]["details"] == "banking"


def test_source_code_never_reaches_the_log():
    c = client()
    c.post("/api/projects", json={"source": "       SECRET-LINE.", "file_name": "A.cbl", "copybooks": {"B.cpy": "SECRET-BOOK"}})
    row = log(c, action="Created a project")[0]
    assert "SECRET" not in str(row) and "A.cbl" in row["details"] and row["outcome"].startswith("Not done")


def test_an_upload_still_arrives_whole():
    r = client().post("/api/modules", files={"file": ("X.cbl", b"\x00binary", "text/plain")})
    assert r.status_code == 400 and "X.cbl" in str(db.query("SELECT details FROM activity WHERE action='Loaded a program'"))


def test_the_log_only_grows():
    client()
    for sql in ("DELETE FROM activity", "UPDATE activity SET who='X'"):
        with pytest.raises(sqlite3.DatabaseError):
            db.execute(sql)


def test_filters_pages_and_choices():
    c = client()
    for i in range(5):
        activity.add("REV002" if i % 2 else "REV001", "Reviewed a rule", "P", f"BR-{i} 100%")
    assert len(log(c, who="REV002")) == 2 and len(log(c, text="100%")) == 5 and not log(c, text="1%0")
    page = c.get("/api/activity", params={"limit": 2}).json()
    assert page["more"] and page["total"] == 6 and "REV002" in page["people"]
    assert log(c, before=page["rows"][-1]["seq"])[0]["seq"] < page["rows"][-1]["seq"]
    assert not log(c, until="2020-01-01T00:00:00Z") and len(log(c, since="2020-01-01T00:00:00Z")) == 6


def test_what_a_screen_asks_by_itself_counts_once_an_hour():
    client()
    for _ in range(3):
        activity.add("REV001", "Analysed a program", "CBACT04C")
        activity.add("REV001", "Generated tests", "CBACT04C")
    assert [r["action"] for r in activity.rows()].count("Analysed a program") == 1 and [r["action"] for r in activity.rows()].count("Generated tests") == 3


def test_every_action_of_the_server_has_words():
    missing = []
    for path, ops in app.openapi()["paths"].items():
        for method in ops:
            if method != "get" and path.startswith("/api/") and (method.upper(), path) not in signin.OPEN:
                what, _ = activity.words(method.upper(), path.replace("{", "").replace("}", ""))
                missing += [path] * what.startswith(method.upper())
    assert not missing


def test_the_excel_file_opens_and_holds_text_not_formulas():
    c = client()
    activity.add("REV002", "Reviewed a rule", "P", "=HYPERLINK(\"x\") <b>&\x07")
    r = c.get("/api/activity/export", params={"minutes": 330})
    assert r.status_code == 200 and ".xlsx" in r.headers["content-disposition"]
    z = zipfile.ZipFile(io.BytesIO(r.content))
    for name in z.namelist():
        ElementTree.fromstring(z.read(name))
    sheet = z.read("xl/worksheets/sheet1.xml").decode()
    assert "UTC+05:30" in sheet and "=HYPERLINK" in sheet and "<f>" not in sheet and "REV002" in sheet
    assert "Project history" in z.read("xl/workbook.xml").decode()
    assert log(c)[0]["action"] == "Downloaded the activity log"


def test_the_switch_leaves_the_server_open_and_says_so(monkeypatch):
    monkeypatch.setenv("LG_LOGIN", "0")
    c = client(None)
    assert c.get("/api/session").json() == {"login": False, "id": None} and c.get("/api/system").json()["security"]["sign_in"] is False
