"""Python translation of CBACT02C: read CARDFILE (indexed) and display records.

CBACT02C simply opens an indexed card file, reads every record sequentially,
and prints each one to stdout. There is no computation; the translation just
mirrors the read loop.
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
    """files: {'CARDFILE': [record_strings]} or None to use sample data."""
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
        line = "".join(fmt(f, vals[f.name]) for f in layout)
        output.append(line)
        print(line)

    return {"rc": 0, "stdout": "\n".join(output), "CARDFILE_OUT": []}
