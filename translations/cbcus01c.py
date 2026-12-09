"""Python translation of CBCUS01C: read CUSTFILE (indexed) and display records."""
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
        line = "".join(fmt(f, vals[f.name]) for f in layout)
        output.append(line)

    return {"rc": 0, "stdout": "\n".join(output)}
