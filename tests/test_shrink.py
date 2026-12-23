"""The smallest input on which a translation still differs (runner/shrink.py)."""
import shutil

import pytest

from runner import shrink
from runner.run import run_test
from tests.helpers import bug_files


def test_fewer_keeps_only_what_matters_and_never_nothing():
    assert shrink.fewer(list(range(100)), lambda x: 13 in x and 77 in x) == [13, 77]
    assert len(shrink.fewer(list(range(9)), lambda x: True)) == 1


def _case(mid):
    files = bug_files(mid)
    r = run_test(files, module=mid)
    return {"test_id": "T1", "files": files, "golden": {**r, "stdout": r.get("sysout", "")}}


@pytest.mark.skipif(shutil.which("cobc") is None, reason="needs GnuCOBOL")
def test_a_rounding_bug_comes_down_to_one_balance_and_one_rate():
    s = shrink.smallest("CBACT04C", "bug", [_case("CBACT04C")], budget=60)
    assert s["records_before"] > 100 and s["records"] == 4 and s["finished"]
    (balance,), (rate,) = s["inputs"]["TCATBALF"], s["inputs"]["DISCGRP"]
    assert balance["TRAN-CAT-BAL"] == "1000.40" and rate["DIS-INT-RATE"] == "15.00"
    assert (s["diff"]["expected"], s["diff"]["actual"]) == ("12.50", "12.51")
    assert s["near"] == {"file": "TCATBALF", "record": 0, "field": "TRAN-CAT-BAL", "differs": "1000.40", "matches": "1000.39"}
    text = shrink.as_text(s)
    assert "1000.40" in text and "TRAN-CAT-BAL 1000.39 instead of 1000.40 both" in text and "COBOL gave '12.50', Python gave '12.51'" in text


@pytest.mark.skipif(shutil.which("cobc") is None, reason="needs GnuCOBOL")
def test_nothing_differs_and_no_time_give_no_false_answer():
    case = _case("CSUTLDTC")
    assert shrink.smallest("CSUTLDTC", "correct", [case]) is None
    assert shrink.smallest("CSUTLDTC", "bug", [case], budget=-1) is None
    s = shrink.smallest("CSUTLDTC", "bug", [case])
    assert s["inputs"]["CALLS"][0]["LS-DATE"] in ("1900-02-29", "2100-02-29") and s["records"] == 1
