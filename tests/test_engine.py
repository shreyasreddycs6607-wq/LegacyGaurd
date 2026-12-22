import pytest

from engine import analyze, db, gemini_client as gc, loop
from tests.fakes import fake_gemini


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(gc, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    monkeypatch.setattr(analyze, "OUT", tmp_path / "analysis.json")
    monkeypatch.setenv("LG_REPLAY", "0")
    monkeypatch.setenv("LG_SIMULATE_429", "0")
    gc._client = fake_gemini
    yield
    gc._client = None


def test_analysis_lines_from_parser_and_flags():
    gc._client = lambda m, p, s: ({"paragraphs": [{"name": "1200-GET-INTEREST-RATE", "start": 999, "purpose": "x"}],
                                   "arms": [{"id": "B31.then", "start": 437, "rule": "use DEFAULT"}], "files": []}, 1, 1)
    a = analyze.analyze()
    p = next(p for p in a["paragraphs"] if p["name"] == "1200-GET-INTEREST-RATE")
    assert p["start"] == 415 and p["verified"] is False
    arm = next(x for b in a["branches"] for x in b["arms"] if x["id"] == "B31.then")
    assert arm["verified"] and arm["rule"] == "use DEFAULT"



def test_analysis_missing_line_number_is_not_a_wrong_one():
    gc._client = lambda m, p, s: ({"paragraphs": [{"name": "1200-GET-INTEREST-RATE", "purpose": "x"}],
                                   "arms": [{"id": "B31.then", "rule": "use DEFAULT"},
                                            {"id": "B01.then", "start": 1, "rule": "wrong"}], "files": []}, 1, 1)
    a = analyze.analyze()
    arms = {x["id"]: x["verified"] for b in a["branches"] for x in b["arms"]}
    assert arms["B31.then"] is True and arms["B01.then"] is False
    assert next(p for p in a["paragraphs"] if p["name"] == "1200-GET-INTEREST-RATE")["verified"] is True

def test_loop_raises_coverage_and_logs_bad_records():
    analyze.analyze()
    job = loop.run(quiet=True)
    assert job["status"] == "done", job.get("error")
    assert job["line_pct"] > 67.3
    assert any("Invalid record" in l for l in job["log"])
    statuses = {t["target_arm"]: t["status"] for t in db.query("SELECT * FROM tests")}
    assert statuses["B31.then"] == "verified" and statuses["B22.notfound"] == "verified"
    assert job["gemini_calls"] <= 6
    faults = db.query("SELECT target_arm, status, provenance FROM tests WHERE round=0 AND rationale LIKE '%is missing, so its OPEN fails%'")
    io = db.query("SELECT status FROM tests WHERE inputs LIKE '%IO_FAULT%'")
    assert len(io) >= 10 and all(t["status"] == "verified" for t in io)  # READ, WRITE and CLOSE error arms
    layout_kept = db.query("SELECT status FROM tests WHERE provenance LIKE '%\"layout\"%'")
    assert layout_kept and any("Layout round" in l for l in job["log"])  # boundary records that reached new code
    assert {f["target_arm"] for f in faults} == {"B06.else", "B08.else", "B10.else", "B12.else", "B14.else"}
    assert all(f["status"] == "verified" and "fault-injection" in f["provenance"] for f in faults)
    assert any(l.startswith(tuple("0123456789")) and "Fault injection: 5 tests" in l for l in job["log"])
    assert job["rounds"][0]["round"] == 0 and job["rounds"][0]["verified"] == 5


def test_loop_on_another_program_uses_its_own_files_and_prompt(monkeypatch):
    """CBTRN02C end to end: generic prompt and schema from its FDs, runs on GnuCOBOL, fault tests for its files."""
    monkeypatch.setattr(loop.config, "LAYOUT_ROUND", False)  # with it, no arm is left to ask Gemini about
    seen = []

    def gemini(model, prompt, schema):
        seen.append((prompt, schema))
        if "Return JSON with:" in prompt:
            return {"paragraphs": [], "arms": [], "files": [{"key": "DALYTRAN", "purpose": "daily transactions"}]}, 1, 1
        bad_card = {"DALYTRAN-ID": "T1", "DALYTRAN-TYPE-CD": "01", "DALYTRAN-CAT-CD": 1, "DALYTRAN-AMT": 10.5,
                    "DALYTRAN-CARD-NUM": "9999999999999999", "DALYTRAN-ORIG-TS": "2022-07-18-10.00.00.000000"}
        return {"tests": [{"target_arm": "B20.else", "rationale": "card not in XREF", "inputs": {"DALYTRAN": [bad_card]}}]}, 1, 1

    gc._client = gemini
    job = loop.run(loop.new_job("CBTRN02C"), quiet=True)
    assert job["status"] == "done", job.get("error")
    prompt, schema = seen[-1]
    assert "COBOL batch program CBTRN02C" in prompt and "Purpose: daily transactions" in prompt
    assert set(schema["properties"]["tests"]["items"]["properties"]["inputs"]["properties"]) == {
        "DALYTRAN", "XREFFILE", "ACCTFILE", "TCATBALF"}
    tests = db.query("SELECT * FROM tests WHERE module='CBTRN02C'")
    assert sum(t["round"] == 0 for t in tests) >= 4  # one fault test per file it opens
    run = db.query("SELECT outputs FROM runs r JOIN tests t ON t.id = r.test_id WHERE t.rationale='card not in XREF'")[0]
    out = __import__("json").loads(run["outputs"])
    assert len(out["DALYREJS"]) == 1 and "_undecodable" not in out["DALYREJS"][0]  # the bad card was rejected
    assert job["arm_pct"] > 0 and analyze.out_path("CBTRN02C").exists()
