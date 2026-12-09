"""suggest_fix with a fake Gemini and a fake COBOL golden, so no cobc is needed."""
import pytest

from engine import suggest_fix as sf
from tests.helpers import starter_tcat

GOOD = {"cause": "round() instead of truncation", "cobol_lines": [1, 99999],
        "original": "round(", "replacement": "float("}


@pytest.fixture
def cases(monkeypatch):
    # golden = what the correct translation outputs; the bug translation then differs
    import translations.cbact04c as ok
    files = {"TCATBALF": starter_tcat()}
    return [{"test_id": "T001", "files": files, "golden": ok.run({**files, **_sample(files)})}]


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


def test_cited_lines_are_checked_against_source(cases, monkeypatch):
    _fake(monkeypatch, {**GOOD, "original": "this text is not in the file"})
    assert 99999 not in sf.suggest_fix("bug", cases)["cobol_lines"]


def test_good_patch_is_verified_by_rerun(cases, monkeypatch):
    _fake(monkeypatch, {**GOOD, "original": "Decimal(str(round(float(balance * rate) / 1200, 2)))",
                        "replacement": '((balance * rate) / 1200).quantize(Decimal("0.01"), rounding=ROUND_DOWN)'})
    out = sf.suggest_fix("bug", cases)
    assert out["before"]["passed"] == 0 and out["after"]["passed"] == 1 and out["verified"] is True
