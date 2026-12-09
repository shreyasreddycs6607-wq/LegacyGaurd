"""Buggy translation of CBTRN03C: grand total uses float addition instead of Decimal.

BUG: The correct translation accumulates the grand total using Decimal arithmetic
(no rounding errors). This version converts to float before adding, introducing
floating-point rounding errors on large sums. For example, summing many
transaction amounts gives a slightly different total.
"""
from pathlib import Path

CPY = Path(__file__).resolve().parent.parent / "samples" / "cpy"


def run(files: dict) -> dict:
    from runner.codec import decode, fmt_display as fmt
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

    tran_records = files.get("TRANFILE") if files else None
    if tran_records is None:
        src = DATA / "dailytran.txt"
        tran_records = src.read_text().splitlines() if src.exists() else []
    tran_layout = parse((CPY / "CVTRA05Y.cpy").read_text())

    start_date = files.get("_start_date", "2022-01-01") if files else "2022-01-01"
    end_date = files.get("_end_date", "2022-12-31") if files else "2022-12-31"

    report_lines = []
    grand_total = 0.0  # BUG: float instead of Decimal

    for rec in tran_records:
        vals = decode(tran_layout, rec.ljust(350)[:350])
        proc_ts = str(vals.get("TRAN-PROC-TS", ""))[:10]
        if not (start_date <= proc_ts <= end_date):
            continue
        amt = float(str(vals["TRAN-AMT"]))  # BUG: float
        grand_total += amt  # BUG: float accumulation

        card_num = str(vals["TRAN-CARD-NUM"]).strip()
        acct_id = xref_map.get(card_num, "UNKNOWN")
        report_lines.append(f"TRAN {str(vals['TRAN-ID']).strip()} ACCT {acct_id} AMT {amt:.2f}")

    report_lines.append(f"Grand Total {grand_total:.2f}")  # BUG: float total
    return {"rc": 0, "stdout": "\n".join(report_lines), "TRANREPT": report_lines}
