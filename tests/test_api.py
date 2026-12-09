import pytest
from fastapi.testclient import TestClient

from api import main
from engine import analyze, db, gemini_client as gc
from tests.fakes import fake_gemini


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(gc, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    monkeypatch.setattr(analyze, "OUT", tmp_path / "analysis.json")
    monkeypatch.setattr(main, "ANALYSIS_PATH", tmp_path / "analysis.json")
    monkeypatch.setenv("LG_REPLAY", "0")
    gc._client = fake_gemini
    yield TestClient(main.app)
    gc._client = None


def test_health_never_returns_key(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaSECRET")
    r = client.get("/api/health").json()
    assert r["gemini_key_loaded"] is True and "AIza" not in str(r)


def test_errors_have_code_and_message(client):
    r = client.post("/api/modules", json={"sample": "NOPE"})
    assert r.status_code == 400 and r.json()["error"] == "invalid_input"
    r = client.get("/api/modules/XYZ/tests")
    assert r.json()["error"] == "not_found"
    r = client.post("/api/modules", files={"file": ("notes.txt", b"hello", "text/plain")})
    assert r.json()["error"] == "invalid_input"


def test_upload_compile_error_shows_line(client):
    bad = (b"       IDENTIFICATION DIVISION.\n       PROGRAM-ID. BAD.\n       PROCEDURE DIVISION.\n"
           b"           MOVE X TO .\n           STOP RUN.\n")
    r = client.post("/api/modules", files={"file": ("bad.cbl", bad, "text/plain")})
    assert r.json()["error"] == "compile_error" and "bad.cbl:4" in r.json()["message"]


def test_upload_other_program(client):
    ok = (b"       IDENTIFICATION DIVISION.\n       PROGRAM-ID. HELLO.\n       PROCEDURE DIVISION.\n"
          b"           DISPLAY 'HI'.\n           STOP RUN.\n")
    r = client.post("/api/modules", files={"file": ("hello.cbl", ok, "text/plain")})
    assert r.json()["error"] == "invalid_input" and "only CBACT04C" in r.json()["message"]


def test_add_test_rejects_bad_input(client):
    url = "/api/modules/CBACT04C/tests"
    assert client.post(url, json={}).json()["error"] == "invalid_input"
    bad_arm = client.post(url, json={"inputs": {"TCATBALF": [{}]}, "target_arm": "B99.then"}).json()
    assert bad_arm["error"] == "invalid_input" and "B99.then" in bad_arm["message"]
    too_big = client.post(url, json={"inputs": {"TCATBALF": [{"TRAN-CAT-BAL": 10 ** 12}]}}).json()
    assert too_big["error"] == "invalid_input" and "TRAN-CAT-BAL" in too_big["message"]
    assert client.post("/api/modules/XYZ/tests", json={"inputs": {}}).json()["error"] == "not_found"


def test_full_flow(client):
    import time
    assert client.post("/api/modules", json={"sample": "CBACT04C"}).json() == {"module_id": "CBACT04C"}
    a = client.post("/api/modules/CBACT04C/analyze").json()
    assert len(a["branches"]) == 46
    job = client.post("/api/modules/CBACT04C/generate").json()["job_id"]
    for _ in range(300):
        j = client.get(f"/api/jobs/{job}").json()
        if j["status"] in ("done", "failed"):
            break
        time.sleep(0.2)
    assert j["status"] == "done" and j["stop_reason"]
    tests = client.get("/api/modules/CBACT04C/tests").json()
    for t in tests:
        if t["status"] == "verified":
            assert client.patch(f"/api/tests/{t['id']}", json={"decision": "accept"}).json()["decision"] == "accepted"
    assert client.post("/api/modules/CBACT04C/parity", json={"translation": "correct"}).json()["diffs"] == []
    bug = client.post("/api/modules/CBACT04C/parity", json={"translation": "bug"}).json()
    assert any(d["expected"] == "12.50" and d["actual"] == "12.51" for d in bug["diffs"])
    t0 = tests[0]
    edited = dict(t0["inputs"])
    r = client.patch(f"/api/tests/{t0['id']}", json={"inputs": edited}).json()
    assert r["edits"] == 1
    mine = client.post("/api/modules/CBACT04C/tests", json={"inputs": t0["inputs"], "target_arm": t0["target_arm"]}).json()
    assert mine["provenance"]["source"] == "engineer" and mine["run"]["rc"] == 0
    assert client.get("/api/modules/CBACT04C/report").status_code == 200
