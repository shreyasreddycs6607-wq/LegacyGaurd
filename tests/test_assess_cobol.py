import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("assess_cobol", Path(__file__).resolve().parent.parent / "scripts" / "assess_cobol.py")
ac = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ac)

BATCH = """       IDENTIFICATION DIVISION.
       PROGRAM-ID. B1.
      * EXEC SQL in a comment must not count
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT IN-F ASSIGN TO INFILE.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       COPY MYREC.
       PROCEDURE DIVISION USING WS-PARM.
           ACCEPT WS-D FROM DATE.
           CALL 'SUBPROG' USING WS-X.
           GOBACK.
"""


def test_batch_program_is_candidate():
    a = ac.assess(BATCH)
    assert a["static"] == "candidate"
    assert a["files"] == ["INFILE"] and a["copybooks"] == ["MYREC"] and a["calls"] == ["SUBPROG"]
    assert a["using"] and a["execs"] == []


def test_sql_cics_screen_empty_are_blocked():
    sql = BATCH.replace("GOBACK.", "EXEC SQL SELECT 1 END-EXEC.\n           GOBACK.")
    assert ac.assess(sql)["execs"] == ["SQL"] and ac.assess(sql)["static"] == "blocked"
    assert "CICS" in ac.assess(BATCH.replace("GOBACK.", "EXEC CICS RETURN END-EXEC."))["execs"]
    assert ac.assess(BATCH.replace("FROM DATE", ""))["static"] == "blocked"  # bare ACCEPT = keyboard
    assert ac.assess("")["static"] == "blocked"


def test_end_exec_alone_is_not_an_exec():
    assert ac.assess(BATCH.replace("GOBACK.", "END-EXEC.\n           GOBACK."))["execs"] == []


def test_table_has_no_source_and_marks_compile_not_run(tmp_path):
    f = tmp_path / "B1.cbl"
    f.write_text(BATCH)
    out = ac.table([f], [], False)
    assert "| B1 |" in out and "not run" in out and "PROCEDURE" not in out


def test_accept_from_environment_on_next_line_is_not_keyboard():
    multi = BATCH.replace("ACCEPT WS-D FROM DATE.", "ACCEPT WS-D FROM ENVIRONMENT 'X'.")
    multi = multi.replace("WS-D FROM", "WS-D\n               FROM")
    assert ac.assess(multi)["static"] == "candidate"
