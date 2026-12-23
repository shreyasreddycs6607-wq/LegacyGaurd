"""Finding the exact input at which a condition changes its answer (engine/limit_search.py)."""
import shutil

import pytest

from engine.limit_search import flip, limit_pairs


def test_flip_finds_two_neighbours_on_either_side():
    seen = []
    assert flip(0, 10 ** 12, lambda v: seen.append(v) or v >= 206501) == (206500, 206501)
    assert len(seen) < 45  # it halves the range
    assert flip(-999, 0, lambda v: v < -5) == (-6, -5)


@pytest.mark.skipif(shutil.which("cobc") is None, reason="needs GnuCOBOL")
@pytest.mark.parametrize("mid, line, values", [
    ("CBTRN02C", 407, ("2065.00", "2065.01")),  # the credit limit against a balance the program works out
    ("CBPAUP0C", 284, ("77804", "77805")),  # the day an authorisation expires, worked out from a date inside a record key
    ("COPAUA0C", 668, ("174.99", "175.00")),  # the same in an online program, behind a CICS and IMS stand-in
])
def test_a_limit_the_program_computes_is_found_by_running_it(mid, line, values):
    pairs = [(t, r) for t, r in limit_pairs(mid, budget=60) if f"{values[0]}, " in t["rationale"] or f"{values[1]}, " in t["rationale"]]
    assert len(pairs) == 2 and all(t["target_arm"] in r["arms_hit"] for t, r in pairs)
    from runner import cobol_mutate as cm, programs
    from engine.generate import encode_inputs
    from engine.loop import raw_outputs
    cases = [{"test_id": t["rationale"], "files": encode_inputs(t["inputs"], mid), "golden": {**raw_outputs(r, mid), "rc": r["rc"]}} for t, r in pairs]
    source = programs.patched_source(mid)
    ids = [i for i, m in enumerate(cm.mutants(source)) if m[0] == line and m[2] in (">= became >", "> became >=")]
    assert len(ids) == 1 and cm.catchers(mid, cases, ids)[ids[0]]["caught_by"]  # and those two values tell > from >=


@pytest.mark.skipif(shutil.which("cobc") is None, reason="needs GnuCOBOL")
def test_a_program_that_compares_nothing_costs_nothing():
    assert limit_pairs("CBACT02C") == []
