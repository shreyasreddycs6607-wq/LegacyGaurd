"""Buggy translation of CBCUS01C: CUST-FICO-CREDIT-SCORE (PIC 9(03)) is shown as a float, so 750 reads '750.0'."""
from translations._cobol import display_file

FICO = 329  # offset of CUST-FICO-CREDIT-SCORE in CVCUS01Y


def _shown(r: str) -> str:
    score = r[FICO:FICO + 3]
    return r[:FICO] + (f"{int(score) / 1.0}" if score.isdigit() else score) + r[FICO + 3:]


# TRACE: COBOL L70-L87 (PROCEDURE DIVISION), L92-L116 (1000-CUSTFILE-GET-NEXT), L118-L134 (0000-CUSTFILE-OPEN)
# TRACE: COBOL L136-L152 (9000-CUSTFILE-CLOSE)
def run(files: dict) -> dict:
    return display_file("CBCUS01C", "CUSTFILE", 500, 9, files, times=2, show=_shown)
