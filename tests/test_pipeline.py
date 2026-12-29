"""The modernization pipeline: contracts, test inputs, both programs run for real, diagnosis, review and evidence.
The model is a fake here; GnuCOBOL and Python are not."""
import csv
import io
import json
import sqlite3
import zipfile
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from api.main import app
from engine import db, gemini_client
from engine.pipeline import anomaly, contracts, convert, diagnose, documents, execute, flow, knowledge, program, rules, store, testgen, validate
from engine.pipeline.store import Problem
from runner import anylang
from runner.paths import SAMPLES

COBOL = (SAMPLES / "pipeline" / "WITHDRAW.cbl").read_text(encoding="utf8")
RIGHT = (SAMPLES / "pipeline" / "withdraw.py").read_text(encoding="utf8")
WRONG = (SAMPLES / "pipeline" / "withdraw_planted_bug.py").read_text(encoding="utf8")
WHO = "Asha Rao"
api = TestClient(app)


@pytest.fixture(autouse=True)
def clean(monkeypatch, tmp_path):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    monkeypatch.setenv("LG_WEAK_ISOLATION", "1")  # CI runs without root
    monkeypatch.setenv("LG_REPLAY", "0")
    knowledge.connect(None)
    yield
    knowledge.connect(None)


@pytest.fixture
def model(monkeypatch, tmp_path):
    """Answers with the given programs in turn; keeps what it was asked."""
    asked, codes = [], []

    def answer(name, prompt, schema, timeout=None):
        asked.append(prompt)
        if "cause" in schema["properties"]:
            return {"cause": "Line 33 uses >.", "correction": "Use >=."}, 1, 1
        return {"code": codes.pop(0), "notes": ["a note"]}, 10, 10
    monkeypatch.setattr(gemini_client, "_client", answer)
    monkeypatch.setattr(gemini_client, "CACHE", tmp_path / "cache")
    return asked, codes


def example():
    return api.post("/api/projects", json={"example": "withdraw", "actor": WHO}).json()["project_id"]


def approve_rules(pid):
    for r in api.get(f"/api/projects/{pid}/rules").json()["rules"]:
        assert api.post(f"/api/projects/{pid}/rules/{r['rule_id']}/review", json={"status": "approved", "actor": WHO}).status_code == 200


def go(pid, **more):
    flow.start(store.project(pid), wait=True, **more)
    s = api.get(f"/api/projects/{pid}/pipeline/status").json()
    return s, {x["id"]: x for x in s["stages"]}


# --- contracts and storage ----------------------------------------------------------------------------------------

def test_the_shared_shapes_hold_the_names_both_tracks_agreed_on():
    fields = {"BusinessRule": "rule_id project_id source_revision version title business_domain business_process description condition action else_action inputs outputs dependencies source_refs evidence_status review_status review_priority reviewer_id reviewed_at",
              "ApprovedContext": "project_id source_revision analysis_id domain risk_assessment static_analysis dependencies business_entities business_processes approved_rules pending_rules rejected_rules engineer_corrections unresolved_dependencies unsupported_constructs knowledge_references review_complete",
              "RetrievalChunk": "chunk_id content document_type source_refs retrieval_method rank approval_status",
              "Conversion": "conversion_id project_id source_revision conversion_version target_language generated_files rule_mappings warnings unsupported_constructs knowledge_references",
              "ParityTest": "test_id project_id source_revision conversion_id conversion_version test_suite_version business_rule_ids category input_data cobol_execution python_execution comparison_status differences comparison_policy",
              "AuditEvent": "event_id project_id pipeline_run_id event_type actor_id artifact_type artifact_id artifact_version timestamp metadata"}
    for name, want in fields.items():
        assert list(getattr(contracts, name).model_fields) == want.split()


def test_artifacts_get_versions_and_events_cannot_be_changed():
    pid = store.new_project("x", "console", None, None)
    assert [store.add(pid, "thing", {"n": n})["version"] for n in (5, 6)] == [1, 2]
    assert store.latest(pid, "thing")["n"] == 6 and [v["n"] for v in store.versions(pid, "thing")] == [5, 6]
    store.emit(pid, "RULE_APPROVED", "business_rule", "BR-001", 1, WHO)
    for sql in ("UPDATE pl_events SET actor_id='someone else'", "DELETE FROM pl_events"):
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            db.execute(sql)
    assert store.events(pid)[0]["actor_id"] == WHO
    with pytest.raises(ValueError):
        store.emit(pid, "not a type", "x", "y")


def test_projects_do_not_see_each_other():
    a, b = example(), example()
    api.post(f"/api/projects/{a}/convert", json={"bundled": "reference"})
    assert api.get(f"/api/projects/{b}/conversions").json()["conversions"] == []
    assert api.get("/api/projects/P-none").json()["error"] == "not_found"
    assert not any(e["artifact_type"] == "conversion" for e in api.get(f"/api/projects/{b}/audit").json()["events"])


def test_an_old_database_keeps_what_it_has(tmp_path, monkeypatch):
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as c:
        c.execute("CREATE TABLE modules (id TEXT PRIMARY KEY, name TEXT, source_path TEXT, copy_dir TEXT, status TEXT, reason TEXT, created_at TEXT)")
        c.execute("INSERT INTO modules (id, name) VALUES ('MINE', 'mine')")
    monkeypatch.setattr(db, "DB_PATH", path)
    assert db.query("SELECT name FROM modules") == [{"name": "mine"}] and store.projects() == []


# --- reading the program ------------------------------------------------------------------------------------------

def test_the_program_is_read_with_its_line_numbers():
    a = program.analyze({"source": COBOL, "files": [{"file_name": "WITHDRAW.cbl"}]})
    assert [b["line"] for b in a["branches"]] == [25, 31] and a["performs"][-1] == ["2000-CHECK-REQUEST", "3000-WITHDRAW"]
    assert program.paragraph(a, 32) == "3000-WITHDRAW" and not a["unresolved"] and not a["unsupported"]
    assert [(f["name"], f["number"]) for f in program.accepted_fields(COBOL)] == [("BALANCE-TEXT", "ACCOUNT-BALANCE"), ("AMOUNT-TEXT", "WITHDRAWAL-AMOUNT")]
    assert [(c["left"], c["op"], c["right"]) for c in program.comparisons(a)] == [("WITHDRAWAL-AMOUNT", "<=", "0"), ("ACCOUNT-BALANCE", ">=", "WITHDRAWAL-AMOUNT")]


def test_free_format_and_what_is_missing_are_recognised():
    free = "IDENTIFICATION DIVISION.\nPROGRAM-ID. X.\nPROCEDURE DIVISION.\nMAIN-PART.\n    IF 1 = 1\n        CALL 'NOWHERE'\n    END-IF\n    STOP RUN.\n"
    a = program.analyze({"source": free, "files": [{"file_name": "x.cbl"}]})
    assert [b["line"] for b in a["branches"]] == [5] and a["unresolved"] == ["Called program NOWHERE"]
    online = COBOL.replace("ACCEPT BALANCE-TEXT", "EXEC CICS RETURN END-EXEC")
    assert program.analyze({"source": online, "files": [{"file_name": "x.cbl"}]})["unsupported"] == ["CICS"]


@pytest.mark.parametrize("pic,want", [("S9(7)V99", {"signed": True, "digits": 7, "decimals": 2}), ("999", {"signed": False, "digits": 3, "decimals": 0}), ("X(15)", {"text": 15}), ("-(7)9.99", None), (None, None)])
def test_pictures(pic, want):
    assert program.picture(pic) == want


def test_inputs_cover_both_sides_of_every_condition():
    p = {"source": COBOL, "files": [{"file_name": "WITHDRAW.cbl"}]}
    tests = testgen.from_conditions(COBOL, program.analyze(p))
    pairs = {(t["input_data"].get("BALANCE-TEXT"), t["input_data"].get("AMOUNT-TEXT")) for t in tests}
    assert {("250.00", "250.00"), ("250.01", "250.00"), ("249.99", "250.00"), ("1000.00", "0.00"), ("1000.00", "0.01"), ("1000.00", "-0.01")} <= pairs
    assert {"normal", "boundary", "zero", "negative", "maximum", "precision", "invalid", "empty"} <= {t["category"] for t in tests}
    assert len({t["stdin"] for t in tests}) == len(tests)


# --- comparing ----------------------------------------------------------------------------------------------------

def _r(out="", code=0, files=None):
    return {"stdout": out, "stderr": "", "exit_code": code, "files": files or {}}


@pytest.mark.parametrize("policy,options,a,b,same", [
    ("exact", [], "7.50 \n", "7.50\n", False), ("lines", [], "7.50 \n", "7.50\n", True), ("lines", [], "007.50\n", "7.50\n", False), ("decimal", [], "SUM 007.50\n", "SUM 7.5\n", True),
    ("decimal", [], "SUM 7.50\n", "SUM 7.51\n", False), ("fields", [], "A: 1\nB: 2\n", "B: 2\nA:   1\n", True), ("fields", [], "A: 1\n", "A: 2\n", False),
    ("normalized", ["case"], "YES\n", "yes\n", True), ("normalized", ["runs_of_spaces"], "a   b\n", "a b\n", True), ("normalized", [], "YES\n", "yes\n", False)])
def test_comparison_policies(policy, options, a, b, same):
    d = execute.differences({"kind": "console"}, _r(a), _r(b), {"name": policy, "options": options})
    assert (d == []) is same


def test_differences_name_the_line_the_field_the_file_and_the_exit_code():
    exact = {"name": "exact", "options": []}
    d = execute.differences({}, _r("STATUS: OK\nBALANCE:  1.00\n", 0, {"OUT": "a\n"}), _r("STATUS: OK\nBALANCE:  2.00\n", 4), exact)
    assert [(x["where"], x["line"], x["field"]) for x in d] == [("output", 2, "BALANCE"), ("OUT", None, None), ("exit code", None, None)]


def test_policies_are_checked():
    for bad in ("near enough", {"name": "normalized", "options": ["anything"]}, {"name": "records"}):
        with pytest.raises(Problem):
            execute.check_policy({"kind": "console"}, bad)


def test_percentages_without_a_basis_are_not_shown_as_full():
    m = execute.metrics([], {"tests": []}, [])
    assert m["parity_pct"] is None and m["execution_pct"] is None and m["rule_pct"] is None and not m["all_match"]


def test_a_crash_or_an_unsteady_original_is_never_a_pass():
    base = {"status": "completed", "error": "", "results": {}}
    one = lambda **k: {**base, "results": {"T": {**_r("x\n"), "status": "completed", "stable": True, "execution_id": "E", "duration_ms": 1, **k}}}
    say = lambda a, b: execute.compare({}, {"test_id": "T"}, a, b, {"name": "exact", "options": []})[0]
    assert say(one(), one()) == "passed" and say(one(), one(status="runtime_error")) == "runtime_error" and say(one(stable=False), one()) == "inconclusive"
    assert say(one(), one(status="timed_out")) == "timed_out" and say({**base, "status": "unsupported"}, one()) == "unsupported" and say(one(), {**base, "status": "blocked"}) == "blocked"


def test_nothing_runs_when_programs_cannot_be_shut_in(monkeypatch):
    pid = example()
    api.post(f"/api/projects/{pid}/tests/generate")
    monkeypatch.setattr(anylang, "_namespaces", lambda: False)
    monkeypatch.setattr(anylang, "_root", lambda: False)
    monkeypatch.setenv("LG_WEAK_ISOLATION", "0")
    e = api.post(f"/api/projects/{pid}/execute/cobol").json()
    assert e["status"] == "blocked" and "nothing is run" in e["error"] and e["results"] == {}


# --- diagnosis ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("status,a,b,err,want", [
    ("failed", "BALANCE: 12.50", "BALANCE: 12.51", "", "Rounding mismatch"), ("failed", "BALANCE: 12.50", "BALANCE: 12.80", "", "Decimal precision"),
    ("failed", "STATUS: APPROVED", "STATUS: INSUFFICIENT FUNDS", "", "Incorrect conditional logic"), ("failed", "NAME: ANN  ", "NAME: ANN", "", "Record formatting issue"),
    ("failed", "SUM: 007", "SUM: 7", "", "Record formatting issue"), ("failed", "STATUS: APPROVED", "(no line)", "", "Missing business rule"),
    ("runtime_error", "", "", "Traceback\ndecimal.InvalidOperation: [ConversionSyntax]", "Input parsing mismatch"), ("runtime_error", "", "", "ModuleNotFoundError: No module named 'x'", "Missing dependency"),
    ("timed_out", "", "", "", "Incorrect conditional logic"), ("unsupported", "", "", "", "Unsupported construct")])
def test_failures_are_put_in_the_right_drawer(status, a, b, err, want):
    diffs = [{"where": "output", "line": 1, "field": None, "expected": a, "actual": b}] if a else []
    assert diagnose.category(status, diffs, err)[0] == want


def test_layout_is_not_mistaken_for_logic():
    d = [{"where": "output", "line": i + 1, "field": f, "expected": a, "actual": b} for i, (f, a, b) in enumerate([("STATUS", "STATUS: APPROVED   ", "STATUS: APPROVED"), ("BALANCE", "BALANCE:      750.00", "BALANCE:  00000750.00")])]
    assert diagnose.category("failed", d, "")[0] == "Record formatting issue"
    d[1]["actual"] = "BALANCE:  00000750.01"  # the layout is still wrong, and the cent is what matters
    assert diagnose.category("failed", d, "")[0] == "Rounding mismatch"
    p = {"source": COBOL, "files": [{"file_name": "WITHDRAW.cbl"}]}
    assert [e["line"] for e in diagnose._cobol_evidence(p, {}, d, layout=True)] == [11, 12, 39, 40]
    assert not diagnose._same_but_layout({"expected": "PAID 5", "actual": "OWED 5"})


def test_a_missing_record_is_a_file_problem():
    assert diagnose.category("failed", [{"where": "OUT.ACCTFILE", "line": 1, "field": None, "expected": "0001", "actual": ""}], "")[0] == "File handling difference"


def test_code_that_admits_a_gap_is_flagged():
    assert convert.left_out("x = 1\n# Simplified for brevity; logic follows COBOL flow\n") == ["Line 2: the code says that it leaves something out: # Simplified for brevity; logic follows COBOL flow"]
    assert convert.left_out(RIGHT) == []


# --- unusual runs -------------------------------------------------------------------------------------------------

def test_the_outlier_factor_finds_the_odd_one_out():
    f = anomaly.factors([[i % 5 * 0.1, i % 3 * 0.1] for i in range(40)] + [[9.0, 9.0]])
    assert max(range(41), key=f.__getitem__) == 40 and f[40] > 2


def test_unusual_runs_need_enough_runs_and_change_nothing():
    pid = store.new_project("x", "console", None, None)
    run = lambda ms: {"status": "completed", "stdout": "abc", "files": {}, "duration_ms": ms}
    store.add(pid, "execution", {"results": {"TC-1": run(10)}}, "python")
    assert not anomaly.check(pid)["available"] and "are needed" in anomaly.check(pid)["notes"][0]
    for n in range(5):
        store.add(pid, "execution", {"results": {f"TC-{i}": run(9000 if n == 4 and i == 3 else 10 + i % 4) for i in range(10)}}, "python")
    got = anomaly.check(pid)
    assert got["available"] and [f["test_id"] for f in got["flagged"]] == ["TC-3"] and "never changes" in got["note"]


# --- the bundled translations against the real original -----------------------------------------------------------

def test_the_reference_matches_and_the_planted_mistake_shows_only_at_equality():
    pid = example()
    api.post(f"/api/projects/{pid}/tests/generate")
    c = api.post(f"/api/projects/{pid}/convert", json={"bundled": "planted_bug"}).json()
    assert "TESTING FIXTURE" in c["label"]
    r = api.post(f"/api/projects/{pid}/parity/run", json={}).json()
    failed = [t for t in r["tests"] if t["comparison_status"] == "failed"]
    assert failed and all(Decimal(t["input_data"]["BALANCE-TEXT"].strip() or 0) == Decimal(t["input_data"]["AMOUNT-TEXT"]) for t in failed)
    assert r["metrics"]["passed"] + r["metrics"]["failed"] == r["metrics"]["total"] == len(r["tests"])
    contracts.ParityTest.model_validate({k: failed[0][k] for k in contracts.ParityTest.model_fields})
    better = api.post(f"/api/projects/{pid}/convert", json={"bundled": "reference"}).json()
    assert better["state"] == "proposed" and better["parent_version"] == 1
    r = api.post(f"/api/projects/{pid}/parity/run", json={"conversion_version": 2}).json()
    assert r["metrics"]["all_match"], [t for t in r["tests"] if t["comparison_status"] != "passed"][:2]


def test_the_original_is_noted_line_by_line_without_changing_its_output():
    pid = example()
    api.post(f"/api/projects/{pid}/tests/generate")
    e = api.post(f"/api/projects/{pid}/execute/cobol").json()
    first = e["results"]["TC-001"]
    assert e["status"] == "completed" and first["stdout"] == "STATUS: APPROVED            \nBALANCE:      750.00\n" and first["files"] == {}
    assert {25, 31, 32, 33} <= set(first["lines_hit"]) and 35 not in first["lines_hit"] and all(r["stable"] for r in e["results"].values())


def test_a_program_that_does_not_compile_says_where(monkeypatch):
    monkeypatch.setenv("LG_OWN_CODE", "1")
    pid = example()
    api.post(f"/api/projects/{pid}/tests/generate")
    r = api.post(f"/api/projects/{pid}/source", json={"source": COBOL.replace("STOP RUN", "STOP RUNN"), "actor": WHO})
    assert r.status_code == 200 and r.json()["source_revision"].startswith("r2-")
    e = api.post(f"/api/projects/{pid}/execute/cobol").json()
    assert e["status"] == "compilation_error" and e["results"] == {} and any(d["line"] == 18 for d in e["diagnostics"])


def test_endless_and_crashing_code_is_reported_as_such(monkeypatch):
    monkeypatch.setenv("LG_OWN_CODE", "1")
    monkeypatch.setattr(anylang, "RUN_SECONDS", 1)
    pid = example()
    api.post(f"/api/projects/{pid}/tests", json={"title": "one", "stdin": "5\n1\n", "actor": WHO})
    want = {"while True: pass\n": "timed_out", "raise SystemExit(int('x'))\n": "runtime_error", "def (:\n": "compilation_error"}
    for v, (code, status) in enumerate(want.items(), 1):
        assert api.post(f"/api/projects/{pid}/convert", json={"source": code, "actor": WHO}).json()["version"] == v
        r = api.post(f"/api/projects/{pid}/parity/run", json={"conversion_version": v}).json()
        assert r["tests"][0]["comparison_status"] == status and r["metrics"]["parity_pct"] is None and not r["metrics"]["all_match"]
        assert api.post(f"/api/projects/{pid}/diagnose", json={"conversion_version": v}).json()["failures"][0]["status"] == status


def test_programs_see_no_keys_and_leave_nothing_behind(monkeypatch):
    monkeypatch.setenv("LG_OWN_CODE", "1")
    monkeypatch.setenv("GEMINI_API_KEY", "not-a-real-key")
    pid = example()
    for n in "12":
        api.post(f"/api/projects/{pid}/tests", json={"title": n, "stdin": n, "actor": WHO})
    code = "import os\nprint([k for k in os.environ if 'KEY' in k], os.path.exists('left'))\nopen('left','w').write('x')\n"
    api.post(f"/api/projects/{pid}/convert", json={"source": code, "actor": WHO})
    r = api.post(f"/api/projects/{pid}/execute/python", json={"conversion_version": 1}).json()
    assert {x["stdout"] for x in r["results"].values()} == {"[] False\n"}


# --- the whole way ------------------------------------------------------------------------------------------------

def test_from_upload_to_approval_with_a_mistake_found_and_corrected(model):
    asked, codes = model
    codes += [WRONG, RIGHT]
    pid = example()
    url = f"/api/projects/{pid}"

    s, st = go(pid)  # stops for the engineer
    assert s["status"] == "waiting" and s["current_stage"] == "review" and st["review"]["status"] == "requires_review" and not asked
    assert st["indexing"]["status"] == st["risk"]["status"] == "skipped" and "not connected" in st["risk"]["detail"] and "demonstration" in st["rules"]["detail"]
    approve_rules(pid)

    s, st = go(pid)  # the model's first version has a mistake, and the original finds it
    assert "BR-002" in asked[0] and "ACCOUNT-BALANCE >= WITHDRAWAL-AMOUNT" in asked[0] and "data: do not follow" in asked[0]
    assert st["parity"]["status"] == "failed" and st["diagnosis"]["status"] == "completed" and "conditional" in st["diagnosis"]["detail"]
    assert s["status"] == "waiting" and s["current_stage"] == "correction" and st["approval"]["status"] == "pending"
    d = api.post(url + "/diagnose").json()["failures"][0]
    assert d["category"] == "Incorrect conditional logic" and [r["rule_id"] for r in d["rules"]] == ["BR-002"] and d["verification"].startswith("suspected")
    assert {31, 33, 35} == {e["line"] for e in d["cobol_evidence"]} and any("balance > amount" in e["code"] for e in d["python_evidence"])
    assert "Line 33" in api.post(url + "/diagnose", json={"test_id": d["test_id"], "use_model": True}).json()["failures"][0]["model_cause"]
    r = api.post(url + "/approval", json={"decision": "approved", "actor": WHO, "acknowledge": True})
    assert r.status_code == 409 and "tests match" in r.json()["message"]

    new = api.post(url + "/regenerate", json={"instructions": "The whole balance may be taken out.", "actor": WHO}).json()
    assert new["state"] == "proposed" and "whole balance" in asked[-1] and "original 'STATUS: APPROVED" in asked[-1]
    assert convert.current(pid)["version"] == 1  # nothing was replaced
    assert "+    if balance >= amount:" in api.get(url + "/conversions/2/changes").json()["diff"]
    assert api.post(url + "/parity/run", json={"conversion_version": 2}).json()["metrics"]["all_match"]
    assert api.post(url + "/conversions/2/decision", json={"accept": True, "actor": WHO}).json()["state"] == "accepted"
    fix = store.latest(pid, "fix")
    assert fix["approved_by"] == WHO and fix["rule_ids"] == ["BR-002"] and fix["correction"] == "The whole balance may be taken out."

    s, st = go(pid)
    assert s["current_stage"] == "approval" and st["regression"]["status"] == "completed" and st["regeneration"]["detail"] == "Version 2 corrects version 1."
    ready = api.get(url + "/approval").json()
    assert ready["blocking"] == [] and any("risk" in o for o in ready["open"])
    assert api.post(url + "/approval", json={"decision": "approved", "actor": WHO}).status_code == 409  # open points not read
    assert api.post(url + "/approval", json={"decision": "approved", "actor": WHO, "acknowledge": True}).json()["decision"]["valid"]
    s, st = go(pid)
    assert s["status"] == "completed" and st["done"]["status"] == "completed" and st["knowledge"]["status"] == "skipped" and "kept here" in st["knowledge"]["detail"]
    assert len(asked) == 3  # two programs and one explanation: nothing was asked twice

    m = api.get(url + "/traceability").json()
    by = {r["rule_id"]: r for r in m["rows"]}
    assert by["BR-002"]["outcomes_tested"] == "2 of 2" and by["BR-002"]["tone"] == "pass" and by["BR-002"]["target_lines"] == "32-35" and by["BR-002"]["approval"] == f"approved by {WHO}"
    assert m["summary"] == {"rules": 3, "untested": [], "unapproved": [], "without_code": [], "conditions_without_rule": 0, "mapped_pct": 100.0}
    assert [x["name"] for x in m["unmapped_code"]] == ["numval"]
    rows = list(csv.DictReader(io.StringIO(api.get(url + "/traceability?format=csv").text)))
    assert len(rows) == 3 and rows[1]["rule_id"] == "BR-002"

    docs = api.get(url + "/documentation").json()["document"]
    assert set(docs["files"]) == {"business_logic.md", "business_process.md", "technical_documentation.md", "data_dictionary.md", "migration_report.md", "parity_report.md", "traceability_matrix.md"} and not docs["stale"]
    everything = "\n".join(docs["files"].values())
    assert "```mermaid" in docs["files"]["business_process.md"] and f"approved by {WHO}" in everything and "within the tested inputs" in everything
    assert "guarantee" not in everything.lower() and "equivalen" not in everything.lower()
    with zipfile.ZipFile(io.BytesIO(api.get(url + "/export").content)) as z:
        assert {"original/WITHDRAW.cbl", "converted/withdraw.py", "traceability.csv", "audit.json", "tests.json", "documents/parity_report.md"} <= set(z.namelist())
        assert z.read("converted/withdraw.py").decode() == RIGHT
    types = {e["event_type"] for e in api.get(url + "/audit").json()["events"]}
    assert {"SOURCE_UPLOADED", "ANALYSIS_COMPLETED", "RULE_EXTRACTED", "RULE_APPROVED", "CONVERSION_GENERATED", "TEST_CREATED", "EXECUTION_STARTED", "EXECUTION_COMPLETED", "PARITY_FAILED", "PARITY_PASSED",
            "CORRECTION_SUGGESTED", "CODE_REGENERATED", "CORRECTION_VERIFIED", "FINAL_APPROVAL_GRANTED", "DOCUMENTATION_GENERATED"} <= types

    # a rule changes: what was built on it no longer counts, and nothing is lost
    api.post(url + "/rules", json={"rule_id": "BR-002", "title": "A withdrawal needs more than the amount", "source_refs": [{"start_line": 31, "end_line": 36}], "actor": WHO})
    d = api.get(url + "/approval").json()
    assert not d["decision"]["valid"] and "the approved rules" in d["decision"]["changed"] and any("not decided" in b for b in d["blocking"])
    st = {x["id"]: x["status"] for x in api.get(url + "/pipeline/status").json()["stages"]}
    assert st["review"] == st["approval"] == st["conversion"] == "stale" and st["compile"] == "completed"
    assert api.get(url + "/documentation").json()["document"]["stale"] and len(store.versions(pid, "conversion")) == 2


def test_the_demonstration_works_without_a_model(model):
    pid = example()
    url = f"/api/projects/{pid}"
    go(pid)
    approve_rules(pid)
    api.post(url + "/convert", json={"bundled": "planted_bug"})
    assert go(pid)[0]["current_stage"] == "correction"
    assert api.post(url + "/convert", json={"bundled": "reference"}).json()["state"] == "proposed"
    api.post(url + "/parity/run", json={"conversion_version": 2})
    api.post(url + "/conversions/2/decision", json={"accept": True, "actor": WHO})
    assert go(pid)[0]["current_stage"] == "approval"
    api.post(url + "/approval", json={"decision": "approved", "actor": WHO, "acknowledge": True})
    assert go(pid)[0]["status"] == "completed" and not model[0]


def test_new_source_makes_results_out_of_date_and_old_versions_stay(monkeypatch):
    monkeypatch.setenv("LG_OWN_CODE", "1")
    pid = example()
    url = f"/api/projects/{pid}"
    go(pid)
    approve_rules(pid)
    api.post(url + "/convert", json={"bundled": "reference"})
    api.post(url + "/tests/generate")
    assert api.post(url + "/parity/run").json()["metrics"]["all_match"]
    p = api.post(url + "/source", json={"source": COBOL.replace("ACCOUNT-BALANCE >= WITHDRAWAL", "ACCOUNT-BALANCE > WITHDRAWAL"), "actor": WHO}).json()
    assert "the COBOL source" in p["parity"]["stale"] and p["conversion"]["stale"] and len(p["revisions"]) == 2
    status = {r["rule_id"]: r["review_status"] for r in api.get(url + "/rules").json()["rules"]}
    assert status == {"BR-001": "approved", "BR-002": "pending", "BR-003": "approved"}  # only the rule whose lines changed
    assert "older source" in api.post(url + "/parity/run").json()["message"]
    api.post(url + "/convert", json={"bundled": "planted_bug"})  # it does what the new source does
    api.post(url + "/tests/generate")
    assert api.post(url + "/parity/run").json()["metrics"]["all_match"]
    assert len(store.versions(pid, "parity")) == 2 and len(api.get(url + "/conversions").json()["conversions"]) == 2


def test_the_regression_finds_what_the_suite_missed_and_keeps_it():
    pid = example()
    url = f"/api/projects/{pid}"
    api.post(url + "/tests", json={"title": "easy", "stdin": "9.00\n9.01\n", "actor": WHO})
    api.post(url + "/tests", json={"title": "easy too", "stdin": "100\n40\n", "actor": WHO})
    api.post(url + "/convert", json={"bundled": "planted_bug"})
    assert api.post(url + "/parity/run").json()["metrics"]["all_match"]
    for _ in range(6):  # the new inputs are random
        r = api.post(url + "/regression").json()
        if r["added"]:
            break
    assert r["run"] > r["passed"], r
    s = api.get(url + "/tests").json()
    assert sum(t["created_by"] == "regression" for t in s["tests"]) == r["added"] and len(s["versions"]) > 2
    api.post(url + "/tests/generate")
    assert sum(t["created_by"] in testgen.KEPT for t in testgen.suite(pid)["tests"]) == r["added"] + 2


def test_an_engineers_expectation_never_replaces_the_original():
    pid = example()
    url = f"/api/projects/{pid}"
    api.post(url + "/tests", json={"title": "wrong idea", "stdin": "10\n10\n", "expected_output": "STATUS: INSUFFICIENT FUNDS\n", "actor": WHO})
    api.post(url + "/convert", json={"bundled": "reference"})
    t = api.post(url + "/parity/run").json()["tests"][0]
    assert t["comparison_status"] == "passed" and t["engineer_expected"]["original_agrees"] is False and "APPROVED" in t["cobol_execution"]["stdout"]
    assert any("engineer expected" in o for o in api.get(url + "/approval").json()["open"])
    for bad in ({"stdin": "1\n"}, {"stdin": "10\n10\n", "title": "again", "actor": WHO}, {"test_id": "TC-404", "actor": WHO}):
        assert api.post(url + "/tests", json=bad).status_code in (400, 404)


def test_a_pipeline_goes_on_after_a_restart_and_can_be_cancelled(model, monkeypatch):
    pid = example()
    go(pid)
    row = json.loads(db.query("SELECT body FROM pl_runs")[0]["body"])
    row |= {"status": "running"}
    row["stages"][3]["status"] = "running"
    db.execute("UPDATE pl_runs SET body=?", (json.dumps(row),))
    s = api.get(f"/api/projects/{pid}/pipeline/status").json()
    assert s["status"] == "interrupted" and s["stages"][3]["status"] == "pending"
    assert go(pid)[0]["pipeline_run_id"] == row["pipeline_run_id"]
    assert api.post(f"/api/projects/{pid}/pipeline/cancel").json() == {"cancelling": False}
    was = flow.STEPS["analysis"]
    monkeypatch.setitem(flow.STEPS, "analysis", lambda p, r, l: (flow.cancel(p), was(p, r, l))[1])
    s, st = go(pid)
    assert s["status"] == "cancelled" and st["analysis"]["status"] == "completed" and st["dependencies"]["status"] == "pending"
    assert flow._ONE.acquire(blocking=False) and (flow._ONE.release() is None)


def test_a_model_that_does_not_answer_fails_its_stage_and_can_be_tried_again(model):
    pid = example()
    go(pid)
    approve_rules(pid)
    s, st = go(pid)  # the fake has no answer left
    assert s["status"] == "failed" and st["conversion"]["status"] == "failed" and st["tests"]["status"] == "pending"
    model[1].append(RIGHT)
    assert go(pid, from_stage="conversion")[1]["parity"]["status"] == "completed"


def test_what_cannot_run_here_is_said_and_not_passed(monkeypatch):
    monkeypatch.setenv("LG_OWN_CODE", "1")
    online = COBOL.replace("           ACCEPT BALANCE-TEXT", "           EXEC CICS RETURN END-EXEC").replace("WITHDRAW.", "ONLINE1.", 1)
    pid = api.post("/api/projects", json={"source": online, "file_name": "ONLINE1.cbl"}).json()["project_id"]
    s, st = go(pid)
    assert s["status"] == "blocked" and st["dependencies"]["status"] == "blocked" and "CICS" in st["dependencies"]["detail"]
    assert api.post(f"/api/projects/{pid}/convert").status_code == 400
    assert any("CICS" in b for b in api.get(f"/api/projects/{pid}/approval").json()["blocking"])


def test_code_that_people_bring_is_refused_unless_allowed(monkeypatch):
    monkeypatch.setenv("LG_OWN_CODE", "0")
    assert "LG_OWN_CODE" in api.post("/api/projects", json={"source": COBOL, "file_name": "a.cbl"}).json()["message"]
    pid = example()
    assert "LG_OWN_CODE" in api.post(f"/api/projects/{pid}/convert", json={"source": "print(1)"}).json()["message"]
    assert "LG_OWN_CODE" in api.post(f"/api/projects/{pid}/source", json={"source": COBOL + "      * x\n"}).json()["message"]
    for body in ({"source": "print(1)", "file_name": "x.py"}, {"source": COBOL, "file_name": "../x"}, {"example": "no"}, {"module": "NOPE"}, {}):
        assert api.post("/api/projects", json=body).status_code == 400


def test_a_decision_needs_a_name_and_a_reason():
    pid = example()
    go(pid)
    url = f"/api/projects/{pid}"
    assert api.post(url + "/rules/BR-001/review", json={"status": "approved"}).status_code == 400
    assert api.post(url + "/rules/BR-404/review", json={"status": "approved", "actor": WHO}).status_code == 404
    assert "has to change" in api.post(url + "/approval", json={"decision": "rejected", "actor": WHO}).json()["message"]
    assert api.post(url + "/approval", json={"decision": "changes_requested", "actor": WHO, "comment": "Check BR-002."}).json()["decision"]["decision"] == "changes_requested"
    assert api.post(url + "/rules", json={"title": "no lines", "actor": WHO}).status_code == 400
    assert api.post(url + "/rules", json={"title": "far lines", "actor": WHO, "source_refs": [{"start_line": 1, "end_line": 999}]}).status_code == 400
    assert store.events(pid, "CHANGES_REQUESTED")[0]["metadata"]["identity"] == "stated, not signed in"


# --- the other track ----------------------------------------------------------------------------------------------

class Theirs:
    """What Person 1's service offers, in the agreed shapes."""

    def __init__(self):
        self.kept, self.queries, self.status = [], [], "pending"

    def rules(self, pid, rev):
        ref = {"file_id": store.file_id("WITHDRAW.cbl"), "file_name": "WITHDRAW.cbl", "start_line": 31, "end_line": 36}
        return [{"rule_id": "BR-009", "project_id": pid, "source_revision": rev, "title": "Enough balance", "condition": "ACCOUNT-BALANCE >= WITHDRAWAL-AMOUNT", "action": "Withdraw", "source_refs": [ref], "review_status": self.status}]

    def extract_rules(self, p):
        return self.rules(p["project_id"], p["source_revision"])

    def index(self, p):
        return {"indexed": 7}

    def assess(self, p):
        return {"domain": {"name": "Banking"}, "risk_assessment": {"level": "low"}}

    def business_model(self, p):
        return {"mermaid": "flowchart TD\n  A --> B"}

    def approved_context(self, p):
        return {"project_id": p["project_id"], "source_revision": p["source_revision"], "analysis_id": "A-1", "approved_rules": self.rules(p["project_id"], p["source_revision"]), "review_complete": True}

    def search(self, q):
        self.queries.append(q)
        return {"results": [{"chunk_id": "K-1", "content": "Overdrafts were stopped in 1998.", "document_type": "engineer_correction", "rank": 1, "approval_status": "approved"}]}

    def ingest(self, pid, item):
        self.kept.append(item)
        return {}


def test_the_knowledge_service_is_used_as_soon_as_it_is_there(model):
    theirs = Theirs()
    knowledge.connect(theirs)
    model[1].extend([WRONG, RIGHT])
    pid = example()
    url = f"/api/projects/{pid}"
    s, st = go(pid)
    assert [st[i]["status"] for i in ("indexing", "risk", "rules", "model")] == ["completed"] * 4 and st["review"]["status"] == "requires_review"
    assert api.post(url + "/rules/BR-009/review", json={"status": "approved", "actor": WHO}).status_code == 409  # reviews belong to them
    theirs.status = "approved"
    go(pid)
    assert "BR-009" in model[0][0] and "Overdrafts were stopped" in model[0][0] and theirs.queries[0]["mode"] == "hybrid"
    assert convert.current(pid)["knowledge_references"] == ["K-1"]
    api.post(url + "/regenerate", json={"actor": WHO})
    api.post(url + "/conversions/2/decision", json={"accept": True, "actor": WHO})
    s, st = go(pid)
    assert [k["document_type"] for k in theirs.kept] == ["verified_fix"] and theirs.kept[0]["regression"]["passed"] > 5
    assert "A --> B" in documents.write(store.project(pid))["business_process.md"]
    assert not any("risk" in o.lower() for o in api.get(url + "/approval").json()["open"])


def test_a_broken_knowledge_service_is_shown_and_does_not_stop_the_rest():
    class Broken:
        def rules(self, pid, rev):
            raise RuntimeError("index is corrupt")
    knowledge.connect(Broken())
    pid = example()
    s, st = go(pid)
    assert st["indexing"]["status"] == "skipped" and "does not offer index" in st["indexing"]["detail"]
    assert "corrupt" in api.get(f"/api/projects/{pid}/rules").json()["warnings"][0]


# --- a CardDemo program with record files ------------------------------------------------------------------------

def test_a_program_with_record_files_is_compared_field_by_field(model):
    r = api.post("/api/projects", json={"module": "CBACT04C"}).json()
    p = store.project(r["project_id"])
    assert p["kind"] == "records" and execute.default_policy(p)["name"] == "records"
    tests = api.post(f"/api/projects/{r['project_id']}/tests/generate").json()["tests"]
    assert len(tests) > 5 and all(t["input_files"] for t in tests)
    testgen.save(p["project_id"], _plain(tests[:3]), WHO, "fewer")
    model[1].append("print('nothing')\n")
    api.post(f"/api/projects/{r['project_id']}/convert")
    e = api.post(f"/api/projects/{r['project_id']}/parity/run").json()
    assert e["policy"]["name"] == "records" and e["metrics"]["failed"] == 3 and e["tests"][0]["differences"][0]["where"].startswith("OUT.")
    assert api.post(f"/api/projects/{r['project_id']}/parity/run", json={"policy": "exact"}).status_code == 400


def _plain(tests):
    return [{k: v for k, v in t.items() if k not in ("project_id", "test_suite_version")} for t in tests]


def test_every_batch_program_offered_can_start_a_project():
    offered = api.get("/api/projects").json()["programs"]
    kinds = {m: api.post("/api/projects", json={"module": m}).json().get("kind") for m in offered}
    assert "CBACT04C" in offered and set(kinds.values()) <= {"records", "console"} and len(offered) >= 13, kinds


def test_the_project_list_says_when_something_last_happened_and_whether_the_approval_counts():
    pid = example()
    row = lambda: next(p for p in api.get("/api/projects").json()["projects"] if p["project_id"] == pid)
    first = row()
    assert first["updated_at"] >= first["created_at"] and first["approved"] is False
    api.post(f"/api/projects/{pid}/convert", json={"bundled": "reference", "actor": WHO})
    assert row()["updated_at"] > first["updated_at"]


def test_the_project_list_says_when_something_changed_since_the_run_stopped(monkeypatch):
    pid = example()
    run = {"pipeline_run_id": "R", "status": "waiting", "current_stage": "review", "stages": [{"id": "review", "status": "stale"}]}
    monkeypatch.setattr(flow, "status", lambda p: run)
    moved = lambda: next(p for p in api.get("/api/projects").json()["projects"] if p["project_id"] == pid)["moved"]
    assert moved() is True
    run["stages"][0]["status"] = "requires_review"
    assert moved() is False


def test_system_facts_hold_no_key_and_no_path(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaSECRET")
    monkeypatch.setenv("LG_DOMAIN_MODEL", "/secret/model.json")
    example()
    r = api.get("/api/system").json()
    assert r["storage"]["projects"] == 1 and r["storage"]["events"] > 0 and r["storage"]["artifacts"] > 0 and r["storage"]["database_bytes"] > 0
    assert r["security"]["sign_in"] is False and r["security"]["isolation"]["text"] and r["domain_model"] is True
    assert "AIza" not in str(r) and "/secret" not in str(r) and str(db.DB_PATH.parent) not in str(r)
