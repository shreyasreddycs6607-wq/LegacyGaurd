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
