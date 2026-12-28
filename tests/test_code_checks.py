"""Static remarks on a translation, and the prompts that ask for the same things."""
import json
from pathlib import Path

import pytest

from engine import analyze, code_checks, config, db, generate, translate
from engine import suggest_fix as sf
from runner import coverage, programs, trace

LOAN = translate.example_source("loan")
GOOD = '''# TRACE: COBOL L40-L58 (ONE-LOAN)
def pay(amount):
    return (amount / 3).quantize(CENT, rounding=ROUND_DOWN) % LIMIT
'''


def rules(lang, code, source=LOAN, mid=None):
    return [(r["rule"], r["line"]) for r in code_checks.check(lang, code, source, mid)]


def test_a_careful_translation_gets_no_remark():
    assert rules("python", GOOD) == []


@pytest.mark.parametrize("lang,line,rule", [
    ("python", "x = round(a, 2)", "rounding"), ("python", "x = a.quantize(CENT, rounding=ROUND_HALF_UP)", "rounding"),
    ("python", "x = a.quantize(CENT)", "rounding"), ("python", "x = float(a)", "decimal"),
    ("java", "double x = a;", "decimal"), ("java", "x.setScale(2, RoundingMode.HALF_UP);", "rounding"),
    ("typescript", "const x = Math.round(a);", "rounding"), ("go", "var x float64 = a", "decimal"), ("rust", "let x: f64 = a;", "decimal"),
    ("c", "double x = a;", "decimal"), ("cpp", "x = std::round(a);", "rounding"), ("csharp", "x = Math.Round(a, 2);", "rounding"), ("javascript", "x = a.toFixed(2)", "rounding")])
def test_each_language_is_read_for_rounding_and_floating_point(lang, line, rule):
    mark = "#" if lang == "python" else "//"
    assert rules(lang, f"{mark} TRACE: COBOL L40-L58 (ONE-LOAN)\n{line} {mark} round( float double\ny = 7 % 5") == [(rule, 2)]


def test_words_in_comments_and_strings_do_not_count():
    assert rules("python", GOOD + "# round(x) float(y)\nprint('round(x) float(y)')\n") == []


def test_rounding_is_fine_where_the_cobol_rounds():
    cobol = LOAN.replace("COMPUTE INTEREST =", "COMPUTE INTEREST ROUNDED =")
    assert rules("python", GOOD + "z = a.quantize(CENT, rounding=ROUND_HALF_UP)\n", cobol) == []


def test_lost_leading_digits_and_trace_comments():
    assert rules("python", GOOD.replace(" % LIMIT", "")) == [("size", None)]
    assert rules("python", "x = 7 % 5") == [("trace", None)]
    bad = GOOD + "# TRACE: COBOL L900-L901 (ONE-LOAN)\na = 1\n# TRACE: COBOL L40-L40 (NO-SUCH)\nb = 1\n"
    assert rules("python", bad) == [("trace", 5), ("trace", 7)]
    text = programs.patched_source("CBACT04C")
    wrong = "# TRACE: COBOL L10-L12 (1300-COMPUTE-INTEREST)\nx = 7 % 5"
    assert "1300-COMPUTE-INTEREST is lines 462-470" in code_checks.check("python", wrong, text, "CBACT04C")[0]["text"]


def test_the_planted_rounding_bug_is_noticed_and_the_correct_translation_is_not():
    text = programs.patched_source("CBACT04C")
    root = Path(__file__).resolve().parent.parent / "translations"
    assert rules("python", (root / "cbact04c.py").read_text(encoding="utf8"), text, "CBACT04C") == []
    assert {r for r, _ in rules("python", (root / "cbact04c_bug.py").read_text(encoding="utf8"), text, "CBACT04C")} == {"rounding", "decimal"}


def test_dead_code_is_named_so_that_nobody_tidies_it_up():
    assert code_checks.dead_notes(coverage.module_arms("CBACT04C"))[0].startswith("COBOL line 220 never runs. ")


def test_the_conversion_prompt_numbers_the_cobol_and_sets_the_rules():
    p = translate.translate_prompt("cobol", "python", LOAN)
    for part in ("  40 ONE-LOAN.", "ROUND_DOWN", "# TRACE: COBOL L<start>-L<end> (<PARAGRAPH>)", "At end of file", "leading\n  digits"):
        assert part in p, part
    assert "RoundingMode.DOWN" in translate.translate_prompt("cobol", "java", LOAN) and "// TRACE" in translate.repair_prompt("cobol", "java", LOAN, "x", "y")
    assert "TRACE" not in translate.translate_prompt("java", "python", "class Main {}")


# --- the prompt for test inputs ------------------------------------------------------------------------------------

@pytest.fixture
def plan(monkeypatch, tmp_path):
    monkeypatch.setattr(analyze, "OUT", tmp_path / "a.json")
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    monkeypatch.setattr(analyze, "call_json", lambda *a, **k: {"paragraphs": [], "arms": [], "files": []})
    return lambda mid: analyze.analyze(mid=mid)


def test_the_way_to_an_arm_goes_through_the_performs(plan):
    a, src = plan("CBACT04C"), programs.patched_source("CBACT04C")
    default = next(b for b in a["branches"] if b["line"] == 452)  # in 1200-A, performed by 1200, performed by the main loop
    way = generate.way_to(a, src, default["arms"][0]["id"])
    assert way.index("line 189") < way.index("`DISCGRP-STATUS") and generate.way_to(a, src, "B99.then") == ""


def test_the_prompts_aim_at_uncovered_lines_and_the_usual_traps(plan):
    for mid, build in (("CBACT04C", generate.build_prompt), ("CBTRN02C", lambda *x: generate.build_prompt_for("CBTRN02C", *x))):
        a = plan(mid)
        p = build(a, [a["branches"][0]["arms"][0]["id"]], [], [455, 456, 457, 220])
        for part in ("COBOL lines no test has run yet: 220, 455-457", "third decimal", "one unit below it", "end of file", "largest value"):
            assert part in p, part


def test_a_suggested_fix_is_told_which_statements_made_the_value():
    diff = {"test_id": "T1", "file": "TRANSACT", "record": 0, "field": "TRAN-AMT", "expected": "12.50", "actual": "12.51"}
    text = sf.statements_behind("CBACT04C", [diff], [{"test_id": "T1", "lines_hit": list(range(1, 653))}])
    assert "line 464 COMPUTE WS-MONTHLY-INT" in text and "no ROUNDED" in text
    assert text in sf.build_prompt("x", "y", [diff], behind=text) and sf.statements_behind("CBACT04C", [], []) == ""


def test_the_hint_only_speaks_when_the_values_show_it():
    step = {"cobol_lines": [464, 465], "steps": [{"cobol_lines": [464, 465], "code": "COMPUTE A = B / 1200"}]}
    d = lambda a, b: {"expected": a, "actual": b}
    assert trace.hint(d("12.50", "12.51"), step) and trace.hint(d("-6.25", "-6.26"), step)
    for a, b in (("12.50", "12.49"), ("12.50", "13.50"), ("12.50", "12.5"), ("A", "B"), ("12.50", None)):
        assert trace.hint(d(a, b), step) is None
    rounded = {**step, "steps": [{"cobol_lines": [464, 465], "code": "COMPUTE A ROUNDED = B / 1200"}]}
    assert trace.hint(d("12.50", "12.51"), rounded) is None


def test_a_job_a_restart_cut_short_is_not_running_for_ever(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from api import main
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    db.execute("INSERT INTO jobs (job_id, module, status) VALUES ('J0007','CBACT04C','running')")
    c = TestClient(main.app)
    j = c.get("/api/jobs/J0007").json()
    assert j["status"] == "failed" and "restarted" in j["error"]
    assert c.get("/api/modules/CBACT04C/jobs").json()["jobs"][0]["status"] == "failed"
