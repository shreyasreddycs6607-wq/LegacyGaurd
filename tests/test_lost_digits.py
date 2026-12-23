"""Results too big for their field (runner/lost_digits.py) and the inputs that cause them (engine/overflow_search.py)."""
import shutil

import pytest

from engine.generate import encode_inputs
from engine.loop import raw_outputs
from engine.overflow_search import overflow_tests
from runner import lost_digits as ld
from runner.parity import check
from runner.run import run_test

SRC = """       IDENTIFICATION DIVISION.
       PROGRAM-ID. TINY.
       PROCEDURE DIVISION.
           ADD 1 TO COUNTER
           ADD AMT TO PAGE-TOTAL
                      GRAND-TOTAL.
           COMPUTE FEE
             = (AMT * RATE) / 1200
           END-COMPUTE
           MOVE AMT TO SHORT-AMT
           MOVE SPACES TO NAME-FLD
           MOVE 'ADD A TO B' TO NAME-FLD
      *    ADD 1 TO COMMENTED
           EXEC SQL SELECT A INTO :B FROM C END-EXEC
           SUBTRACT A FROM B ON SIZE ERROR CONTINUE END-SUBTRACT.
"""


def test_the_copy_watches_each_store_and_keeps_every_line_number():
    found = ld.statements(SRC)
    assert [(s["first"], s["verb"], [f for f, _ in s["parts"]]) for s in found] == [
        (4, "ADD", ["COUNTER"]), (5, "ADD", ["PAGE-TOTAL", "GRAND-TOTAL"]), (7, "COMPUTE", ["FEE"]), (10, "MOVE", ["SHORT-AMT"])]
    old, new = SRC.split("\n"), ld.instrument(SRC, found).split("\n")
    assert len(new) == len(old) and [n for n, (a, b) in enumerate(zip(old, new), 1) if a != b] == [4, 5, 6, 7, 8, 10]
    assert new[3].count("END-ADD") == 2 and new[6].count("END-COMPUTE") == 1  # the program closes its COMPUTE itself
    assert " ".join(new[4:6]).split()[-1] == "END-ADD." and "ADD AMT TO GRAND-TOTAL ON SIZE ERROR" in " ".join(new[4:6])


@pytest.mark.skipif(shutil.which("cobc") is None, reason="needs GnuCOBOL")
@pytest.mark.parametrize("mid, lines", [
    ("CBACT04C", {352, 464}),  # the interest itself, and the balance it is added to
    ("CBTRN03C", {200, 287, 297}),  # one ADD into two fields
    ("COBIL00C", {224}),  # an online program: a bill payment for less than the balance
])
def test_inputs_that_lose_digits_are_found_and_shown(mid, lines):
    tests = overflow_tests(mid, budget=60)
    assert {n for _, new in tests for n in new} == lines
    cases = []
    for t, _ in tests:
        files = encode_inputs(t["inputs"], mid)
        r = run_test(files, module=mid)
        cases.append({"test_id": f"T{len(cases)}", "files": files, "golden": {**raw_outputs(r, mid), "rc": r["rc"]}})
    res = ld.find(mid, cases)  # which leaves out any run of the copy whose output is not the original's
    assert {s["line"] for s in res["lost"]} == lines and res["watched"] > len(lines)
    if mid.startswith("CB"):
        assert check("correct", cases, mod=mid)["tests_passed"] == len(cases)  # the translation drops the same digits


@pytest.mark.skipif(shutil.which("cobc") is None, reason="needs GnuCOBOL")
def test_what_a_copy_that_behaves_differently_saw_is_not_used():
    mid = "COBIL00C"
    files = encode_inputs(overflow_tests(mid, budget=60)[0][0]["inputs"], mid)
    r = run_test(files, module=mid)
    assert ld.find(mid, [{"test_id": "T1", "files": files, "golden": {**raw_outputs(r, mid), "rc": r["rc"] + 1}}])["lost"] == []
