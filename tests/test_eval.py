"""Tests for multi-module baseline and eval.py (mocked runner so no cobc is needed)."""
import json
import shutil

import pytest

import eval as eval_mod
from engine import analyze, baseline, config, db, gemini_client as gc, loop
from runner import coverage, parity, programs
from runner import mutate, shrink
from tests.fakes import fake_gemini


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "OPENAI_BACKEND", False)
    monkeypatch.setattr(config, "LOCAL", False)
    monkeypatch.setattr(gc, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(gc, "sleep", lambda s: None)
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    monkeypatch.setattr(analyze, "OUT", tmp_path / "analysis.json")
    monkeypatch.setattr(eval_mod, "OUT", tmp_path / "eval")
    monkeypatch.setenv("LG_REPLAY", "0")
    monkeypatch.setenv("LG_SIMULATE_429", "0")
    gc._client = fake_gemini
    yield
    gc._client = None


def test_baseline_schema_and_prompt_come_from_the_programs_own_files():
    schema, out_prop, out_key, fields = baseline.schema_for("CBACT01C")
    assert out_prop == "expected_outputs" and out_key == "OUTFILE" and "OUT-ACCT-ID" in fields
    assert list(schema["properties"]["tests"]["items"]["properties"]["inputs"]["properties"]) == ["ACCTFILE"]
    assert "OUTFILE output records" in baseline.prompt("CBACT01C")
    assert baseline.schema_for("CBACT02C")[2:] == ("stdout", ["line"])  # writes no file: its DISPLAY lines are guessed
    assert "DISPLAY output lines" in baseline.prompt("CBACT02C")
    assert "CBACT04C" in baseline.prompt("CBACT04C") and baseline.schema_for("CBACT04C")[1] == "expected_transact"


@pytest.mark.skipif(shutil.which("cobc") is None, reason="needs GnuCOBOL")
@pytest.mark.parametrize("mid", ["CBACT02C", "CBACT01C", "CSUTLDTC"])
def test_every_source_really_runs_for_other_programs(mid, monkeypatch):
    """Nothing about the runner is mocked: a program name lost on the way would fail here."""
    monkeypatch.setattr(analyze, "out_path", lambda m: analyze.OUT.with_name(m + ".json"))
    gc._client = lambda model, prompt, schema: (
        {"tests": [{"description": "sample", "inputs": {}, "expected_outputs": [{"line": "?"}]}]}
        if "Write 10 unit tests" in prompt else {}, 1, 1)
    r = {x["source"]: x for x in eval_mod.evaluate(1, [mid])["runs"]}
    assert all(x["ok"] for x in r.values()), r
    assert r["baseline"]["wrong_expected"] > 50 and r["baseline"]["line_pct"] == r["sample_data"]["line_pct"] > 0
    assert r["legacyguard"]["arm_pct"] >= r["sample_data"]["arm_pct"] and r["legacyguard"]["parity"]["correct_passed"] == r["legacyguard"]["parity"]["tests"]


def test_discover_modules_and_translations(monkeypatch):
    monkeypatch.setattr(programs, "catalog", lambda: [
        {"id": "CBACT04C", "status": "ready", "reason": ""},
        {"id": "CBACT01C", "status": "ready", "reason": ""},
        {"id": "CBIMPORT", "status": "unsupported", "reason": "Uses unsupported clause"},
    ])
    sup, unsup = eval_mod.discover_modules()
    assert sup == ["CBACT04C", "CBACT01C"]
    assert unsup == [{"module": "CBIMPORT", "status": "unsupported", "reason": "Uses unsupported clause"}]

    assert eval_mod.discover_modules(["cbact01c"])[0] == ["CBACT01C"]
    with pytest.raises(ValueError, match="NOPE"):
        eval_mod.discover_modules(["NOPE"])

    monkeypatch.setattr(parity, "TRANSLATIONS", {
        "CBACT04C": {"correct": "m1", "bug": "b1"},
        "CBACT01C": {"correct": "m2", "bug_sign": "b2", "bug_trunc": "b3"},
    })
    assert eval_mod.module_translations("CBACT04C") == ("correct", ["bug"])
    assert eval_mod.module_translations("CBACT01C") == ("correct", ["bug_sign", "bug_trunc"])


def test_baseline_run_counts_wrong_fields(monkeypatch):
    fake_res = {"rc": 0, "stdout": "", "TRANSACT": ["R1"], "ACCTFILE": [],
                "duration_ms": 5, "lines_hit": [10], "executable": [10, 11], "arms_hit": ["B01.then"]}
    monkeypatch.setattr(baseline, "run_test", lambda files, module: fake_res)
    monkeypatch.setattr(baseline, "encode_inputs", lambda inp, mid: {"TCATBALF": ["REC"]})
    monkeypatch.setattr(baseline, "decode_outputs", lambda r, mid: {"TRANSACT": [
        {"TRAN-ID": "2022071800000001", "TRAN-TYPE-CD": "01", "TRAN-CAT-CD": "1",
         "TRAN-SOURCE": "System", "TRAN-DESC": "Interest", "TRAN-AMT": "12.50", "TRAN-CARD-NUM": "4000"}
    ]})
    out = baseline.run()
    assert out["module"] == "CBACT04C"
    assert out["line_pct"] == 50.0 and out["fields_guessed"] == 7 and out["fields_wrong"] > 0


def test_evaluate_multi_module_writes_reports_and_keeps_failures(tmp_path, monkeypatch):
    monkeypatch.setattr(mutate, "score", lambda *a: {"caught": 0, "mutants": 0})
    monkeypatch.setattr(shrink, "smallest", lambda *a, **k: None)
    monkeypatch.setattr(programs, "catalog", lambda: [
        {"id": "CBACT04C", "status": "ready", "reason": ""},
        {"id": "CBACT01C", "status": "ready", "reason": ""},
        {"id": "CBIMPORT", "status": "unsupported", "reason": "REDEFINES"},
    ])
    monkeypatch.setattr(eval_mod, "analyze", lambda mid: gc.call_json(
        "analyze", f"analyze {mid}", {}, "gemini-flash-latest"))
    monkeypatch.setattr(eval_mod, "run_test", lambda files, module="CBACT04C": {
        "rc": 0, "stdout": "", "TRANSACT": [], "ACCTFILE": [], "duration_ms": 10,
        "lines_hit": [1, 2], "executable": [1, 2, 3, 4], "arms_hit": ["B01.then"],
    })
    monkeypatch.setattr(loop, "record_run", lambda *a, **k: {"run_id": "R0001", "outputs": {}})
    monkeypatch.setattr(coverage, "summary", lambda hit, arms, exe, all_arms: {
        "line_pct": 50.0, "arm_pct": 50.0, "lines_total": 4, "lines_hit": 2,
        "arms_total": 2, "arms_hit": 1, "uncovered_arms": ["B01.else"],
    })
    monkeypatch.setattr(baseline, "run", lambda module="CBACT04C": (
        (_ for _ in ()).throw(gc.GeminiUnavailable("HTTP 429"))
        if module == "CBACT01C"
        else {"line_pct": 60.0, "arm_pct": 55.0, "wrong_pct": 25.0, "fields_wrong": 2, "fields_guessed": 8}
    ))

    def fake_loop_run(job, quiet):
        db.execute("INSERT INTO tests (id, module, job_id, round, target_arm, rationale, inputs, status)"
                   " VALUES (?,?,?,?,?,?,?,?)",
                   (db.next_id("tests", "id", "T", 3), job["module"], job["job_id"], 1,
                    "B01.then", "ok", json.dumps({"TCATBALF": [{"TRANCAT-ACCT-ID": 1}]}), "verified"))
        tid = db.query("SELECT id FROM tests ORDER BY id DESC LIMIT 1")[0]["id"]
        db.execute("INSERT INTO runs (run_id, test_id, source, rc, duration_ms, outputs, lines_hit, arms_hit)"
                   " VALUES (?,?,?,?,?,?,?,?)",
                   (db.next_id("runs", "run_id", "R", 4), tid, "legacyguard", 0, 5,
                    json.dumps({"_raw": {"TRANSACT": [], "ACCTFILE": []}}), "[1,2]", '["B01.then"]'))
        return {**job, "status": "done", "round": 2, "stop_reason": "plateau",
                "line_pct": 80.0, "arm_pct": 75.0}

    monkeypatch.setattr(loop, "run", fake_loop_run)
    monkeypatch.setattr(eval_mod, "encode_inputs", lambda inp, mid: {"TCATBALF": ["REC"]})
    monkeypatch.setattr(parity, "TRANSLATIONS", {
        "CBACT04C": {"correct": "c1", "bug": "b1"},
        "CBACT01C": {"correct": "c2", "bug_1": "b2", "bug_2": "b3"},
    })
    monkeypatch.setattr(parity, "check", lambda tr, cases, mod: {
        "translation": tr, "tests_run": len(cases),
        "tests_passed": len(cases) if tr == "correct" else 0,
        "diffs": [] if tr == "correct" else [{"test_id": "T001", "field": "F", "expected": "1", "actual": "2"}],
        "note": "Evidence within the tested inputs.",
    })

    res = eval_mod.evaluate(runs_per_source=2)
    json_path = tmp_path / "eval" / "results.json"
    md_path = tmp_path / "eval" / "results.md"
    assert json_path.exists() and md_path.exists()
    data = json.loads(json_path.read_text())
    assert [m["module"] for m in data["modules"]] == ["CBACT04C", "CBACT01C"]
    assert data["unsupported"][0]["module"] == "CBIMPORT"
    cb1_base = next(r for r in data["module_rows"] if r["module"] == "CBACT01C" and r["source"] == "baseline")
    assert cb1_base["failed_runs"] == 2
    cb1_lg = next(r for r in data["module_rows"] if r["module"] == "CBACT01C" and r["source"] == "legacyguard")
    assert cb1_lg["bugs_caught"] == 2 and cb1_lg["bugs_total"] == 2
    assert len(data["runs"]) == 12  # 2 modules * 3 sources * 2 runs
    md = md_path.read_text()
    assert "## Results by module" in md and "CBACT01C" in md and "CBIMPORT" in md and "GeminiUnavailable" in md
    assert "## Cost and time per module" in md
    assert sum(1 for line in md.splitlines() if line.startswith("| CBACT0") and line.count("|") == 6) == 2


def test_evaluate_works_on_429_using_replay_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(mutate, "score", lambda *a: {"caught": 0, "mutants": 0})
    monkeypatch.setattr(shrink, "smallest", lambda *a, **k: None)
    # First warm the cache cleanly, then force LG_SIMULATE_429=1 to prove cache fallback works end-to-end.
    monkeypatch.setattr(programs, "catalog", lambda: [{"id": "CBACT04C", "status": "ready", "reason": ""}])
    monkeypatch.setattr(eval_mod, "analyze", lambda mid: gc.call_json("analyze", "p-analyze", {}, "gemini-flash-latest"))
    monkeypatch.setattr(eval_mod, "run_test", lambda files, module: {
        "rc": 0, "stdout": "", "TRANSACT": [], "ACCTFILE": [], "duration_ms": 5,
        "lines_hit": [1], "executable": [1, 2], "arms_hit": ["B01.then"],
    })
    monkeypatch.setattr(loop, "record_run", lambda *a, **k: {"run_id": "R0001", "outputs": {}})
    monkeypatch.setattr(coverage, "summary", lambda hit, arms, exe, all_arms: {
        "line_pct": 50.0, "arm_pct": 50.0, "lines_total": 2, "lines_hit": 1,
        "arms_total": 2, "arms_hit": 1, "uncovered_arms": ["B01.else"],
    })
    monkeypatch.setattr(baseline, "run", lambda module="CBACT04C": (
        gc.call_json("baseline", "p-baseline", {}, "gemini-flash-lite-latest"),
        {"line_pct": 50.0, "arm_pct": 50.0, "wrong_pct": 10.0, "fields_wrong": 1, "fields_guessed": 10},
    )[1])
    monkeypatch.setattr(loop, "run", lambda job, quiet: (
        gc.call_json("generate", "p-generate", {}, "gemini-flash-lite-latest"),
        {**job, "status": "done", "round": 1, "stop_reason": "plateau", "line_pct": 75.0, "arm_pct": 75.0},
    )[1])
    monkeypatch.setattr(parity, "check", lambda tr, cases, mod: {
        "translation": tr, "tests_run": 0, "tests_passed": 0, "diffs": [], "note": "ok",
    })

    eval_mod.evaluate(runs_per_source=1)
    monkeypatch.setenv("LG_SIMULATE_429", "1")
    res = eval_mod.evaluate(runs_per_source=1)
    assert all(r["ok"] for r in res["runs"])
    assert any(r["cached_calls"] > 0 for r in res["runs"])


def test_parity_for_job_uses_unverified_tests_that_ran(monkeypatch):
    # A test that missed its named arm still has a GnuCOBOL golden output, so it counts as evidence.
    for tid, status in (("T001", "verified"), ("T002", "unverified"), ("T003", "unverified")):
        db.execute("INSERT INTO tests (id, module, job_id, inputs, status) VALUES (?,?,?,?,?)",
                   (tid, "CBACT04C", "J1", "{}", status))
    for rid, tid in (("R1", "T001"), ("R2", "T002")):  # T003 never ran
        db.execute("INSERT INTO runs (run_id, test_id, rc, outputs) VALUES (?,?,?,?)",
                   (rid, tid, 0, json.dumps({"_raw": {"TRANSACT": []}})))
    monkeypatch.setattr(eval_mod, "encode_inputs", lambda inp, mid: {})
    seen = []
    monkeypatch.setattr(parity, "check", lambda tr, cases, mod: seen.append(
        [c["test_id"] for c in cases]) or {"tests_run": len(cases), "tests_passed": len(cases), "diffs": []})
    assert eval_mod.parity_for_job("J1")["tests"] == 2 and seen[0] == ["T001", "T002"]


def test_the_summary_adds_up_bugs_and_changes_over_the_modules():
    row = lambda m, caught, noticed: {"module": m, "source": "legacyguard", "ok": True, "line_pct": 100.0, "arm_pct": None,
                                      "parity": {"bugs_caught": caught, "bugs_total": 1}, "mutation": {"caught": noticed, "mutants": 10}}
    s = eval_mod.summarize([row("A", 1, 7), row("B", 0, 3)])[-1]
    assert (s["bugs_caught"], s["bugs_total"], s["changes_noticed"], s["changes_tried"]) == (1, 2, 10, 20) and s["arm_pct"] is None
