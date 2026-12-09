"""Python translation of CBTRN02C: validate and post daily transactions."""
from decimal import Decimal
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

    acct_records = files.get("ACCTFILE") if files else None
    if acct_records is None:
        src = DATA / "acctdata.txt"
        acct_records = src.read_text().splitlines() if src.exists() else []
    acct_layout = parse((CPY / "CVACT01Y.cpy").read_text())
    acct_map = {}
    for rec in acct_records:
        vals = decode(acct_layout, rec.ljust(300)[:300])
        acct_map[int(vals["ACCT-ID"])] = vals

    tran_records = files.get("DALYTRAN") if files else None
    if tran_records is None:
        src = DATA / "dailytran.txt"
        tran_records = src.read_text().splitlines() if src.exists() else []
    tran_layout = parse((CPY / "CVTRA06Y.cpy").read_text())

    rejects = []
    posted = 0
    for rec in tran_records:
        vals = decode(tran_layout, rec.ljust(350)[:350])
        card_num = str(vals["DALYTRAN-CARD-NUM"]).strip()
        acct_id = xref_map.get(card_num)
        fail_reason = 0
        fail_desc = ""

        if acct_id is None:
            fail_reason = 100
            fail_desc = "INVALID CARD NUMBER FOUND"
        else:
            acct = acct_map.get(int(acct_id))
            if acct is None:
                fail_reason = 101
                fail_desc = "ACCOUNT RECORD NOT FOUND"
            else:
                # Check credit limit: balance = credit - debit + transaction amount
                temp_bal = (Decimal(str(acct["ACCT-CURR-CYC-CREDIT"]))
                            - Decimal(str(acct["ACCT-CURR-CYC-DEBIT"]))
                            + Decimal(str(vals["DALYTRAN-AMT"])))
                if Decimal(str(acct["ACCT-CREDIT-LIMIT"])) < temp_bal:
                    fail_reason = 102
                    fail_desc = "OVERLIMIT TRANSACTION"
                tran_ts = str(vals.get("DALYTRAN-ORIG-TS", ""))[:10]
                exp_date = str(acct["ACCT-EXPIRAION-DATE"]).strip()
                if exp_date and tran_ts and exp_date < tran_ts:
                    fail_reason = 103
                    fail_desc = "TRANSACTION RECEIVED AFTER ACCT EXPIRATION"

        if fail_reason:
            rejects.append(rec.ljust(350)[:350] + str(fail_reason).zfill(4) + fail_desc.ljust(76))
        else:
            posted += 1

    return {
        "rc": 0,
        "stdout": f"Posted: {posted} Rejected: {len(rejects)}",
        "DALYREJS": rejects,
    }
