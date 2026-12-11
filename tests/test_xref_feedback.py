from engine.generate import build_prompt
from engine.loop import program_messages

STDOUT = """START OF EXECUTION OF PROGRAM CBACT04C
000000001000100010000010000{
ACCOUNT NOT FOUND: 00000000100
ERROR READING XREF FILE
FILE STATUS IS: NNNN0023
ABENDING PROGRAM
CEE3ABD: ABEND CODE +000000999
libcob: CBACT04C.cbl:632: warning: implicit CLOSE of XREF-FILE ('XREFFILE')
"""


def test_program_messages_keeps_the_programs_error_lines():
    msg = program_messages(STDOUT)
    assert msg.startswith("ACCOUNT NOT FOUND: 00000000100 / ERROR READING XREF FILE")
    assert "libcob" not in msg and "START OF EXECUTION" not in msg
    assert program_messages("") == ""
    assert len(program_messages(STDOUT * 20)) == 200


def test_prompt_requires_xref_rows_for_new_accounts():
    p = build_prompt({"branches": []}, [], [])
    assert "accounts 1-50" in p and "MUST give XREFFILE" in p
    assert "(for example 1000.40 at 15%)" in p
