"""Bugs planted in copies of the COBOL (runner/cobol_mutate.py)."""
import shutil

import pytest

from runner import cobol_mutate as cm, genrun
from runner.paths import BUILD
from runner.run import run_test
from tests.helpers import starter_tcat

SRC = """       IDENTIFICATION DIVISION.
       PROGRAM-ID. TINY.
       PROCEDURE DIVISION.
           IF A-FLD >= 10 AND B-FLD NOT = 'X > Y'
              ADD 1 TO COUNTER
           END-IF
           COMPUTE TOTAL
             = (A-FLD * RATE) / 1200
      *    IF COMMENTED > 1
           EXEC CICS RETURN TRANSID('A = B') END-EXEC
           PERFORM LAST-ONE.
"""


def test_each_copy_has_one_changed_line_and_the_same_line_numbers():
    found = cm.mutants(SRC)
    old = SRC.split("\n")
    for line, _, _, text in found:
        new = text.split("\n")
        assert [n for n, (a, b) in enumerate(zip(old, new), 1) if a != b] == [line] and len(new) == len(old)
        assert len(new[line - 1]) <= 72
    got = {(line, change): text.split("\n")[line - 1].strip() for line, _, change, text in found}
    assert got[4, ">= became >"] == "IF A-FLD > 10 AND B-FLD NOT = 'X > Y'"
    assert got[4, "NOT = became ="] == "IF A-FLD >= 10 AND B-FLD = 'X > Y'"  # and nothing inside the quotes changes
    assert got[5, "1 became 2"] == "ADD 2 TO COUNTER" and got[8, "1200 became 1201"] == "= (A-FLD * RATE) / 1201"
    assert got[4, "10 became 11"] == "IF A-FLD >= 11 AND B-FLD NOT = 'X > Y'"
    assert got[5, "ADD became SUBTRACT"] == "SUBTRACT 1 FROM COUNTER"
    assert got[7, "the result is rounded instead of truncated"] == "COMPUTE TOTAL ROUNDED"
    assert got[8, "* became /"] == "= (A-FLD / RATE) / 1200"
    assert got[11, "PERFORM LAST-ONE was removed"] == "CONTINUE."
    assert not [line for line, *_ in found if line in (9, 10)]  # comments and EXEC blocks are left alone


def test_a_sample_takes_every_kind_in_turn():
    found = [(n, kind, "", "") for n, kind in enumerate(["removed"] * 50 + ["logic"] * 2 + ["rounding"])]
    assert {found[i][1] for i in cm.sample(found, 3)} == {"removed", "logic", "rounding"}
    assert len(cm.sample(found, 99)) == 53 == len(set(cm.sample(found, 99))) and cm.sample(found, 20) == cm.sample(found, 53)[:20]


def _case(files, mid="CBACT04C"):
    r = run_test(files, module=mid)
    return {"test_id": "T1", "files": files, "golden": {**r, "stdout": r.get("sysout", "")}, "lines_hit": r["lines_hit"]}


@pytest.mark.skipif(shutil.which("cobc") is None, reason="needs GnuCOBOL")
def test_rounding_is_noticed_only_by_an_amount_with_a_third_decimal():
    from runner.programs import patched_source
    case = _case({"TCATBALF": starter_tcat()})  # 1000.40 at 15% is 12.505
    before = (BUILD / "CBACT04C.so").read_bytes()
    found = cm.mutants(patched_source("CBACT04C"))
    ids = [i for i, m in enumerate(found) if m[1] in ("rounding", "arithmetic") and 460 <= m[0] <= 470]
    got = cm.catchers("CBACT04C", [case], ids)
    rounding = next(m for m in got.values() if "rounded" in m["change"])
    assert rounding["caught_by"] == ["T1"] and all(m["caught_by"] == ["T1"] for m in got.values() if m["line"] == 465)
    twice = cm.catchers("CBACT04C", [{**_case({}), "test_id": "T0"}, case, {**case, "test_id": "T2"}], ids, enough=2)
    assert twice[max(got)]["caught_by"] == ["T1", "T2"] and not any(m["only"] for m in twice.values())
    alone = cm.score("CBACT04C", [{**_case({}), "test_id": "T0"}, case], limit=0, done=cm.catchers("CBACT04C", [{**_case({}), "test_id": "T0"}, case], ids, enough=2))
    assert "rounded" in str(alone["only"]["T1"]) and "T0" not in alone["only"]
    whole = cm.catchers("CBACT04C", [_case({})], [i for i in ids if "rounded" in found[i][2]])  # every sample balance is zero
    assert [m["caught_by"] for m in whole.values()] == [[]]
    assert (BUILD / "CBACT04C.so").read_bytes() == before  # the program itself was never rebuilt


@pytest.mark.skipif(shutil.which("cobc") is None, reason="needs GnuCOBOL")
def test_a_second_call_goes_on_with_other_changes():
    done = {}
    case = _case({}, "COUSR01C")
    a = cm.score("COUSR01C", [case], limit=4, done=done)
    b = cm.score("COUSR01C", [case], limit=4, done=done)
    assert 0 < a["mutants"] < b["mutants"] <= 8 and b["of"] > 8 and b["caught"] + len(b["survivors"]) == b["mutants"]
    assert all({"line", "change", "code"} <= set(s) for s in b["survivors"])
    assert sum(map(len, b["only"].values())) == b["caught"]  # with one test, whatever is noticed only it notices
    assert cm.score("COUSR01C", [case], limit=4, budget=0)["mutants"] == 0  # out of time: nothing is claimed
