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
    faults = db.query("SELECT target_arm, status, provenance FROM tests WHERE round=0")
    assert {f["target_arm"] for f in faults} == {"B06.else", "B08.else", "B10.else", "B12.else", "B14.else"}
    assert all(f["status"] == "verified" and "fault-injection" in f["provenance"] for f in faults)
    assert any(l.startswith(tuple("0123456789")) and "Fault injection: 5 tests" in l for l in job["log"])
    assert job["rounds"][0]["round"] == 0 and job["rounds"][0]["verified"] == 5
