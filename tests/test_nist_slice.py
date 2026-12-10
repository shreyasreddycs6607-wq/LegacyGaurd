import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from nist_slice import parse_gcov, parse_report_log, should_run  # noqa: E402


def test_parse_report_log_counts():
    text = """ 
              011 OF 011  TESTS WERE EXECUTED SUCCESSFULLY
              NO  TEST(S) FAILED
              NO  TEST(S) DELETED
              NO  TEST(S) REQUIRE INSPECTION
"""
    c = parse_report_log(text)
    assert c == {"tests": 11, "passed": 11, "failed": 0, "deleted": 0, "inspect": 0}


def test_parse_report_log_failures_and_multiple_summaries():
    text = """
   003 OF 005  TESTS WERE EXECUTED SUCCESSFULLY
        1  TEST(S) FAILED
        1  TEST(S) DELETED
        1  TEST(S) REQUIRE INSPECTION
   002 OF 004  TESTS WERE EXECUTED SUCCESSFULLY
"""
    c = parse_report_log(text)
    assert c["tests"] == 9 and c["passed"] == 5 and c["failed"] == 1
    assert c["deleted"] == 1 and c["inspect"] == 1


def test_parse_gcov_line_counts():
    body = """        -:  1:       IDENTIFICATION DIVISION.
      123:  2:       MOVE 1 TO X.
    #####:  3:       DISPLAY "NEVER".
        -:  4:       END PROGRAM.
"""
    p = Path(__file__).parent / "_tmp.gcov"
    p.write_text(body)
    try:
        g = parse_gcov(p)
    finally:
        p.unlink()
    assert g["lines_total"] == 2
    assert g["lines_hit"] == 1
    assert g["line_pct"] == 50.0


def test_parse_gcov_empty():
    p = Path(__file__).parent / "_tmp2.gcov"
    p.write_text("        -:  1:   comment only\n")
    try:
        g = parse_gcov(p)
    finally:
        p.unlink()
    assert g["lines_total"] == 0 and g["line_pct"] == 0.0


def test_should_run_skips():
    assert should_run("SQ101A") is True
    assert should_run("SQ207M") is False   # suite runner skip list
    assert should_run("SQ301A") is False   # ^..[34]0 skip in the suite runner
    assert should_run("SQ401M") is False
    assert should_run("IX402A") is False
    assert should_run("RL102A") is True
