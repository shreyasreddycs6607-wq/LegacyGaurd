"""Buggy translation of CBACT03C: XREF-ACCT-ID (PIC 9(11), bytes 26-36) is shown with 10 digits."""
from translations._cobol import display_file


def _shown(r: str) -> str:
    acct = r[25:36]
    return r[:25] + (acct[1:] if acct.isdigit() else acct) + r[36:]


def run(files: dict) -> dict:
    return display_file("CBACT03C", "XREFFILE", 50, 16, files, times=2, show=_shown)
