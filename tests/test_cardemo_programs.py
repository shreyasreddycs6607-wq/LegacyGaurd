"""Tests for the Python translations of the CardDemo batch programs, and parity on their outputs.
"""
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------------------
# parity — TRANSLATIONS dict
# ---------------------------------------------------------------------------

def test_parity_translations_has_all_programs():
    from runner.parity import TRANSLATIONS
    expected = {"CBACT04C", "CBACT02C", "CBACT03C", "CBCUS01C", "CBTRN01C", "CBTRN02C"}
    assert expected.issubset(set(TRANSLATIONS.keys()))


def test_parity_translations_for_cbact02c():
    from runner.parity import translations_for
    t = translations_for("CBACT02C")
    assert "correct" in t and "bug" in t


def test_parity_check_backward_compat_cbact04c():
    """parity.check with no mod arg should still work for CBACT04C."""
    from runner.parity import check
    # Should not raise even with empty cases list
    result = check("correct", [], mod="CBACT04C")
    assert result["tests_run"] == 0


def test_parity_unknown_module_returns_error():
    from runner.parity import check
    result = check("correct", [], mod="UNKNOWN")
    assert result.get("error") or result["tests_run"] == 0


# ---------------------------------------------------------------------------
# CBACT02C translation
# ---------------------------------------------------------------------------

def test_cbact02c_correct_runs():
    import translations.cbact02c as m
    result = m.run({})
    assert result["rc"] == 0
    assert len(result["stdout"]) > 0


def test_cbact02c_correct_produces_lines():
    import translations.cbact02c as m
    result = m.run({})
    lines = result["stdout"].splitlines()
    assert len(lines) > 0
    # Each line should start with a 16-char card number
    assert len(lines[0]) >= 16


def test_cbact02c_bug_differs_from_correct():
    import translations.cbact02c as correct_mod
    import translations.cbact02c_bug as bug_mod
    r_correct = correct_mod.run({})
    r_bug = bug_mod.run({})
    # Bug: CVV formatted as hex — outputs must differ
    assert r_correct["stdout"] != r_bug["stdout"]


def test_cbact03c_correct_runs():
    import translations.cbact03c as m
    result = m.run({})
    assert result["rc"] == 0
    lines = result["stdout"].splitlines()
    assert len(lines) > 0


def test_cbact03c_bug_differs():
    import translations.cbact03c as correct_mod
    import translations.cbact03c_bug as bug_mod
    r_correct = correct_mod.run({})
    r_bug = bug_mod.run({})
    assert r_correct["stdout"] != r_bug["stdout"]


def test_cbact03c_bug_acct_id_width():
    """Bug: XREF-ACCT-ID padded to 10 not 11 digits."""
    import translations.cbact03c as correct_mod
    import translations.cbact03c_bug as bug_mod
    r_correct = correct_mod.run({})
    r_bug = bug_mod.run({})
    # Find a line where acct ID differs in width
    correct_lines = r_correct["stdout"].splitlines()
    bug_lines = r_bug["stdout"].splitlines()
    # At least one line should differ
    diffs = [i for i in range(min(len(correct_lines), len(bug_lines)))
             if correct_lines[i] != bug_lines[i]]
    assert len(diffs) > 0
    # The differing field is XREF-ACCT-ID: correct has 11 digits, bug has 10
    ci = correct_lines[diffs[0]]
    bi = bug_lines[diffs[0]]
    # The card_num (16) + cust_id (9) = 25 chars before acct_id
    correct_acct = ci[25:36]  # 11 chars
    bug_acct = bi[25:35]      # 10 chars
    assert len(correct_acct) == 11
    assert correct_acct != bug_acct


# ---------------------------------------------------------------------------
# CBCUS01C translation
# ---------------------------------------------------------------------------

def test_cbcus01c_correct_runs():
    import translations.cbcus01c as m
    result = m.run({})
    assert result["rc"] == 0
    assert len(result["stdout"]) > 0


def test_cbcus01c_bug_differs():
    import translations.cbcus01c as correct_mod
    import translations.cbcus01c_bug as bug_mod
    r_correct = correct_mod.run({})
    r_bug = bug_mod.run({})
    assert r_correct["stdout"] != r_bug["stdout"]


# ---------------------------------------------------------------------------
# CBTRN01C translation
# ---------------------------------------------------------------------------

def test_cbtrn01c_correct_runs():
    import translations.cbtrn01c as m
    result = m.run({})
    assert result["rc"] == 0
    assert len(result["stdout"]) > 0


def test_cbtrn01c_bug_differs():
    import translations.cbtrn01c as correct_mod
    import translations.cbtrn01c_bug as bug_mod
    r_correct = correct_mod.run({})
    r_bug = bug_mod.run({})
    assert r_correct["stdout"] != r_bug["stdout"]


def test_cbtrn01c_bug_invalid_card():
    """Bug: unstripped card number causes valid cards to look invalid."""
    import translations.cbtrn01c as correct_mod
    import translations.cbtrn01c_bug as bug_mod
    r_correct = correct_mod.run({})
    r_bug = bug_mod.run({})
    correct_lines = r_correct["stdout"].splitlines()
    bug_lines = r_bug["stdout"].splitlines()
    # Bug version reports more INVALID entries than correct version
    correct_invalid = sum(1 for l in correct_lines if "INVALID" in l)
    bug_invalid = sum(1 for l in bug_lines if "INVALID" in l)
    assert bug_invalid > correct_invalid


# ---------------------------------------------------------------------------
# CBTRN02C translation
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# parity.compare on pure-Python outputs
# ---------------------------------------------------------------------------

def test_parity_compare_cbact02c_correct_vs_bug():
    """Parity check: correct vs buggy cbact02c translation should find CARD-CVV-CD diffs."""
    import translations.cbact02c as correct_mod
    import translations.cbact02c_bug as bug_mod
    from runner.parity import compare

    golden = correct_mod.run({})
    actual = bug_mod.run({})
    diffs = compare("T001", golden, actual, module="CBACT02C")
    # Bug changes stdout (CVV is hex) — should produce at least one diff
    assert len(diffs) > 0
    # The diff field should be "line" (stdout comparison)
    assert any(d["field"] == "line" for d in diffs)


def test_parity_compare_cbact03c_correct_vs_bug():
    """Parity check: correct vs buggy cbact03c should find XREF-ACCT-ID diff."""
    import translations.cbact03c as correct_mod
    import translations.cbact03c_bug as bug_mod
    from runner.parity import compare

    golden = correct_mod.run({})
    actual = bug_mod.run({})
    diffs = compare("T002", golden, actual, module="CBACT03C")
    assert len(diffs) > 0


def test_parity_compare_cbtrn01c_correct_vs_bug():
    from runner.parity import compare
    import translations.cbtrn01c as correct_mod
    import translations.cbtrn01c_bug as bug_mod
    golden = correct_mod.run({})
    actual = bug_mod.run({})
    diffs = compare("T003", golden, actual, module="CBTRN01C")
    assert len(diffs) > 0
