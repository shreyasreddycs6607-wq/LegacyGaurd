"""Buggy translation of CBACT02C: CARD-CVV-CD field is printed as hex instead of decimal.

The bug: CARD-CVV-CD is a PIC 9(03) field. The correct Python translation
formats it as a 3-digit decimal string. This version formats it as a
zero-padded hex string — so CVV 123 appears as '07b' instead of '123'.
"""
from pathlib import Path

CPY = Path(__file__).resolve().parent.parent / "samples" / "cpy"
_CARD_LAYOUT = None


def _card_layout():
    global _CARD_LAYOUT
    if _CARD_LAYOUT is None:
        from runner.copybook import parse
        _CARD_LAYOUT = parse((CPY / "CVACT02Y.cpy").read_text())
    return _CARD_LAYOUT


def run(files: dict) -> dict:
    from runner.codec import decode, fmt_display as fmt
    from runner.paths import DATA

    records = files.get("CARDFILE") if files else None
    if records is None:
        src = DATA / "carddata.txt"
        records = src.read_text().splitlines() if src.exists() else []

    layout = _card_layout()
    output = []
    for rec in records:
        rec = rec.ljust(150)[:150]
        vals = decode(layout, rec)
        # BUG: format CARD-CVV-CD as hex instead of decimal
        parts = []
        for f in layout:
            if f.name == "CARD-CVV-CD":
                parts.append(format(int(vals[f.name]), "03x"))  # BUG: hex not decimal
            else:
                parts.append(fmt(f, vals[f.name]))
        line = "".join(parts)
        output.append(line)

    return {"rc": 0, "stdout": "\n".join(output), "CARDFILE_OUT": []}
