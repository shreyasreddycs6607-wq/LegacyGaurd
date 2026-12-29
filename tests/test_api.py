import shutil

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
    # The source is saved under its PROGRAM-ID, so cobc names it BAD.cbl.
    assert r.json()["error"] == "compile_error" and "bad.cbl:4" in r.json()["message"].lower()


@pytest.mark.skipif(shutil.which("cobc") is None, reason="needs GnuCOBOL")
def test_upload_without_files_compiles_but_is_unsupported(client):
    ok = (b"       IDENTIFICATION DIVISION.\n       PROGRAM-ID. HELLO.\n       PROCEDURE DIVISION.\n"
          b"           DISPLAY 'HI'.\n           STOP RUN.\n")
    r = client.post("/api/modules", files={"file": ("hello.cbl", ok, "text/plain")})
    assert r.status_code == 400 and r.json()["error"] == "invalid_input" and "no files" in r.json()["message"]
    assert next(m for m in client.get("/api/modules").json()["modules"] if m["id"] == "HELLO")["status"] == "unsupported"


def test_upload_cics_program_is_unsupported(client):
    cics = (b"       IDENTIFICATION DIVISION.\n       PROGRAM-ID. ONLINE1.\n       PROCEDURE DIVISION.\n"
            b"           EXEC CICS RETURN END-EXEC.\n")
    r = client.post("/api/modules", files={"file": ("online1.cbl", cics, "text/plain")})
    assert r.status_code == 400 and r.json()["error"] == "invalid_input" and "CICS" in r.json()["message"]
    assert {"id": "ONLINE1", "status": "unsupported"}.items() <= next(
        m for m in client.get("/api/modules").json()["modules"] if m["id"] == "ONLINE1").items()


def test_module_jobs_lists_newest_first_with_live_status(client, monkeypatch):
    for jid, status in (("J0001", "done"), ("J0002", "queued"), ("J0003", "done")):
        db.execute("INSERT INTO jobs (job_id, module, status, line_pct) VALUES (?,?,?,?)", (jid, "CBACT04C", status, 50.0))
    db.execute("INSERT INTO jobs (job_id, module, status) VALUES (?,?,?)", ("J0004", "OTHER", "done"))
    monkeypatch.setitem(main.JOBS, "J0002", {"status": "running", "stop_reason": None, "line_pct": 61.5, "arm_pct": 40.0})
    jobs = client.get("/api/modules/CBACT04C/jobs").json()["jobs"]
    assert [j["job_id"] for j in jobs] == ["J0003", "J0002", "J0001"]
    assert (jobs[1]["status"], jobs[1]["line_pct"]) == ("running", 61.5)
    assert client.get("/api/modules/XYZ/jobs").json()["error"] == "not_found"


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
    assert client.post("/api/modules", json={"sample": "CBACT04C"}).json() == {"module_id": "CBACT04C", "status": "ready"}
    a = client.post("/api/modules/CBACT04C/analyze").json()
    assert len(a["branches"]) == 46
    job = client.post("/api/modules/CBACT04C/generate").json()["job_id"]
    for _ in range(300):
        j = client.get(f"/api/jobs/{job}").json()
        if j["status"] in ("done", "failed"):
            break
        time.sleep(0.2)
    assert j["status"] == "done" and j["stop_reason"]
    main.JOBS.pop(job)  # as after a server restart: the finished job comes back whole from the database
    again = client.get(f"/api/jobs/{job}").json()
    assert again["log"] == j["log"] and again["lines_hit"] == j["lines_hit"] and again["rounds"] == j["rounds"]
    tests = client.get("/api/modules/CBACT04C/tests").json()
    for t in tests:
        if t["status"] == "verified":
            assert client.patch(f"/api/tests/{t['id']}", json={"decision": "accept"}).json()["decision"] == "accepted"
    assert client.post("/api/modules/CBACT04C/parity", json={"translation": "correct"}).json()["diffs"] == []
    bug = client.post("/api/modules/CBACT04C/parity", json={"translation": "bug"}).json()
    assert any(d["expected"] == "12.50" and d["actual"] == "12.51" for d in bug["diffs"])
    m = client.post("/api/modules/CBACT04C/mutation").json()
    assert 0 < m["caught"] <= m["mutants"] and m["tests"] > 0
    assert any("round" in x["change"] for x in m["survivors"]) is False  # the tests see rounding vs truncation
    assert client.get("/api/modules/CBACT04C/report").json()["mutation"]["caught"] == m["caught"]
    pf = {x["id"]: x for x in client.get("/api/portfolio").json()["programs"]}
    par, acc = pf["CBACT04C"]["parity"], pf["CBACT04C"]["accepted"]
    assert len(pf) == 44 and par["passed"] == par["run"] == acc - par["not_compared"] and par["not_compared"] > 0 and par["bug_caught"] and par["bug_passed"] < par["run"]
    for url in ("/api/portfolio", "/api/modules/CBACT04C/report", "/api/modules/CBTRN02C/report"):  # the last has no tests yet
        r = client.get(url, params={"format": "pdf"})
        assert r.headers["content-type"] == "application/pdf" and r.content.startswith(b"%PDF") and "attachment" in r.headers["content-disposition"]
    assert pf["CBACT04C"]["mutation"]["caught"] == m["caught"] and pf["CBACT04C"]["arm_pct"] > 0
    assert "CBSTM03B" in pf["CBSTM03A"]["calls"] and pf["COSGN00C"]["parity"] is None and pf["COSGN00C"]["copies"]
    tr = client.get("/api/modules/CBACT04C/translation").json()
    rounding = next(x for x in tr["mutants"] if "round" in x["change"])
    tried = client.post("/api/modules/CBACT04C/parity/try", json={"mutant": rounding["id"]}).json()
    assert tried["caught_by"] and tried["line"] == rounding["line"]
    r = client.post("/api/modules/CBACT04C/parity/try", json={"line": 1, "text": "x = 1"})
    assert r.status_code == 400 and "LG_ALLOW_CODE_EDIT" in r.json()["message"]  # off unless the operator allows it
    t0 = next(t for t in tests if "missing" not in t["inputs"].values())  # not a fault-injection test
    edited = dict(t0["inputs"])
    r = client.patch(f"/api/tests/{t0['id']}", json={"inputs": edited}).json()
    assert r["edits"] == 1
    mine = client.post("/api/modules/CBACT04C/tests", json={"inputs": t0["inputs"], "target_arm": t0["target_arm"]}).json()
    assert mine["provenance"]["source"] == "engineer" and mine["run"]["rc"] == 0
    assert client.get("/api/modules/CBACT04C/report").status_code == 200


CICS = (b"       IDENTIFICATION DIVISION.\n       PROGRAM-ID. ONLINE1.\n       PROCEDURE DIVISION.\n"
        b"           EXEC CICS SEND TEXT FROM(X) END-EXEC.\n           STOP RUN.\n")


def test_modules_registry(client):
    mods = {m["id"]: m for m in client.get("/api/modules").json()["modules"]}
    assert len(mods) == 44  # every CardDemo program, each with a status and, if it cannot run, why
    assert sum(m["status"] == "ready" for m in mods.values()) == 43  # all but the one subroutine
    assert mods["CBSTM03B"]["status"] == "subroutine" and "CBSTM03A" in mods["CBSTM03B"]["reason"]
    for mid, runtime in (("COSGN00C", "CICS"), ("PAUDBLOD", "IMS")):  # these say what they run on instead of a mainframe
        assert runtime in mods[mid]["reason"] and "stand-in" in mods[mid]["reason"] and "not on a mainframe" in mods[mid]["reason"]
    assert "WORKING-STORAGE" in mods["CBEXPORT"]["reason"]  # a ready program with a patch says so
    r = client.post("/api/modules", files={"file": ("online1.cbl", CICS, "text/plain")})
    assert r.status_code == 400 and r.json()["error"] == "invalid_input" and "CICS" in r.json()["message"]
    mods = {m["id"]: m for m in client.get("/api/modules").json()["modules"]}
    assert mods["ONLINE1"]["status"] == "unsupported" and "CICS" in mods["ONLINE1"]["reason"]
    # its source can still be read, but nothing that needs to run it is allowed
    assert "EXEC CICS" in client.get("/api/modules/ONLINE1/source").json()["source"]
    for call in (lambda: client.post("/api/modules/ONLINE1/analyze"), lambda: client.post("/api/modules/ONLINE1/generate"),
                 lambda: client.get("/api/modules/ONLINE1/tests"),
                 lambda: client.post("/api/modules/ONLINE1/parity", json={"translation": "correct"}),
                 lambda: client.post("/api/modules/ONLINE1/parity/suggest-fix", json={"translation": "bug"})):
        r = call()
        assert r.status_code == 400 and r.json()["error"] == "invalid_input" and "cannot run here" in r.json()["message"]
    assert client.get("/api/modules/NOPE/source").json()["error"] == "not_found"


def test_screen_urls_serve_the_app_and_api_404s_stay_json(client, tmp_path, monkeypatch):
    dist = tmp_path / "web" / "dist"
    dist.mkdir(parents=True)
    (dist / "index.html").write_text("<div id=root></div>")
    monkeypatch.setattr(main, "ROOT", tmp_path)
    r = client.get("/generate")
    assert r.status_code == 200 and "root" in r.text
    assert client.get("/api/nope").json()["error"] == "not_found"


HELLO_SRC = (b"       IDENTIFICATION DIVISION.\n       PROGRAM-ID. %s.\n       PROCEDURE DIVISION.\n"
             b"           DISPLAY 'HI'.\n           STOP RUN.\n")


def _upload(client, name, data):
    return client.post("/api/modules", files={"file": (name, data, "text/plain")})


def test_upload_named_like_the_bundled_sample_is_rejected(client):
    r = _upload(client, "mine.cbl", HELLO_SRC % b"CBACT04C")
    assert r.status_code == 400 and r.json()["error"] == "invalid_input"
    assert "bundled CardDemo program" in r.json()["message"]


def test_upload_with_null_bytes_or_too_big_is_rejected(client):
    r = _upload(client, "a.cbl", bytes(range(256)) * 4)
    assert r.json()["error"] == "invalid_input" and "not a text" in r.json()["message"]
    big = HELLO_SRC % b"BIG" + (b"      * " + b"x" * 70 + b"\n") * 14000
    r = _upload(client, "big.cbl", big)
    assert r.status_code == 400 and "larger than 1 MB" in r.json()["message"]


@pytest.mark.skipif(shutil.which("cobc") is None, reason="needs GnuCOBOL")
def test_upload_accepts_latin1_comments(client):
    data = HELLO_SRC % b"LAT1" + "      * caf\xe9\n".encode("latin-1")
    r = _upload(client, "lat1.cbl", data).json()
    assert "no files" in r["message"]  # decoded and compiled; it just has nothing to test



def test_upload_saved_as_ready_earlier_is_reported_unsupported(client):
    from engine import db
    client.get("/api/modules")
    db.execute("INSERT INTO modules (id, name, source_path, copy_dir, status, reason) VALUES ('OLD','OLD','','','ready','')")
    assert next(m for m in client.get("/api/modules").json()["modules"] if m["id"] == "OLD")["status"] == "unsupported"


def test_load_another_bundled_program_and_read_its_patched_source(client):
    assert client.post("/api/modules", json={"sample": "cbtrn02c"}).json() == {"module_id": "CBTRN02C", "status": "ready"}
    src = client.get("/api/modules/CBSTM03A/source").json()["source"].split("\n")
    assert src[265][6] == "*" and "PSA-BLOCK" in src[265]  # line 266, commented out by the compatibility patch
    assert client.post("/api/modules", json={"sample": "COSGN00C"}).json()["status"] == "ready"  # runs on the CICS stand-in
    r = client.post("/api/modules", json={"sample": "CBSTM03B"})
    assert r.status_code == 400 and "CBSTM03A" in r.json()["message"]


def test_report_shows_only_the_requested_modules_evaluation(client, monkeypatch):
    for mid in ("CBACT04C", "CBTRN02C"):  # both are in the committed eval/results.json
        r = client.get(f"/api/modules/{mid}/report").json()
        assert {x["source"] for x in r["rows"]} == {"sample_data", "baseline", "legacyguard"}
        assert {x["module"] for x in r["rows"] + r["runs"]} == {mid} and r["runs"]
    monkeypatch.setattr(main, "_eval_results", lambda: {"modules": [{"module": "CBACT04C", "rows": []}], "rows": [1], "runs": [1]})
    other = client.get("/api/modules/CBTRN02C/report").json()
    assert other["rows"] == [] and other["runs"] == [] and other["available"] is False and other["jobs"] == []


# A small batch program of the user's own: reads PEOPLE (inline FD), writes ADULTS (record from a copybook).
MINE_SRC = b"""       IDENTIFICATION DIVISION.
       PROGRAM-ID. MINE01.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT IN-F ASSIGN TO PEOPLE ORGANIZATION IS SEQUENTIAL
               FILE STATUS IS WS-S1.
           SELECT OUT-F ASSIGN TO ADULTS ORGANIZATION IS SEQUENTIAL
               FILE STATUS IS WS-S2.
       DATA DIVISION.
       FILE SECTION.
       FD IN-F.
       01 IN-REC.
          05 IN-NAME PIC X(10).
          05 IN-AGE  PIC 9(3).
       FD OUT-F.
       COPY ADULTREC.
       WORKING-STORAGE SECTION.
       01 WS-S1 PIC XX.
       01 WS-S2 PIC XX.
       PROCEDURE DIVISION.
           OPEN INPUT IN-F OUTPUT OUT-F
           PERFORM UNTIL WS-S1 NOT = '00'
               READ IN-F
               IF WS-S1 = '00' AND IN-AGE >= 18
                   MOVE IN-NAME TO OUT-NAME
                   WRITE OUT-REC
               END-IF
           END-PERFORM
           CLOSE IN-F OUT-F
           STOP RUN.
"""
ADULTREC = b"""       01 OUT-REC.
          05 OUT-NAME PIC X(10).
"""


@pytest.mark.skipif(shutil.which("cobc") is None, reason="needs GnuCOBOL")
def test_upload_of_a_batch_program_with_its_copybook_runs(client):
    from runner import genrun, programs
    r = client.post("/api/modules", files=[("file", ("mine01.cbl", MINE_SRC, "text/plain")),
                                           ("copybooks", ("ADULTREC.cpy", ADULTREC, "text/plain"))])
    assert r.json() == {"module_id": "MINE01", "status": "ready"}, r.json()
    p = programs.spec("MINE01")
    assert p.inputs == ["PEOPLE"] and p.outputs == ["ADULTS"]
    assert [f.name for f in p.layout("ADULTS")] == ["OUT-NAME"]  # from the uploaded copybook
    out = genrun.run("MINE01", {"PEOPLE": ["ANN       030", "BOB       012", "CY        018"]})
    assert out["rc"] == 0 and [x.rstrip() for x in out["ADULTS"]] == ["ANN", "CY"] and out["lines_hit"]
    assert client.post("/api/modules", json={"sample": "mine01"}).json() == {"module_id": "MINE01", "status": "ready"}
    row = next(m for m in client.get("/api/modules").json()["modules"] if m["id"] == "MINE01")
    assert row["status"] == "ready" and "generated inputs" in row["reason"]


@pytest.mark.skipif(shutil.which("cobc") is None, reason="needs GnuCOBOL")
def test_upload_says_what_is_missing(client):
    no_cpy = client.post("/api/modules", files={"file": ("mine02.cbl", MINE_SRC.replace(b"MINE01", b"MINE02"), "text/plain")})
    assert no_cpy.status_code == 400 and "ADULTREC" in no_cpy.json()["message"]
    calls = MINE_SRC.replace(b"MINE01", b"MINE03").replace(b"           STOP RUN.", b"           CALL 'NOTHERE'\n           STOP RUN.")
    r = client.post("/api/modules", files=[("file", ("mine03.cbl", calls, "text/plain")),
                                           ("copybooks", ("ADULTREC.cpy", ADULTREC, "text/plain"))])
    assert r.status_code == 400 and "NOTHERE" in r.json()["message"]
    using = MINE_SRC.replace(b"MINE01", b"MINE04").replace(b"       PROCEDURE DIVISION.\n", b"       LINKAGE SECTION.\n       01 LS-X PIC X.\n       PROCEDURE DIVISION USING LS-X.\n")
    r = client.post("/api/modules", files=[("file", ("mine04.cbl", using, "text/plain")),
                                           ("copybooks", ("ADULTREC.cpy", ADULTREC, "text/plain"))])
    assert r.status_code == 400 and "PROCEDURE DIVISION USING" in r.json()["message"]


def test_demo_switches_need_the_debug_flag(client, monkeypatch):
    monkeypatch.delenv("LG_DEBUG", raising=False)
    r = client.post("/api/settings", json={"replay_mode": True})
    assert r.status_code == 400 and "LG_DEBUG" in r.json()["message"]
    h = client.get("/api/health").json()
    assert h["replay_mode"] is False and h["debug"] is False
    monkeypatch.setenv("LG_DEBUG", "1")
    assert client.post("/api/settings", json={"replay_mode": True}).json()["replay_mode"] is True


def test_health_names_the_backend(client, monkeypatch):
    h = client.get("/api/health").json()
    assert h["backend"] == "Gemini"
    monkeypatch.setattr(main.config, "LOCAL", True)
    monkeypatch.setenv("LG_OLLAMA_URL", "https://example.com")
    h = client.get("/api/health").json()
    assert h["backend"] == "Ollama" and "not this machine" in h["backend_problem"]


def test_an_io_failure_test_can_be_written_by_hand_and_is_left_out_of_parity(client):
    url = "/api/modules/CBACT02C/tests"
    assert "IO_FAULT" in client.post(url, json={"inputs": {"IO_FAULT": "NOPE READ 30"}}).json()["message"]
    t = client.post(url, json={"inputs": {"IO_FAULT": "CARDFILE CLOSE 30"}}).json()
    client.patch(f"/api/tests/{t['id']}", json={"decision": "accept"})
    r = client.post("/api/modules/CBACT02C/parity", json={"translation": "correct"})
    assert r.status_code == 400 and "no file operations" in r.json()["message"]


@pytest.mark.skipif(shutil.which("cobc") is None, reason="needs GnuCOBOL")
def test_bugs_in_the_cobol_and_the_smallest_input(client, monkeypatch):
    import functools
    from runner import cobol_mutate
    monkeypatch.setattr(cobol_mutate, "score", functools.partial(cobol_mutate.score, limit=4))
    url = "/api/modules/COUSR01C/cobol-mutation"
    assert client.post(url).json()["error"] == "invalid_input"  # no accepted tests yet
    t = client.post("/api/modules/COUSR01C/tests", json={"inputs": {"SCREEN": [{"KEY": "ENTER"}, {"KEY": "PF3"}]}}).json()
    client.patch(f"/api/tests/{t['id']}", json={"decision": "accept"})
    first, second = client.post(url).json(), client.post(url).json()
    assert 0 < first["mutants"] < second["mutants"] and second["tests"] == 1  # it goes on where it stopped
    rep = client.get("/api/modules/COUSR01C/report").json()
    assert rep["cobol_mutation"]["mutants"] == second["mutants"]
    assert "stand-in" in rep["assumptions"][0] and not any("Batch programs only" in a for a in rep["assumptions"])
    assert "Batch programs only" in client.get("/api/modules/CBACT04C/report").json()["assumptions"][0]
    assert client.post("/api/modules/COUSR01C/parity/smallest", json={"translation": "correct"}).status_code == 400  # nothing differs
    pack = client.get("/api/modules/COUSR01C/test-pack")
    assert pack.headers["content-type"] == "application/zip" and pack.content[:2] == b"PK"
    assert client.get("/api/modules/CBACT04C/test-pack").json()["error"] == "invalid_input"  # nothing accepted yet
    lost = client.post("/api/modules/COUSR01C/lost-digits").json()
    assert lost["tests"] == 1 and lost["lost"] == [] and client.get("/api/modules/COUSR01C/report").json()["lost_digits"] == lost
    other = client.post("/api/modules/COUSR01C/drift").json()
    assert other["tests"] == 1 and len(other["settings"]) == 4
    t = client.post("/api/modules/COBSWAIT/tests", json={"inputs": {"SYSIN": [{"PARM-VALUE": "ABC"}]}}).json()
    client.patch(f"/api/tests/{t['id']}", json={"decision": "accept"})
    small = client.post("/api/modules/COBSWAIT/parity/smallest", json={"translation": "bug"}).json()
    assert small["inputs"] == {"SYSIN": [{"PARM-VALUE": "ABC"}]} and small["diff"]["field"] == "return code"
    r = client.post("/api/modules/COBSWAIT/parity/smallest", json={"translation": "correct"}).json()
    assert r["error"] == "invalid_input" and "nothing to make smaller" in r["message"]
    new = client.post("/api/modules/COBSWAIT/parity/fresh", json={"translation": "correct"}).json()
    assert new["tests_passed"] == new["tests_run"] == 40 and new["smallest"] is None
    new = client.post("/api/modules/COBSWAIT/parity/fresh", json={"translation": "bug"}).json()
    assert new["tests_passed"] < 40 and new["smallest"]["diff"]["field"] == "return code"
    kept = client.post("/api/modules/COBSWAIT/tests", json={"inputs": new["smallest"]["inputs"]}).json()
    client.patch(f"/api/tests/{kept['id']}", json={"decision": "accept"})  # the difference can be kept as a test
    again = client.post("/api/modules/COBSWAIT/parity", json={"translation": "bug"}).json()
    assert kept["id"] in {d["test_id"] for d in again["diffs"]}


def test_the_other_languages_are_listed_and_only_known_ones_run(client):
    from runner import languages
    listed = client.get("/api/modules/CBACT04C/languages").json()["languages"]
    assert [i["name"] for i in listed] == ["Java", "TypeScript", "Go", "Rust", "C", "C++", "C#"]
    assert [i["id"] for i in client.get("/api/modules/COSGN00C/languages").json()["languages"]] == list(languages.LANGS)
    traced = client.get("/api/modules/COSGN00C/trace?translation=correct&language=rust")
    if not languages.missing_tool("rust", "COSGN00C"):
        assert traced.json()["translation"]["file"].endswith("cosgn00c.rs") and len(traced.json()["translation"]["mappings"]) > 5
    r = client.post("/api/modules/CBACT04C/parity", json={"translation": "bug", "language": "perl"})
    assert r.status_code == 400 and "python, java" in r.json()["message"]
    t = client.post("/api/modules/CBACT04C/tests", json={"inputs": {"TCATBALF": [
        {"TRANCAT-ACCT-ID": "1", "TRANCAT-TYPE-CD": "01", "TRANCAT-CD": "1", "TRAN-CAT-BAL": "1000.40"}]}, "target_arm": "", "rationale": "rounding"}).json()
    client.patch(f"/api/tests/{t['id']}", json={"decision": "accept"})
    assert client.post("/api/modules/CBACT04C/parity/suggest-fix", json={"translation": "bug", "language": "c"}).status_code == 400
    if languages.missing_tool("c"):
        return
    assert client.post("/api/modules/CBACT04C/parity", json={"translation": "correct", "language": "c"}).json()["diffs"] == []
    bug = client.post("/api/modules/CBACT04C/parity", json={"translation": "bug", "language": "c"}).json()
    assert (bug["translation"], bug["language"]) == ("bug", "c")
    assert ("12.50", "12.51") in [(d["expected"], d["actual"]) for d in bug["diffs"]]
    small = client.post("/api/modules/CBACT04C/parity/smallest", json={"translation": "bug", "language": "c"}).json()
    assert small["records"] < small["records_before"] and small["diff"]["field"] == "TRAN-AMT"
    assert client.post("/api/modules/CBACT04C/parity/fresh", json={"translation": "correct", "language": "c"}).json()["diffs"] == []
