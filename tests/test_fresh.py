"""Inputs the accepted tests never used (engine/fresh.py)."""
import random
import shutil

import pytest

from engine import fresh
from runner import programs
from tests.helpers import bug_files


def test_new_inputs_fit_their_layout_and_leave_the_old_ones_alone():
    base = bug_files("CBACT04C")
    before = {k: list(v) for k, v in base.items()}
    sizes = {k: len(programs.sample_records("CBACT04C", k)[0]) for k in programs.spec("CBACT04C").inputs}
    r, changed = random.Random(1), 0
    for make in (fresh.few_changes, fresh.random_files) * 20:
        files = make(r, "CBACT04C", base)
        assert set(files) == set(sizes) and all(len(rec) == sizes[k] for k, recs in files.items() for rec in recs)
        changed += files != before
    assert changed >= 38 and base == before


@pytest.mark.skipif(shutil.which("cobc") is None, reason="needs GnuCOBOL")
def test_new_inputs_find_a_bug_no_accepted_test_shows_and_none_in_the_correct_copy():
    out = fresh.fresh("CBTRN01C", "bug", [], n=15, seed=7)
    assert out["tests_run"] == 15 and out["tests_passed"] < 15 and out["smallest"]["test_id"].startswith("new ")
    out = fresh.fresh("CBTRN01C", "correct", [], n=15, seed=7)
    assert out["tests_passed"] == out["tests_run"] == 15 and out["smallest"] is None
    assert fresh.fresh_cases("CBTRN01C", [], n=3, budget=-1) == []
