"""Python translation of CBTRN03C: print transaction detail report."""
from decimal import Decimal
from pathlib import Path

CPY = Path(__file__).resolve().parent.parent / "samples" / "cpy"


def run(files: dict) -> dict:
    from runner.codec import decode, fmt_display as fmt
    from runner.copybook import parse
    from runner.paths import DATA

    # Load XREF lookup
    xref_records = files.get("XREFFILE") if files else None
    if xref_records is None:
        src = DATA / "cardxref.txt"
        xref_records = src.read_text().splitlines() if src.exists() else []
    xref_layout = parse((CPY / "CVACT03Y.cpy").read_text())
    xref_map = {}
    for rec in xref_records:
        vals = decode(xref_layout, rec.ljust(50)[:50])
        xref_map[str(vals["XREF-CARD-NUM"]).strip()] = vals["XREF-ACCT-ID"]

    # Load transaction type descriptions
    ttype_records = files.get("TRANTYPE") if files else None
    if ttype_records is None:
        src = DATA / "trantype.txt"
        ttype_records = src.read_text().splitlines() if src.exists() else []
    ttype_layout = parse((CPY / "CVTRA03Y.cpy").read_text())
    ttype_map = {}
    for rec in ttype_records:
        vals = decode(ttype_layout, rec.ljust(60)[:60])
        ttype_map[str(vals["TRAN-TYPE"]).strip()] = str(vals["TRAN-TYPE-DESC"]).strip()

    # Load transaction category descriptions
    tcat_records = files.get("TRANCATG") if files else None
    if tcat_records is None:
        src = DATA / "trancatg.txt"
        tcat_records = src.read_text().splitlines() if src.exists() else []
    tcat_layout = parse((CPY / "CVTRA04Y.cpy").read_text())
    tcat_map = {}
    for rec in tcat_records:
        vals = decode(tcat_layout, rec.ljust(60)[:60])
        key = str(vals["TRAN-TYPE-CD"]).strip() + str(vals["TRAN-CAT-CD"]).zfill(4)
        tcat_map[key] = str(vals["TRAN-CAT-TYPE-DESC"]).strip()

    # Process transactions
    tran_records = files.get("TRANFILE") if files else None
    if tran_records is None:
        src = DATA / "dailytran.txt"
        tran_records = src.read_text().splitlines() if src.exists() else []
    tran_layout = parse((CPY / "CVTRA05Y.cpy").read_text())

    start_date = files.get("_start_date", "2022-01-01") if files else "2022-01-01"
    end_date = files.get("_end_date", "2022-12-31") if files else "2022-12-31"

    report_lines = []
    grand_total = Decimal(0)

    for rec in tran_records:
        vals = decode(tran_layout, rec.ljust(350)[:350])
        proc_ts = str(vals.get("TRAN-PROC-TS", ""))[:10]
        if not (start_date <= proc_ts <= end_date):
            continue

        tran_id = str(vals["TRAN-ID"]).strip()
        card_num = str(vals["TRAN-CARD-NUM"]).strip()
        acct_id = xref_map.get(card_num, "UNKNOWN")
        type_cd = str(vals["TRAN-TYPE-CD"]).strip()
        cat_cd = int(vals["TRAN-CAT-CD"])
        type_desc = ttype_map.get(type_cd, "")[:15]
        cat_key = type_cd + str(cat_cd).zfill(4)
        cat_desc = tcat_map.get(cat_key, "")[:29]
        source = str(vals["TRAN-SOURCE"]).strip()
        amt = Decimal(str(vals["TRAN-AMT"]))
        grand_total += amt

        report_lines.append(
            f"{tran_id:<16} {str(acct_id):>11} "
            f"{type_cd}-{type_desc:<15} {cat_cd:04d}-{cat_desc:<29} "
            f"{source:<10}    {float(amt):>14.2f}"
        )

    report_lines.append(f"Grand Total{' '*86}{float(grand_total):>14.2f}")
    return {"rc": 0, "stdout": "\n".join(report_lines), "TRANREPT": report_lines}
