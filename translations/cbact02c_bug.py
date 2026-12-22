"""Buggy translation of CBACT02C: CARD-CVV-CD (PIC 9(03), bytes 28-30) is shown in hex, so 123 reads '07b'."""
from translations._cobol import display_file


def _shown(r: str) -> str:
    cvv = r[27:30]
    return r[:27] + (format(int(cvv), "03x") if cvv.isdigit() else cvv) + r[30:]


def run(files: dict) -> dict:
    return display_file("CBACT02C", "CARDFILE", 150, 16, files, show=_shown)
