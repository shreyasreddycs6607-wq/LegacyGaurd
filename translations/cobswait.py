"""Python translation of COBSWAIT: ACCEPT a wait time (centiseconds, 8 characters) from SYSIN and CALL
MVSWAIT with it. Off the mainframe the wait returns at once (runner/harness/MVSWAIT.c), so the program's
whole observable behaviour is: no output, return code 0, whatever SYSIN holds."""


# TRACE: COBOL L34-L40 (PROCEDURE DIVISION)
def run(files: dict) -> dict:
    return {"rc": 0, "stdout": ""}
