"""Workflow contracts and verification gates; no external model calls or COBOL compiler needed."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from api import main
from engine import config, db, generate, gemini_client, understand
from engine import staged_translation as translate
from runner import parity, programs, staged
from runner.branches import program_map

SOURCE = """       IDENTIFICATION DIVISION.
       PROGRAM-ID. CBACT04C.
       PROCEDURE DIVISION.
       MAIN-LOGIC.
           DISPLAY 'hello'.
           STOP RUN.
"""
CODE = "# COBOL L4-L6: MAIN-LOGIC\ndef run(files):\n    return {'TRANSACT': [], 'ACCTFILE': [], 'rc': 0}\n"
CASES = [{"test_id": "T1", "files": {}, "golden": {"TRANSACT": [], "ACCTFILE": [], "rc": 0}}]


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "OPENAI_BACKEND", False)
    monkeypatch.setattr(config, "LOCAL", False)
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(gemini_client, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(gemini_client, "_client", lambda *a: (_ for _ in ()).throw(AssertionError("Unexpected model call")))
    monkeypatch.setattr(main, "JOBS", {})
    yield
    monkeypatch.undo()  # a test may have replaced spec itself
    programs.spec.cache_clear()  # these tests swap in SOURCE, and a description cached from it must not outlive them


@pytest.mark.parametrize("lo,hi,status", [(4, 6, "verified"), (4, 999, "unverified"),
                                           (None, None, "unverified"), (True, 6, "unverified"), (6, 4, "unverified")])
def test_claim_preserves_parser_and_model_ranges(lo, hi, status):
    out = understand.verify_claim({"kind": "paragraph", "target": "MAIN-LOGIC", "start_line": lo,
                                   "end_line": hi}, program_map(SOURCE), 6)
    assert out["status"] == status
    assert out["start_line"] == lo and out["parser_range"] == {"start_line": 4, "end_line": 6}


def test_business_rule_and_unknown_file_citations():
    pm = program_map(SOURCE)
    rule = {"kind": "business_rule", "target": "MAIN-LOGIC", "start_line": 5, "end_line": 5}
    assert understand.verify_claim(rule, pm, 6)["status"] == "verified"
    assert understand.verify_claim({**rule, "target": "UNKNOWN"}, pm, 6)["status"] == "unverified"
    assert understand.verify_claim({**rule, "kind": "file"}, pm, 6)["status"] == "unverified"


def test_understand_persists_and_restricts_client_code(monkeypatch):
    monkeypatch.setattr(understand.programs, "patched_source", lambda mid: SOURCE)
    monkeypatch.setattr(understand, "call_json", lambda *a: {"summary": "Displays hello", "claims": []})
    result = understand.understand("CBACT04C")
    assert result["summary"] == "Displays hello"
    assert json.loads(db.query("SELECT result FROM understandings")[0]["result"]) == result
    assert result["model"] and result["created_at"] and result["source_sha256"]
    with pytest.raises(ValueError, match="open-source"):
        understand.public_module("CUSTOMER")


def test_traceability_checks_all_blocks_and_bad_ranges():
    assert translate.traceability(CODE, SOURCE)["status"] == "verified"
    assert translate.traceability(CODE.replace("L4-L6", "L4-L999"), SOURCE)["status"] == "unverified"
    assert translate.traceability(CODE.split('\n', 1)[1], SOURCE)["missing_blocks"] == [1]
    assert translate.traceability(CODE.replace("    return", "    if files:\n        return"), SOURCE)["status"] == "unverified"


def test_translation_prompt_contains_layouts_codec_and_rounding():
    prompt = translate.build_prompt("CBACT04C")
    assert "ROUND_DOWN" in prompt and "ROUND_HALF_UP" in prompt and "Decimal" in prompt
    assert "TRANCAT-ACCT-ID" in prompt and "EBCDIC overpunch" in prompt and "run(files)" in prompt


def test_staging_verified_only_with_fresh_tests_and_retrievable(tmp_path, monkeypatch):
    monkeypatch.setattr(translate.programs, "patched_source", lambda mid: SOURCE)
    monkeypatch.setattr(translate, "call_json", lambda *a: {"code": CODE})
    monkeypatch.setattr(translate, "check_code", lambda mid, code, cases: {
        "tests_run": len(cases), "tests_passed": len(cases), "diffs": []})
    monkeypatch.setattr(translate, "fresh_cases", lambda *a, **k: [
        {"test_id": "new", "files": {"ACCTFILE": ["new"]}, "golden": {}}])
    human = Path("translations/cbact04c.py").read_bytes()
    result = translate.translate("CBACT04C", CASES)
    assert result["verified"] and result["attempts"] == 1 and result["fresh"]["tests_run"] == 1
    assert translate.staged_code("CBACT04C", result["id"]) == CODE
    assert Path("translations/cbact04c.py").read_bytes() == human
    saved = db.query("SELECT path FROM generated_translations")[0]["path"]
    assert Path(saved).is_relative_to(tmp_path / "staging")
    with pytest.raises(ValueError, match="No staged"):
        translate.staged_code("CBACT01C", result["id"])
    monkeypatch.setattr(translate.programs, "patched_source", lambda mid: SOURCE + '\n')
    with pytest.raises(ValueError, match="source has changed"):
        translate.staged_code("CBACT04C", result["id"])


def test_no_fresh_evidence_cannot_verify_and_repairs_are_bounded(monkeypatch):
    monkeypatch.setattr(translate.programs, "patched_source", lambda mid: SOURCE)
    prompts = []
    monkeypatch.setattr(translate, "call_json", lambda task, prompt, *a: prompts.append(prompt) or {"code": CODE})
    monkeypatch.setattr(translate, "check_code", lambda mid, code, cases: {
        "tests_run": len(cases), "tests_passed": len(cases), "diffs": []})
    monkeypatch.setattr(translate, "fresh_cases", lambda *a, **k: CASES)  # duplicates are not held out
    result = translate.translate("CBACT04C", CASES)
    assert not result["verified"] and result["attempts"] == 3 and result["fresh"] is None
    assert len(prompts) == 3 and "EXECUTABLE FEEDBACK" in prompts[1]
    assert len(list((db.DB_PATH.parent / "staging").rglob("*.py"))) == 3


def test_failed_parity_sends_diffs_and_small_input_to_repair(monkeypatch):
    monkeypatch.setattr(translate.programs, "patched_source", lambda mid: SOURCE)
    prompts = []
    monkeypatch.setattr(translate, "call_json", lambda task, prompt, *a: prompts.append(prompt) or {"code": CODE})
    monkeypatch.setattr(translate, "check_code", lambda *a: {
        "tests_run": 1, "tests_passed": 0, "diffs": [{"field": "TRAN-AMT", "expected": "12.50", "actual": "12.51"}]})
    monkeypatch.setattr(translate, "smallest", lambda *a, **k: {"records": 4, "inputs": {"ACCTFILE": []}})
    result = translate.translate("CBACT04C", CASES)
    assert not result["verified"] and result["smallest"]["records"] == 4
    assert '12.50' in prompts[1] and '"records": 4' in prompts[1]


def test_translation_rejects_empty_evidence():
    with pytest.raises(ValueError, match="Accept at least"):
        translate.translate("CBACT04C", [])


def test_generated_code_runs_and_reports_return_code_diff():
    assert parity.check_code("CBACT04C", CODE, CASES)["tests_passed"] == 1
    result = parity.check_code("CBACT04C", CODE.replace("'rc': 0", "'rc': 16"), CASES)
    assert result["tests_passed"] == 0 and result["diffs"][0]["field"] == "return code"


def test_generated_code_timeout_and_import_failures():
    assert parity.check_code("CBACT04C", "def run(files):\n    while True: pass", CASES, timeout=.1)["timed_out"]
    assert "problem" in parity.check_code("CBACT04C", "import os\n" + CODE, CASES)
    assert "problem" in parity.check_code("CBACT04C", "raise ValueError('bad import')\n" + CODE, CASES)


def test_worker_cannot_import_filesystem_or_model_clients():
    assert str(staged.allowed_import("decimal").Decimal("1.20")) == "1.20"
    assert not hasattr(staged.allowed_import("runner.copybook", fromlist=("Field",)), "Path")
    assert hasattr(staged.allowed_import("runner.codec"), "codec")
    with pytest.raises(ImportError):
        staged.allowed_import("engine.config")
    with pytest.raises(ValueError):
        staged.validate("def run(files):\n    return files.__class__")
    assert staged.execute({"module": "CBACT04C", "code": CODE, "cases": CASES})["tests_passed"] == 1


@pytest.mark.parametrize("body", [
    "    g = (x for x in [1])\n    return g.gi_frame\n",
    "    try:\n        files['x']\n    except KeyError as e:\n        return e.tb_frame\n",
    "    match files:\n        case dict(__class__=c):\n            return c\n",
])
def test_worker_refuses_routes_to_its_own_modules(body):
    with pytest.raises(ValueError, match="not allowed"):
        staged.validate("def run(files):\n" + body)


def test_translation_prompt_states_worker_rules_and_parm():
    prompt = translate.build_prompt("CBACT04C")
    assert "no classes" in prompt and ", ".join(staged.BUILTINS) in prompt and "gi_" in prompt
    assert "PARM date '2022071800'" in prompt
    assert "PARM date '" not in translate.build_prompt("CBACT01C")


def test_codec_rejection_is_sent_back_in_generation_prompt(monkeypatch):
    monkeypatch.setattr(generate, "call_json", lambda *a: {"tests": [{"target_arm": "B1.then", "inputs": {
        "TCATBALF": [{"TRANCAT-ACCT-ID": 10 ** 20}]}}]})
    tests, errors, _ = generate._ask("test", {}, "CBACT04C", None)
    assert tests == [] and errors and "invalid field value" in errors[0]["problem"]
    prompt = generate.build_prompt({"branches": []}, [], errors)
    assert errors[0]["problem"] in prompt


def test_new_api_contracts_and_registry_errors(monkeypatch):
    client = TestClient(main.app)
    assert client.post("/api/modules/UNKNOWN/understand").status_code == 404
    monkeypatch.setattr(main, "_module", lambda *a: {"status": "ready"})
    monkeypatch.setattr(understand, "understand", lambda mid: {"module": mid, "claims": []})
    assert client.post("/api/modules/CBACT04C/understand").json()["claims"] == []
    monkeypatch.setattr(main, "_parity_cases", lambda mid: CASES)
    monkeypatch.setattr(translate, "translate", lambda mid, cases: {"id": "abc", "verified": False})
    assert client.post("/api/modules/CBACT04C/translate").json()["verified"] is False
    assert client.post("/api/modules/CBACT04C/test", json={"translation_id": 42}).status_code == 400
    assert client.post("/api/modules/CBACT04C/test", json={"unexpected": True}).status_code == 400
    monkeypatch.setattr(main, "threading", SimpleNamespace(Thread=lambda **kwargs: SimpleNamespace(start=lambda: None)))
    response = client.post("/api/modules/CBACT04C/test")
    assert response.status_code == 200 and response.json()["job_id"] in main.JOBS
    assert client.post("/api/modules/CBACT04C/test").status_code == 409


def test_baseline_endpoint_is_read_only_and_module_scoped(monkeypatch):
    monkeypatch.setattr(main, "_module", lambda *a: {})
    monkeypatch.setattr(main, "_eval_results", lambda: {"runs": [
        {"module": "CBACT04C", "source": "sample_data"}, {"module": "OTHER"}]})
    monkeypatch.setattr(main, "_module_tests", lambda mid: [{"id": "T1", "provenance": {"source": "engineer"},
                                                   "target_arm": "B1.then", "status": "verified", "sensitive": True}])
    result = TestClient(main.app).get("/api/modules/CBACT04C/baseline-eval").json()
    assert len(result["runs"]) == 1 and result["available"]
    assert result["tests"][0]["author"] == "human" and result["tests"][0]["claim_vs_run"] == "Verified"


def test_only_the_review_listing_starts_the_review_clock(monkeypatch):
    monkeypatch.setattr(main, "_module", lambda *a: {})
    monkeypatch.setattr(main, "_eval_results", lambda: {"runs": []})
    db.execute("INSERT INTO tests (id, module, round, target_arm, inputs, status, provenance)"
               " VALUES ('T001','CBACT04C',0,'B01.then','{}','verified','{}')")
    client = TestClient(main.app)
    shown = lambda: db.query("SELECT shown_at FROM tests")[0]["shown_at"]
    assert client.get("/api/modules/CBACT04C/baseline-eval").json()["tests"][0]["id"] == "T001"
    assert shown() is None
    assert client.get("/api/modules/CBACT04C/tests").status_code == 200
    assert shown()


def test_field_diffs_mask_clock_fields():
    from runner.codec import encode
    from runner.copybook import layout
    fields = layout("TRANSACT")
    expected = encode(fields, {"TRAN-AMT": "12.50", "TRAN-ORIG-TS": "yesterday"})
    actual = encode(fields, {"TRAN-AMT": "12.51", "TRAN-ORIG-TS": "today"})
    diffs = parity.compare("T1", {"TRANSACT": [expected]}, {"TRANSACT": [actual]})
    assert len(diffs) == 1
    assert (diffs[0]["file"], diffs[0]["record"], diffs[0]["field"]) == ("TRANSACT", 0, "TRAN-AMT")
    assert (diffs[0]["expected"], diffs[0]["actual"]) == ("12.50", "12.51")


def test_shrinker_accepts_staged_evaluator_and_reruns_original(monkeypatch):
    from runner import shrink
    monkeypatch.setattr(shrink.genrun, "compile_copy", lambda *a: None)
    monkeypatch.setattr(shrink.programs, "patched_source", lambda mid: SOURCE)
    monkeypatch.setattr(shrink.programs, "spec", lambda mid: SimpleNamespace(inputs=["INPUT"]))
    monkeypatch.setattr(shrink, "sample_records", lambda *a: [])
    ran = []
    monkeypatch.setattr(shrink, "run_test", lambda files, **kwargs: ran.append(files) or {"rc": 0, "sysout": "COBOL"})
    monkeypatch.setattr(shrink, "_output_keys_for", lambda mid: ["stdout"])
    monkeypatch.setattr(shrink, "_near", lambda *a: None)
    monkeypatch.setattr(shrink, "_emptied", lambda mid, key, files, n, holds: files[key][n])
    monkeypatch.setattr(shrink, "_shown", lambda mid, key, records: records)
    cases = [{"test_id": "T1", "files": {"INPUT": ["irrelevant", "failure"]}, "golden": {}}]
    evaluator = lambda rows: {"diffs": [{"test_id": "T1", "file": "stdout", "field": "line"}]
                              if "failure" in rows[0]["files"]["INPUT"] else []}
    result = shrink.smallest("CBACT04C", "generated", cases, evaluator=evaluator)
    assert result["records_before"] == 2 and result["records"] == 1 and ran


def test_loop_compares_staged_translation_without_changing_review(monkeypatch):
    from engine import loop
    monkeypatch.setattr(loop, "load_analysis", lambda mid: {})
    monkeypatch.setattr(loop.programs, "patched_source", lambda mid: SOURCE)
    monkeypatch.setattr(config, "LAYOUT_ROUND", False)
    monkeypatch.setattr(config, "MUTATION_ROUNDS", 0)
    seen = []
    monkeypatch.setattr(parity, "check_code", lambda mid, code, cases: seen.append(code) or {"tests_run": 0, "tests_passed": 0, "diffs": []})
    job = loop.run(quiet=True, translation_code=CODE)
    assert job["status"] == "done" and seen == [CODE]
    assert job["translation_parity"]["tests_run"] == 0
    assert db.query("SELECT * FROM tests WHERE decision='accepted'") == []


def test_repair_quota_keeps_last_staged_result(monkeypatch):
    monkeypatch.setattr(translate.programs, "patched_source", lambda mid: SOURCE)
    replies = iter([{ "code": CODE }, gemini_client.GeminiUnavailable("quota reached")])

    def answer(*args):
        value = next(replies)
        if isinstance(value, Exception):
            raise value
        return value

    monkeypatch.setattr(translate, "call_json", answer)
    monkeypatch.setattr(translate, "check_code", lambda *a: {"tests_run": 1, "tests_passed": 0, "diffs": [], "problem": "import failed"})
    result = translate.translate("CBACT04C", CASES)
    assert result["attempts"] == 1 and result["repair_error"] == "quota reached"
    assert translate.staged_code("CBACT04C", result["id"]) == CODE and not result["verified"]


def test_compile_failure_is_structured_400_with_line_number(monkeypatch):
    monkeypatch.setattr(main, "_module", lambda *a: {})
    monkeypatch.setattr(main.registry, "get", lambda mid: {"status": "ready"})
    monkeypatch.setattr(main, "build", lambda: (_ for _ in ()).throw(main.CompileError("CBACT04C.cbl:465: syntax error")))
    result = TestClient(main.app).post("/api/modules", json={"sample": "CBACT04C"})
    assert result.status_code == 400
    assert result.json() == {"error": "compile_error", "message": "CBACT04C.cbl:465: syntax error"}
