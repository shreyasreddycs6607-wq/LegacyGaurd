"""Buggy translation of CBTRN01C: XREF lookup uses wrong key (strips no spaces).

BUG: The correct lookup strips trailing spaces from DALYTRAN-CARD-NUM before
looking up in the xref map (which is keyed on stripped card numbers).
This version does NOT strip the transaction card number, so valid card
numbers with trailing spaces are reported as INVALID.
"""
from pathlib import Path

CPY = Path(__file__).resolve().parent.parent / "samples" / "cpy"


def run(files: dict) -> dict:
    from runner.codec import decode, fmt
    from runner.copybook import parse
    from runner.paths import DATA

    xref_records = files.get("XREFFILE") if files else None
    if xref_records is None:
        src = DATA / "cardxref.txt"
        xref_records = src.read_text().splitlines() if src.exists() else []
    xref_layout = parse((CPY / "CVACT03Y.cpy").read_text())
    xref_map = {}
    for rec in xref_records:
        vals = decode(xref_layout, rec.ljust(50)[:50])
        xref_map[str(vals["XREF-CARD-NUM"]).strip()] = vals["XREF-ACCT-ID"]

    tran_records = files.get("DALYTRAN") if files else None
    if tran_records is None:
        src = DATA / "dailytran.txt"
        tran_records = src.read_text().splitlines() if src.exists() else []
    tran_layout = parse((CPY / "CVTRA06Y.cpy").read_text())

    output_lines = []
    for rec in tran_records:
        vals = decode(tran_layout, rec.ljust(350)[:350])
        card_num = str(vals["DALYTRAN-CARD-NUM"])  # BUG: no .strip()
        acct_id = xref_map.get(card_num)
        if acct_id is not None:
            output_lines.append(f"CARD NUMBER: {card_num}")
            output_lines.append(f"ACCOUNT ID : {acct_id}")
        else:
            output_lines.append(f"INVALID CARD NUMBER FOR XREF: {card_num}")

    return {"rc": 0, "stdout": "\n".join(output_lines)}
