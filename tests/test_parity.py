import re

import pytest

from runner.parity import check
from runner.run import run_test
from tests.helpers import starter_tcat


@pytest.fixture(scope="module")
def cases():
    files = {"TCATBALF": starter_tcat()}
    g = run_test(files)
    return [{"test_id": "T001", "files": files, "golden": g}]


def test_correct_translation_matches(cases):
    r = check("correct", cases)
    assert r["tests_passed"] == 1, r["diffs"]


def test_bug_translation_caught(cases):
    r = check("bug", cases)
    assert r["tests_passed"] == 0
    d = next(d for d in r["diffs"] if d["field"] == "TRAN-AMT")
    assert (d["expected"], d["actual"]) == ("12.50", "12.51")
    assert "evidence within the tested inputs" in r["note"].lower() and not re.search(r"guarant|equivalen", r["note"], re.I)


@pytest.mark.parametrize("key", ["TCATBALF", "XREFFILE", "DISCGRP", "ACCTFILE", "TRANSACT"])
def test_missing_file_matches_gnucobol_in_both_translations(key):
    from engine.generate import encode_inputs
    from runner.paths import MISSING
    files = encode_inputs({key: MISSING})
    g = run_test(files)
    assert g["rc"] == 16 and g["TRANSACT"] == []
    case = [{"test_id": "F", "files": files, "golden": g}]
    for tr in ("correct", "bug"):
        r = check(tr, case)
        assert r["tests_passed"] == 1, r["diffs"]


def test_a_translation_that_crashes_on_one_test_is_a_difference_not_an_error():
    import types
    mod = types.SimpleNamespace(run=lambda files: 1 / 0)
    r = check("correct", [{"test_id": "T1", "files": {}, "golden": {"rc": 0}}], pymod=mod)
    assert r["tests_passed"] == 0 and r["diffs"][0]["field"] == "(crash)" and "ZeroDivisionError" in r["diffs"][0]["actual"]
