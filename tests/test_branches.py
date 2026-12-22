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


LOOP = """       IDENTIFICATION DIVISION.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01  EOF-SW   PIC X VALUE 'N'.
       PROCEDURE DIVISION.
           PERFORM UNTIL EOF-SW = 'Y'
               IF EOF-SW = 'N'
                   MOVE 'Y' TO EOF-SW
               ELSE
                   DISPLAY 'NEVER'
               END-IF
           END-PERFORM.
"""


def test_dead_else_of_a_read_loop_is_found_and_nothing_less_certain():
    from runner import programs
    dead = lambda src: [a["id"] for b in program_map(src)["branches"] for a in b["arms"] if a.get("dead")]
    assert dead(LOOP) == ["B01.else"]
    assert dead(LOOP.replace("MOVE 'Y' TO EOF-SW", "ACCEPT EOF-SW")) == []         # it could hold anything
    assert dead(LOOP.replace("MOVE 'Y' TO EOF-SW", "MOVE 'X' TO EOF-SW")) == []
    assert dead(LOOP.replace("01  EOF-SW", "05  EOF-SW")) == []                      # a MOVE to its group could set it
    assert dead(LOOP.replace("               IF EOF-SW", "               ADD 1 TO N\n               IF EOF-SW")) == []
    # CBACT04C: the last account's balance update sits in this arm, so it never happens.
    arm = next(a for b in program_map()["branches"] for a in b["arms"] if a.get("dead"))
    assert arm["id"] == "B01.else" and arm["start"] <= 220 <= arm["end"] and "line 188" in arm["dead"]
    found = {m: dead(programs.patched_source(m)) for m in programs.BATCH}
    assert found["CBTRN02C"] == ["B01.else"] and found["CBEXPORT"] == [] == found["CBSTM03A"]


def test_open_error_arm_is_the_check_after_the_open_not_the_first_check():
    from runner import programs
    from runner.branches import open_error_arms, program_map
    pm = program_map(programs.patched_source("CBACT01C"))  # its READ paragraph comes before its OPEN paragraph
    arm = open_error_arms(pm)["ACCTFILE"]
    assert next(b["line"] for b in pm["branches"] if arm in [a["id"] for a in b["arms"]]) == 320
