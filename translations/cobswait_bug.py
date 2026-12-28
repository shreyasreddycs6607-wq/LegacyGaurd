"""Buggy translation of COBSWAIT: it "validates" the wait time and fails with return code 12 when SYSIN
is not numeric. The original moves whatever it gets and carries on. Only a non-numeric SYSIN shows it."""
from runner.paths import MISSING


# TRACE: COBOL L34-L40 (PROCEDURE DIVISION)
def run(files: dict) -> dict:
    sysin = (files or {}).get("SYSIN")
    parm = sysin[0][:8].strip() if sysin and sysin != MISSING else ""
    return {"rc": 0 if parm.isdigit() or not parm else 12, "stdout": ""}  # BUG
