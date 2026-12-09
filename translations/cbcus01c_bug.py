"""Buggy translation of CBCUS01C: CUST-FICO-CREDIT-SCORE returned as float.

BUG: CUST-FICO-CREDIT-SCORE is PIC 9(03), an integer. The correct output is
a 3-digit zero-padded string. This version divides by 1.0 introducing a
decimal point, so score 750 appears as '750.0' instead of '750'.
"""
from pathlib import Path

CPY = Path(__file__).resolve().parent.parent / "samples" / "cpy"


def run(files: dict) -> dict:
    from runner.codec import decode, fmt_display as fmt
    from runner.copybook import parse
    from runner.paths import DATA

    records = files.get("CUSTFILE") if files else None
    if records is None:
        src = DATA / "custdata.txt"
        records = src.read_text().splitlines() if src.exists() else []

    layout = parse((CPY / "CVCUS01Y.cpy").read_text())
    output = []
    for rec in records:
        rec = rec.ljust(500)[:500]
        vals = decode(layout, rec)
        parts = []
        for f in layout:
            if f.name == "CUST-FICO-CREDIT-SCORE":
                parts.append(str(float(vals[f.name])))  # BUG: float not int
            else:
                parts.append(fmt(f, vals[f.name]))
        line = "".join(parts)
        output.append(line)

    return {"rc": 0, "stdout": "\n".join(output)}
