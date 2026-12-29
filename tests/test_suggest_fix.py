"""suggest_fix with a fake Gemini and a fake COBOL golden, so no cobc is needed."""
import re

import pytest

from engine import suggest_fix as sf
from runner.parity import ONLINE, TRANSLATIONS
from tests.helpers import bug_files, starter_tcat

GOOD = {"cause": "round() instead of truncation", "cobol_lines": [1, 99999],
        "original": "round(", "replacement": "float("}


@pytest.fixture
def cases(monkeypatch):
    # golden = what the correct translation outputs; the bug translation then differs
    import translations.cbact04c as ok
    files = {"TCATBALF": starter_tcat()}
    return [{"test_id": "T001", "files": files, "golden": ok.run({**files, **_sample(files)})}]


SMALL = {"inputs": {"TCATBALF": [{"TRAN-CAT-BAL": "1000.40"}]},
         "diff": {"file": "TRANSACT", "field": "TRAN-AMT", "expected": "12.50", "actual": "12.51"}}


@pytest.fixture(autouse=True)
def canned_smallest(monkeypatch):
    """Finding it runs GnuCOBOL many times; tests/test_shrink.py covers that."""
    monkeypatch.setattr(sf, "smallest", lambda *a: SMALL)
    monkeypatch.setattr(sf, "fresh_cases", lambda *a: [])  # runs GnuCOBOL too; tests/test_fresh.py covers that


def _sample(files):
    from runner.paths import INPUT_KEYS, sample_records
    return {k: files.get(k) or sample_records(k) for k in INPUT_KEYS}


def _fake(monkeypatch, reply):
    monkeypatch.setattr(sf, "call_json", lambda *a, **k: reply)


def test_nothing_to_fix(cases):
    assert sf.suggest_fix("correct", cases)["needed"] is False


def test_unsafe_and_unmatched_patches_are_not_applied(cases, monkeypatch):
    assert sf.apply_patch("x = 1", "x = 1", "import os") is None
    assert sf.apply_patch("x = 1", "nope", "y") is None
    assert sf.apply_patch("x = 1", "x", "y") == "y = 1"
    _fake(monkeypatch, {**GOOD, "original": "this text is not in the file"})
    out = sf.suggest_fix("bug", cases)
    assert out["verified"] is False and "exactly once" in out["problem"]


def test_a_patch_may_use_the_machines_exec_and_open_but_not_pythons():
    for ok in ("w.exec('X:1', w['A'])", 'w.open("F", "INPUT")'):
        assert sf.apply_patch("a", "a", ok) == ok
    for bad in ("exec('x')", "open('.env')", "raw.exec('x')", "w.exec(__import__('os'))", "w.open(open('.env').read())"):
        assert sf.apply_patch("a", "a", bad) is None, bad


def test_cited_lines_are_checked_against_source(cases, monkeypatch):
    _fake(monkeypatch, {**GOOD, "original": "this text is not in the file"})
    assert 99999 not in sf.suggest_fix("bug", cases)["cobol_lines"]


def test_good_patch_is_verified_by_rerun(cases, monkeypatch):
    _fake(monkeypatch, {**GOOD, "original": "Decimal(str(round(float(balance * rate) / 1200, 2)))",
                        "replacement": '((balance * rate) / 1200).quantize(Decimal("0.01"), rounding=ROUND_DOWN)'})
    out = sf.suggest_fix("bug", cases)
    assert out["before"]["passed"] == 0 and out["after"]["passed"] == 1 and out["verified"] is True


def test_a_patch_that_only_fits_the_tests_is_not_verified(cases, monkeypatch):
    new = [{**cases[0], "test_id": "new 1", "golden": {**cases[0]["golden"], "rc": 16}}]  # stands in for any other input
    monkeypatch.setattr(sf, "fresh_cases", lambda *a: new)
    _fake(monkeypatch, {**GOOD, "original": "Decimal(str(round(float(balance * rate) / 1200, 2)))",
                        "replacement": '((balance * rate) / 1200).quantize(Decimal("0.01"), rounding=ROUND_DOWN)'})
    out = sf.suggest_fix("bug", cases)
    assert out["after"] == {"passed": 1, "run": 1} and out["fresh"] == {"passed": 0, "run": 1}
    assert out["verified"] is False and "1 of 1 new inputs" in out["problem"]


def test_a_patch_that_crashes_or_never_ends_is_reported(cases, monkeypatch):
    _fake(monkeypatch, {**GOOD, "original": 'PARM_DATE = "2022071800"', "replacement": "PARM_DATE = nowhere"})
    out = sf.suggest_fix("bug", cases)
    assert out["verified"] is False and out["after"] is None and "failed to run: NameError" in out["problem"]
    monkeypatch.setattr(sf, "try_code", lambda *a: {"timed_out": True, "diffs": [], "tests_run": 1, "tests_passed": 0})
    assert "did not finish" in sf.suggest_fix("bug", cases)["problem"]


def test_without_comments_keeps_the_code_and_strings():
    src = '''"""Doc."""\nX = "# not a comment"  # BUG\n\n\ndef f():\n    """Doc."""\n    return X\n'''
    out = sf.without_comments(src)
    assert "Doc" not in out and "BUG" not in out and 'X = "# not a comment"' in out
    ns = {}
    exec(out, ns)
    assert ns["f"]() == "# not a comment"


# program -> (snippet in its planted-bug copy, the right code)
FIXES = {
    "CBACT04C": ("Decimal(str(round(float(balance * rate) / 1200, 2)))",
                 '((balance * rate) / 1200).quantize(Decimal("0.01"), rounding=ROUND_DOWN)'),
    "CBACT02C": ('(format(int(cvv), "03x") if cvv.isdigit() else cvv)', "cvv"),
    "CBACT03C": ("(acct[1:] if acct.isdigit() else acct)", "acct"),
    "CBCUS01C": ('(f"{int(score) / 1.0}" if score.isdigit() else score)', "score"),
    "CBTRN01C": ('card.lstrip("0")', "card"),
    "CBTRN02C": ("limit > temp_bal", "limit >= temp_bal"),
    "CBTRN03C": ("date < end", "date <= end"),
    "CBACT01C": ('debit = pack(num(r, 90, 12, 2, True) or 2525, "SCOMP3", 7, 2)',
                 'debit = debit if num(r, 90, 12, 2, True) else pack(2525, "SCOMP3", 7, 2)'),
    "CBEXPORT": ("abs(num(r, 132, 11, 2, True))", "num(r, 132, 11, 2, True)"),
    "CBIMPORT": ("            unknown += 1\n", """            unknown += 1
            res["ERROUT"].append(f"{STAMP:<26}|{e[0]}|{unpack(e, 27, 'COMP', 4) % 10 ** 7:07d}|"
                                 f"{'Unknown record type encountered':<50}" + " " * 43)
"""),
    "CBSTM03A": ("16, 334, 60, 50", "16, 334, 51, 10"),
    "COBSWAIT": ("0 if parm.isdigit() or not parm else 12", "0"),
    "CSUTLDTC": ("return y % 4 == 0", "return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)"),
}


def planted_change(mid):
    """(what the correct translation says, what the one with the planted bug says)"""
    import ast
    from runner.paths import ROOT
    tree = ast.parse((ROOT / f"translations/{mid.lower()}_bug.py").read_text(encoding="utf8"))
    call = next(n for n in ast.walk(tree) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "planted")
    return tuple(ast.literal_eval(a) for a in call.args[1:])


@pytest.mark.parametrize("mid", TRANSLATIONS)
def test_every_program_with_a_translation_can_be_fixed(mid, monkeypatch):
    import importlib
    files = bug_files(mid)
    seen = files if mid != "CBACT04C" else {**files, **_sample(files)}
    golden = importlib.import_module(TRANSLATIONS[mid]["correct"]).run(seen)
    prompts = []
    replacement, original = planted_change(mid) if mid in ONLINE else FIXES[mid][::-1]
    monkeypatch.setattr(sf, "call_json", lambda task, prompt, *a, **k: prompts.append(prompt) or {
        **GOOD, "original": original, "replacement": replacement})
    path, before = sf.translation_source(mid, "bug")
    out = sf.suggest_fix("bug", [{"test_id": "T1", "files": files, "golden": golden}], mid)
    assert out["before"] == {"passed": 0, "run": 1} and out["after"] == {"passed": 1, "run": 1} and out["verified"] is True, out
    assert out["file"] == path and sf.translation_source(mid, "bug")[1] == before  # nothing was written
    assert re.search(rf"PROGRAM-ID\.[\s\d|:]*{mid}\b", prompts[0])
    sent = prompts[0].split("Python translation:")[1].split("Differences (expected")[0].lower()
    assert not re.search(r"\bbug", sent) and "planted" not in sent  # Gemini is not told the answer


def test_planted_changes_one_snippet_or_refuses():
    from translations import planted
    assert "return limit > temp_bal" in planted("cbtrn02c", "return limit >= temp_bal", "return limit > temp_bal")
    with pytest.raises(ValueError, match="exactly once"):
        planted("cbtrn02c", "no such text", "x")


def test_a_failed_patch_is_retried_once_with_what_went_wrong(cases, monkeypatch):
    good = {**GOOD, "original": FIXES["CBACT04C"][0], "replacement": FIXES["CBACT04C"][1]}
    wrong = {**good, "replacement": "Decimal(0)"}
    prompts, replies = [], [wrong, good]
    monkeypatch.setattr(sf, "call_json", lambda task, prompt, *a: prompts.append(prompt) or replies.pop(0))
    out = sf.suggest_fix("bug", cases)
    assert out["verified"] is True and out["attempts"] == 2
    assert "Do not repeat it" not in prompts[0] and "Remaining differences" in prompts[1] and "Decimal(0)" in prompts[1]
    assert "smallest input" in prompts[1] and "1000.40" in prompts[1] and "smallest input" not in prompts[0]


def test_a_quota_error_on_the_retry_keeps_the_first_result(cases, monkeypatch):
    def reply(*a, n=[]):
        n.append(1)
        if len(n) > 1:
            raise sf.GeminiUnavailable("quota")
        return {**GOOD, "original": "not in the file"}
    monkeypatch.setattr(sf, "call_json", reply)
    out = sf.suggest_fix("bug", cases)
    assert out["verified"] is False and out["attempts"] == 1 and "exactly once" in out["problem"]


def test_a_local_model_can_only_pick_lines_that_exist_once(monkeypatch):
    assert sf._schema("x = 1") is sf.SCHEMA
    monkeypatch.setattr(sf.config, "LOCAL", True)
    assert sf._schema("def f():\n    a = 1\n    b = 2\n\n    b = 2\n")["properties"]["original"]["enum"] == ["def f():", "a = 1"]
    assert "enum" not in sf.SCHEMA["properties"]["original"]
