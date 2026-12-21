from runner.branches import program_map
from runner.coverage import arms_hit


def test_known_branch():
    pm = program_map()
    b = next(b for b in pm["branches"] if b["line"] == 436)
    assert b["condition"].replace("  ", " ") == "DISCGRP-STATUS = '23'"
    assert b["arms"][0]["start"] == 437 and b["arms"][0]["end"] == 438
    assert b["arms"][1]["start"] is None


def test_read_arms_and_paragraphs():
    pm = program_map()
    reads = [b for b in pm["branches"] if b["kind"] == "READ"]
    assert [b["line"] for b in reads] == [373, 394, 416]
    p = next(p for p in pm["paragraphs"] if p["name"] == "1200-GET-INTEREST-RATE")
    assert (p["start"], p["end"]) == (415, 440)


def test_empty_arm_rule():
    arms = [{"id": "B1.then", "start": 10, "end": 11, "branch": "B1", "line": 9},
            {"id": "B1.else", "start": None, "end": None, "branch": "B1", "line": 9}]
    assert arms_hit({9}, {9, 10, 11}, arms) == ["B1.else"]
    assert arms_hit({9, 10}, {9, 10, 11}, arms) == ["B1.then"]
    assert arms_hit(set(), {9, 10, 11}, arms) == []


def test_empty_arm_in_a_loop_counts_from_gcov_hit_counts():
    # The IF ran 4 times and its THEN 3 times, so the empty ELSE ran once in the same run.
    arms = [{"id": "B1.then", "start": 10, "end": 11, "branch": "B1", "line": 9},
            {"id": "B1.else", "start": None, "end": None, "branch": "B1", "line": 9}]
    assert arms_hit({9, 10}, {9, 10, 11}, arms, counts={9: 4, 10: 3, 11: 3}) == ["B1.then", "B1.else"]
    assert arms_hit({9, 10}, {9, 10, 11}, arms, counts={9: 3, 10: 3, 11: 3}) == ["B1.then"]


def test_same_account_twice_covers_the_implicit_else_on_gnucobol():
    import shutil
    import pytest
    if shutil.which("cobc") is None:
        pytest.skip("needs GnuCOBOL")
    from runner.codec import encode
    from runner.copybook import layout
    from runner.run import run_test
    L = layout("TCATBALF")
    rows = [(1, 1, 1000.40), (1, 2, 50.00), (2, 1, 10.00)]  # account 1 twice in a row
    r = run_test({"TCATBALF": [encode(L, {"TRANCAT-ACCT-ID": a, "TRANCAT-TYPE-CD": "01", "TRANCAT-CD": c,
                                          "TRAN-CAT-BAL": b}) for a, c, b in rows]})
    assert {"B02.else", "B03.else"} <= set(r["arms_hit"]) and "B01.else" not in r["arms_hit"]
