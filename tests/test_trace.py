"""Line traceability: the outline, the TRACE comments of the translations, and the statements behind a wrong value."""
import shutil
from pathlib import Path

import pytest

from engine import db, loop
from engine.suggest_fix import translation_source
from runner import programs, trace
from runner.parity import TRANSLATIONS
from tests.test_api import client  # noqa: F401  (fixture)

EVERY_LINE = set(range(1, 1000))
needs_cobc = pytest.mark.skipif(shutil.which("cobc") is None, reason="needs GnuCOBOL")


def _diff(file, field, expected="1", actual="2"):
    return {"test_id": "T001", "file": file, "record": 0, "field": field, "expected": expected, "actual": actual}


def test_index_has_exact_lines():
    o = trace.index("CBACT04C")
    lines = programs.patched_source("CBACT04C").split("\n")
    assert o["program_id"] == "CBACT04C"
    assert len(o["paragraphs"]) == 23 and o["paragraphs"][0] == {"name": "PROCEDURE DIVISION", "start": 180, "end": 232}
    for p in o["paragraphs"][1:]:
        assert lines[p["start"] - 1][7:].startswith(p["name"] + ".")
    for c in o["copies"]:
        assert "COPY " + c["name"] in lines[c["line"] - 1] and c["found"]
    assert [s["name"] for s in o["sections"]] == ["INPUT-OUTPUT", "FILE", "WORKING-STORAGE", "LINKAGE"]
    own = next(f for f in o["fields"] if f["name"] == "WS-MONTHLY-INT")
    assert own["pic"] == "S9(09)V99" and "WS-MONTHLY-INT" in lines[own["line"] - 1]
    copied = next(f for f in o["fields"] if f["name"] == "TRAN-AMT")
    assert (copied["copybook"], copied["groups"]) == ("CVTRA05Y", ["TRAN-RECORD"])


def test_every_program_can_be_indexed():
    for m in programs.catalog():
        o = trace.index(m["id"])
        assert o["program_id"] and all(p["start"] <= p["end"] <= o["lines"] for p in o["paragraphs"])
        assert trace.statements(programs.patched_source(m["id"]))


@pytest.mark.parametrize("mid", sorted(TRANSLATIONS))
def test_trace_comments_fit_the_program(mid):
    for which in ("correct", "bug"):
        _, code = translation_source(mid, which)
        assert trace.anchors(code), f"{mid} {which} has no TRACE comment"
        assert trace.bad_anchors(mid, code) == []


def test_an_anchor_covers_its_function_or_block():
    code = "\n".join(["# TRACE: COBOL L464-L465 (1300-COMPUTE-INTEREST)", "def f(x):", "    return x", "", "def g():",
                      "    # TRACE: COBOL L10 (A), L20-L30 (B)", "    a = 1", "    if a:", "        b = 2", "    # TRACE: COBOL L40 (C)", "    c = 3", "d = 4"])
    assert [(a["paragraph"], a["cobol_lines"], a["python_lines"]) for a in trace.anchors(code)] == [
        ("1300-COMPUTE-INTEREST", [464, 465], [2, 3]), ("A", [10, 10], [7, 9]), ("B", [20, 30], [7, 9]), ("C", [40, 40], [11, 11])]
    assert trace.mapped(trace.anchors(code), 20, 20)["paragraph"] == "B" and trace.mapped(trace.anchors(code), 99, 99) is None


def test_problem_with_a_reference():
    o = trace.index("CBACT04C")
    assert trace.problem_with(o, 464, 465, "1300-COMPUTE-INTEREST") is None
    assert "is lines 462-470" in trace.problem_with(o, 10, 12, "1300-COMPUTE-INTEREST")
    assert "652 lines" in trace.problem_with(o, 700, 710) and "no paragraph" in trace.problem_with(o, 1, 2, "NOPE")
    assert trace.paragraph_at(o, 352) == "1050-UPDATE-ACCOUNT"


def test_line_status_marks_a_half_tested_decision():
    src = programs.patched_source("CBACT04C")
    arms = [{"id": "B01.then", "line": 214}, {"id": "B01.else", "line": 214}]
    assert trace.line_status(src, {214, 215}, {214, 215, 220}, {"B01.then"}, arms) == {214: "partial", 215: "covered", 220: "uncovered"}
    assert trace.line_status(src, {214}, {214}, {"B01.then", "B01.else"}, arms) == {214: "covered"}


@pytest.mark.parametrize("mid, diff, lines, paragraph", [
    ("CBACT04C", _diff("TRANSACT", "TRAN-AMT", "12.50", "12.51"), [464, 465], "1300-COMPUTE-INTEREST"),
    ("CBACT04C", _diff("ACCTFILE", "ACCT-CURR-BAL"), [464, 465], "1300-COMPUTE-INTEREST"),
    ("CBACT04C", _diff("TRANSACT", "TRAN-DESC"), [485, 488], "1300-B-WRITE-TX"),
    ("CBACT04C", _diff("TRANSACT", "(record)"), [214, 214], "PROCEDURE DIVISION"),
    ("CBTRN02C", _diff("TRANFILE", "(record)"), [407, 407], "1500-B-LOOKUP-ACCT"),  # its planted bug: > for >= in the limit check
    ("CBTRN02C", _diff("stdout", "line", "TRANSACTIONS REJECTED  :000000001"), [214, 214], "PROCEDURE DIVISION"),
])
def test_behind_finds_the_statement_that_made_the_value(mid, diff, lines, paragraph):
    r = trace.behind(mid, diff, EVERY_LINE)
    assert (r["cobol_lines"], r["paragraph"]) == (lines, paragraph) and r["steps"]


def test_behind_only_uses_statements_the_test_ran():
    assert trace.behind("CBACT04C", _diff("TRANSACT", "TRAN-AMT"), {490})["cobol_lines"] == [490, 490]
    assert trace.behind("CBACT04C", _diff("-", "(crash)"), EVERY_LINE) == {"cobol_lines": None, "paragraph": None, "steps": []}


def test_failures_groups_repeats_and_points_into_the_translation():
    found = trace.anchors(translation_source("CBACT04C", "bug")[1])
    out = trace.failures("CBACT04C", [_diff("TRANSACT", "TRAN-AMT")] * 3, {"T001": EVERY_LINE}, found)
    code = translation_source("CBACT04C", "bug")[1].split("\n")
    assert len(out) == 1 and out[0]["count"] == 3
    a, b = out[0]["python_lines"]
    assert code[a - 1].startswith("def monthly_interest") and "round(" in code[b - 1]


def test_coverage_and_trace_before_any_test(client, monkeypatch):  # noqa: F811
    c = client.get("/api/modules/CBACT04C/coverage").json()
    assert (c["tests"], c["line_pct"]) == (0, None)
    t = client.get("/api/modules/CBACT04C/trace").json()
    assert t["dead"][0]["start"] == 220 and t["dead"][0]["why"]
    assert t["line_status"] == {} and t["failing"] == [] and t["parity"] is None and t["translation"]["mappings"]
    assert client.get("/api/modules/NOPE/trace").status_code == 404
    assert client.get("/api/modules/CBACT04C/trace", params={"translation": "x"}).status_code == 400
    assert client.get("/api/modules/COSGN00C/trace").json()["translation"]["mappings"]
    monkeypatch.delitem(TRANSLATIONS, "COSGN00C")  # a program nobody translated
    assert client.get("/api/modules/COSGN00C/trace").json()["translation"] is None


@needs_cobc
def test_trace_after_a_test_written_by_hand(client):  # noqa: F811
    row = {"TRANCAT-ACCT-ID": 1, "TRANCAT-TYPE-CD": "01", "TRANCAT-CD": 1, "TRAN-CAT-BAL": 1000.40}
    t = client.post("/api/modules/CBACT04C/tests", json={"inputs": {"TCATBALF": [row]}}).json()
    c = client.get("/api/modules/CBACT04C/coverage").json()
    assert (c["tests"], c["by_hand"]) == (1, 1) and c["line_pct"] > 50 and c["arm_pct"] > 30
    client.patch(f"/api/tests/{t['id']}", json={"decision": "accept"})
    r = client.get("/api/modules/CBACT04C/trace", params={"translation": "bug"}).json()
    wrong = next(f for f in r["failing"] if f["field"] == "TRAN-AMT")
    assert (wrong["expected"], wrong["actual"], wrong["cobol_lines"]) == ("12.50", "12.51", [464, 465])
    assert r["line_status"]["464"] == "covered" and r["line_status"]["214"] == "partial" and "uncovered" in r["line_status"].values()
    m = next(m for m in r["translation"]["mappings"] if m["cobol_lines"] == [464, 465])
    assert m["covered_by_tests"] == [t["id"]] and r["translation"]["file"].endswith("cbact04c_bug.py")
    client.patch(f"/api/tests/{t['id']}", json={"decision": "reject"})
    assert client.get("/api/modules/CBACT04C/coverage").json()["tests"] == 0


def test_executable_lines_grow_and_fall_back_to_a_saved_job(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    assert loop.executable_of("CBACT04C") == set()
    db.execute("INSERT INTO jobs (job_id, module, status, snapshot) VALUES ('J1','CBACT04C','done','{\"executable\": [5]}')")
    assert loop.executable_of("CBACT04C") == {5}
    loop.remember_executable("CBACT04C", [7, 9])
    loop.remember_executable("CBACT04C", [9])
    assert loop.executable_of("CBACT04C") == {5, 7, 9}
    assert loop.suite_coverage("CBACT04C")["tests"] == 0


def test_forbidden_words_are_nowhere():
    root = Path(__file__).resolve().parent.parent
    wrong = "guaranteed " + "equivalen"
    for f in [*root.glob("engine/**/*.py"), *root.glob("runner/*.py"), *root.glob("api/*.py"), *root.glob("web/src/**/*.tsx")]:
        for line in f.read_text(encoding="utf8").splitlines():
            assert wrong not in line.lower() or "never" in line.lower(), f"{f.name}: {line.strip()}"
