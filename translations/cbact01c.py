"""Python translation of CBACT01C: read account file and write reformatted records."""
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
        # CBACT01C copies fields to OUTFILE, reformats reissue date via COBDATFT (no-op stub),
        # and sets ACCT-CURR-CYC-DEBIT to 2525.00 when it equals zero.
        curr_debit = Decimal(str(vals["ACCT-CURR-CYC-DEBIT"]))
        if curr_debit == 0:
            curr_debit = Decimal("2525.00")

        line = "".join(fmt(f, vals[f.name]) for f in layout)
        output.append(line)

    return {"rc": 0, "stdout": "\n".join(output), "OUTFILE": output}
