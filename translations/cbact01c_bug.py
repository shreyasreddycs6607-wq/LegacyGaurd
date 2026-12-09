"""Buggy translation of CBACT01C: debit zero-fill uses wrong threshold.

BUG: CBACT01C sets OUT-ACCT-CURR-CYC-DEBIT to 2525.00 when ACCT-CURR-CYC-DEBIT
is EQUAL TO ZERO. The correct condition is == 0.
This version uses <= 0, so negative debit amounts are ALSO replaced with 2525.00,
which is wrong — the COBOL program only replaces the zero case.
"""
from decimal import Decimal
from pathlib import Path

CPY = Path(__file__).resolve().parent.parent / "samples" / "cpy"


def run(files: dict) -> dict:
    from runner.codec import decode, fmt_display as fmt
    from runner.copybook import parse
    from runner.paths import DATA

    records = files.get("ACCTFILE") if files else None
    if records is None:
        src = DATA / "acctdata.txt"
        records = src.read_text().splitlines() if src.exists() else []

    layout = parse((CPY / "CVACT01Y.cpy").read_text())
    output = []
    for rec in records:
        rec = rec.ljust(300)[:300]
        vals = decode(layout, rec)
        curr_debit = Decimal(str(vals["ACCT-CURR-CYC-DEBIT"]))
        # BUG: should be == 0, using <= 0 replaces negative values too
        if curr_debit <= 0:
            curr_debit = Decimal("2525.00")

        line = "".join(fmt(f, vals[f.name]) for f in layout)
        output.append(line)

    return {"rc": 0, "stdout": "\n".join(output), "OUTFILE": output}
