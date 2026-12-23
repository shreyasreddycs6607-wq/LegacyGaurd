import re
from pathlib import Path

from api import report_pdf

PAR = {"passed": 3, "run": 3, "bug_passed": 2, "bug_caught": True}
RES = {"rows": [], "jobs": [], "assumptions": ["Batch programs only"], "mutation": None}
TEST = {"id": "T001", "target_arm": "B01.then", "rationale": "Reaches \u2265 the limit \u2192 abend", "status": "verified", "source": "layout"}


def _spy(monkeypatch):
    """Collects the text each report draws (the PDF itself is compressed)."""
    seen = []
    para, grid, section = report_pdf._Doc.para, report_pdf._Doc.grid, report_pdf._Doc.section
    monkeypatch.setattr(report_pdf._Doc, "para", lambda d, t, bold=False: (seen.append(t), para(d, t, bold))[1])
    monkeypatch.setattr(report_pdf._Doc, "section", lambda d, t: (seen.append(t), section(d, t))[1])
    monkeypatch.setattr(report_pdf._Doc, "grid", lambda d, a, r, w: (seen.extend(str(c) for x in r for c in x), grid(d, a, r, w))[1])
    return seen


def test_module_report_states_every_measure_or_that_it_is_missing(monkeypatch):
    seen = _spy(monkeypatch)
    assert report_pdf.module("CBACT04C", RES, [TEST], PAR).startswith(b"%PDF")  # non-Latin-1 text does not break it
    text = "\n".join(seen)
    assert report_pdf.EVIDENCE in text and "3 of 3" in text and "2 of 3" in text and "planted bug caught" in text
    assert "LegacyGuard (layout)" in text and "- Batch programs only" in text
    assert "No finished test generation" in text and "not been evaluated" in text and "Not run yet." in text


def test_bugs_planted_in_the_cobol_are_listed_with_their_lines(monkeypatch):
    seen = _spy(monkeypatch)
    m = {"caught": 7, "mutants": 8, "of": 90, "tests": 5, "note": "N.",
         "survivors": [{"line": 414, "change": ">= became >", "code": "IF ACCT-EXPIRAION-DATE >= DALYTRAN-ORIG-TS (1:10)"}]}
    report_pdf.module("COSGN00C", {**RES, "cobol_mutation": m}, [TEST], None)
    text = "\n".join(seen)
    assert "7 of 8 copies of COSGN00C" in text and "90 such changes" in text and "414" in seen and ">= became >" in seen


def test_lost_digits_are_listed_with_the_tests_that_show_them(monkeypatch):
    seen = _spy(monkeypatch)
    lost = {"watched": 62, "tests": 9, "lost": [{"line": 464, "code": "COMPUTE WS-MONTHLY-INT = X", "fields": ["WS-MONTHLY-INT"], "tests": ["T007"]}]}
    report_pdf.module("CBACT04C", {**RES, "lost_digits": lost}, [TEST], PAR)
    assert "464" in seen and "T007" in seen and "62 statements were watched" in "\n".join(seen)
    report_pdf.module("CBACT04C", {**RES, "lost_digits": {**lost, "lost": []}}, [TEST], PAR)
    assert "None of the 9 accepted tests" in "\n".join(seen)


def test_a_test_with_no_target_arm_is_not_reported_as_a_miss(monkeypatch):
    seen = _spy(monkeypatch)
    report_pdf.module("CBACT04C", RES, [{**TEST, "target_arm": None, "status": "unverified"}], PAR)
    assert "no" not in seen and seen.count("-") == 2


def test_a_test_names_the_model_that_wrote_it():
    assert report_pdf._author({"source": "gemini", "model": "gemini-3.5-flash"}) == "Gemini" == report_pdf._author({"source": "gemini"})
    assert report_pdf._author({"source": "gemini", "model": "qwen2.5-coder:7b"}) == "qwen2.5-coder:7b"
    assert report_pdf._author({"source": "layout", "model": None}) == "LegacyGuard (layout)"


def test_portfolio_report_separates_what_runs_from_what_does_not(monkeypatch):
    seen = _spy(monkeypatch)
    base = {"line_pct": None, "arm_pct": None, "tests": 0, "accepted": 0, "parity": None, "mutation": None, "reason": ""}
    rows = [{**base, "id": "A", "status": "ready", "tests": 4, "accepted": 3, "parity": PAR, "mutation": {"caught": 5, "mutants": 9}},
            {**base, "id": "E", "status": "ready", "parity": {"error": "boom"}},
            {**base, "id": "B", "status": "unsupported", "reason": "Uses CICS"}]
    base_row = {"source": "baseline", "line_pct": 74.5, "arm_pct": 60.9, "wrong_expected": 100.0, "gemini_calls": 1, "seconds": 2.2, "cost_usd": 0.002}
    ev = {"assumptions": ["Batch programs only"], "modules": [{"module": "A", "rows": [base_row]}]}
    assert report_pdf.portfolio(rows, ev).startswith(b"%PDF")
    assert {"One-shot Gemini baseline", "100.0% of guesses", "- Batch programs only"} <= set(seen)
    assert {"3 of 4", "5 of 9", "could not run", "Uses CICS", "Programs that run on GnuCOBOL (2)"} <= set(seen)


def test_no_python_text_claims_a_guarantee():
    root = Path(__file__).parents[1]
    files = [f for d in ("api", "engine", "runner") for f in (root / d).rglob("*.py")]
    assert [f.name for f in files if re.search(r"guarant|equivalen", f.read_text(encoding="utf-8"), re.I)] == []
