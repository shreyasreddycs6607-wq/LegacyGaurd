"""Buggy translation of CBEXPORT: transaction amounts are exported without their sign (abs), so refunds
and credits turn into charges in the export file."""
from translations import cbexport
from translations._cobol import num, pack


def _transaction(r):
    return (r[0:132] + pack(abs(num(r, 132, 11, 2, True)), "SCOMP3", 6, 2) + pack(num(r, 143, 9), "COMP", 4)  # BUG
            + r[152:330])


def run(files: dict) -> dict:
    old = cbexport.DATA["T"]
    cbexport.DATA["T"] = _transaction
    try:
        return cbexport.run(files)
    finally:
        cbexport.DATA["T"] = old
