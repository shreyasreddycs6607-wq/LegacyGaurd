"""Edge-case data for CBACT04C, run on GnuCOBOL and compared with the Python translation.
Each case is a small hand-made data set; the translation must match the COBOL output on every one
(evidence within these inputs, not beyond them)."""
import shutil

import pytest

from engine.generate import encode_inputs
from runner.parity import check
from runner.run import run_test
from tests.helpers import starter_tcat

pytestmark = pytest.mark.skipif(shutil.which("cobc") is None, reason="needs GnuCOBOL (cobc)")


def tcat(acct, bal, typ="01", cat=1):
    return {"TRANCAT-ACCT-ID": acct, "TRANCAT-TYPE-CD": typ, "TRANCAT-CD": cat, "TRAN-CAT-BAL": bal}


def acct(n, bal=100.00, group="DEFAULT"):
    return {"ACCT-ID": n, "ACCT-ACTIVE-STATUS": "Y", "ACCT-CURR-BAL": bal, "ACCT-CREDIT-LIMIT": 5000.00,
            "ACCT-GROUP-ID": group}


def xref(n):
    return {"XREF-CARD-NUM": f"40000000000{n:05d}", "XREF-CUST-ID": n, "XREF-ACCT-ID": n}


def rate(group, pct, typ="01", cat=1):
    return {"DIS-ACCT-GROUP-ID": group, "DIS-TRAN-TYPE-CD": typ, "DIS-TRAN-CAT-CD": cat, "DIS-INT-RATE": pct}


DEFAULT15 = rate("DEFAULT", 15.00)

CASES = {
    "truncation_1000_40_at_15": dict(TCATBALF=[tcat(1, 1000.40)], ACCTFILE=[acct(1)], XREFFILE=[xref(1)], DISCGRP=[DEFAULT15]),
    "negative_balance": dict(TCATBALF=[tcat(1, -500.00)], ACCTFILE=[acct(1)], XREFFILE=[xref(1)], DISCGRP=[DEFAULT15]),
    "negative_truncates_toward_zero": dict(TCATBALF=[tcat(1, -1000.40)], ACCTFILE=[acct(1)], XREFFILE=[xref(1)], DISCGRP=[DEFAULT15]),
    "zero_balance": dict(TCATBALF=[tcat(1, 0.00)], ACCTFILE=[acct(1)], XREFFILE=[xref(1)], DISCGRP=[DEFAULT15]),
    "zero_rate_skips_interest": dict(TCATBALF=[tcat(1, 999.99)], ACCTFILE=[acct(1)], XREFFILE=[xref(1)], DISCGRP=[rate("DEFAULT", 0.00)]),
    "tiny_balance_rounds_to_zero": dict(TCATBALF=[tcat(1, 0.01)], ACCTFILE=[acct(1)], XREFFILE=[xref(1)], DISCGRP=[DEFAULT15]),
    "two_categories_one_account": dict(
        TCATBALF=[tcat(1, 1000.40, "01", 1), tcat(1, 250.55, "01", 2)], ACCTFILE=[acct(1)], XREFFILE=[xref(1)],
        DISCGRP=[DEFAULT15, rate("DEFAULT", 20.00, "01", 2)]),
    "two_accounts": dict(
        TCATBALF=[tcat(1, 1000.40), tcat(2, 333.33)], ACCTFILE=[acct(1), acct(2, 50.00)], XREFFILE=[xref(1), xref(2)],
        DISCGRP=[DEFAULT15]),
    "specific_group_rate": dict(
        TCATBALF=[tcat(1, 1000.40)], ACCTFILE=[acct(1, group="GOLD")], XREFFILE=[xref(1)],
        DISCGRP=[DEFAULT15, rate("GOLD", 9.99)]),
    "unknown_group_falls_back_to_default": dict(
        TCATBALF=[tcat(1, 1000.40)], ACCTFILE=[acct(1, group="NOSUCH")], XREFFILE=[xref(1)], DISCGRP=[DEFAULT15]),
    "missing_default_rate_abends": dict(
        TCATBALF=[tcat(1, 1000.40)], ACCTFILE=[acct(1)], XREFFILE=[xref(1)], DISCGRP=[rate("GOLD", 9.99)]),
    "account_missing_abends": dict(TCATBALF=[tcat(7, 100.00)], ACCTFILE=[acct(1)], XREFFILE=[xref(1)], DISCGRP=[DEFAULT15]),
    "xref_missing_abends": dict(TCATBALF=[tcat(2, 100.00)], ACCTFILE=[acct(2)], XREFFILE=[xref(1)], DISCGRP=[DEFAULT15]),
    "large_balance": dict(TCATBALF=[tcat(1, 9999999.99)], ACCTFILE=[acct(1, 9999999.99)], XREFFILE=[xref(1)], DISCGRP=[DEFAULT15]),
}


@pytest.mark.parametrize("name", CASES)
def test_translation_matches_cobol_on_edge_data(name):
    files = encode_inputs(CASES[name])
    golden = run_test(files)
    # Non-zero rc is a legitimate COBOL outcome (abend) for the error cases; the translation must agree on it.
    r = check("correct", [{"test_id": name, "files": files, "golden": golden}])
    assert r["tests_passed"] == 1, (name, golden["rc"], [(d["field"], d["expected"], d["actual"]) for d in r["diffs"][:3]])


def test_planted_bug_is_caught_by_the_truncation_case():
    files = encode_inputs(CASES["truncation_1000_40_at_15"])
    r = check("bug", [{"test_id": "t", "files": files, "golden": run_test(files)}])
    assert r["tests_passed"] == 0
    d = next(d for d in r["diffs"] if d["field"] == "TRAN-AMT")
    assert (d["expected"], d["actual"]) == ("12.50", "12.51")


def test_records_out_of_key_order_are_all_loaded():
    """The loader once wrote TCATBALF sequentially, so a record below the previous key was silently skipped."""
    rows = starter_tcat()
    a, b = run_test({"TCATBALF": rows}), run_test({"TCATBALF": rows[::-1]})
    assert "SKIP" not in b["stdout"] and a["rc"] == b["rc"] and a["ACCTFILE"] == b["ACCTFILE"]
    assert [t[132:143] for t in a["TRANSACT"]] == [t[132:143] for t in b["TRANSACT"]]
