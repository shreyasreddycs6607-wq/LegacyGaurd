"""Buggy translation of CBACT03C: XREF-ACCT-ID padded to wrong width.

BUG: XREF-ACCT-ID is PIC 9(11), so the correct output is 11 digits zero-padded.
This version pads to 10 digits — so account ID 50 appears as '0000000050'
instead of '00000000050'.
"""
from pathlib import Path

CPY = Path(__file__).resolve().parent.parent / "samples" / "cpy"


def run(files: dict) -> dict:
    from runner.codec import decode, fmt_display as fmt
    from runner.copybook import parse
    from runner.paths import DATA

    records = files.get("XREFFILE") if files else None
    if records is None:
        src = DATA / "cardxref.txt"
        records = src.read_text().splitlines() if src.exists() else []

    layout = parse((CPY / "CVACT03Y.cpy").read_text())
    output = []
    for rec in records:
        rec = rec.ljust(50)[:50]
        vals = decode(layout, rec)
        parts = []
        for f in layout:
            if f.name == "XREF-ACCT-ID":
                parts.append(str(int(vals[f.name])).zfill(10))  # BUG: should be 11
            else:
                parts.append(fmt(f, vals[f.name]))
        line = "".join(parts)
        output.append(line)

    return {"rc": 0, "stdout": "\n".join(output)}
