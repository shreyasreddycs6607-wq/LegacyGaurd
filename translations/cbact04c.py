"""Python translation of CBACT04C's batch logic (the code under test in the parity check).
Reads the same fixed-width input records and returns TRANSACT and rewritten ACCTFILE records."""
from decimal import ROUND_DOWN, Decimal

from runner.codec import decode, encode
from runner.copybook import layout
from runner.paths import MISSING

PARM_DATE = "2022071800"


class Abend(Exception):
    pass


def _wrap(value: Decimal, digits: int) -> Decimal:
    """COBOL store without ON SIZE ERROR drops high-order digits."""
    limit = Decimal(10) ** digits
    sign = -1 if value < 0 else 1
    return sign * (abs(value) % limit)


# TRACE: COBOL L464-L465 (1300-COMPUTE-INTEREST)
def monthly_interest(balance: Decimal, rate: Decimal) -> Decimal:
    # COMPUTE without ROUNDED truncates toward zero.
    return ((balance * rate) / 1200).quantize(Decimal("0.01"), rounding=ROUND_DOWN)


OPEN_ORDER = ("TCATBALF", "XREFFILE", "DISCGRP", "ACCTFILE", "TRANSACT")  # 0000- to 0400-...-OPEN


def run(files: dict[str, list[str]]) -> dict:
    Lt, Lx, Ld, La, Lo = (layout(k) for k in ("TCATBALF", "XREFFILE", "DISCGRP", "ACCTFILE", "TRANSACT"))
    # TRACE: COBOL L234-L250 (0000-TCATBALF-OPEN), L252-L268 (0100-XREFFILE-OPEN), L270-L286 (0200-DISCGRP-OPEN)
    # TRACE: COBOL L289-L305 (0300-ACCTFILE-OPEN), L307-L323 (0400-TRANFILE-OPEN)
    if any(files.get(k) == MISSING for k in OPEN_ORDER):
        # A file that is not there fails its OPEN: the program abends before reading anything, writes
        # no transactions, and leaves ACCTFILE as it was (or absent, if ACCTFILE was the missing one).
        acct = [] if files.get("ACCTFILE") == MISSING else [r for _, r in sorted({r[:11]: r for r in reversed(files["ACCTFILE"])}.items())]
        return {"rc": 16, "TRANSACT": [], "ACCTFILE": acct}

    def load(key, L, keyfn):
        out = {}
        for rec in files[key]:
            k = keyfn(rec)
            if k not in out:  # an indexed file rejects duplicate keys; the first record wins
                out[k] = rec
        return out

    # TRACE: COBOL L325-L348 (1000-TCATBALF-GET-NEXT)
    tcat = load("TCATBALF", Lt, lambda r: r[:17])
    accounts = load("ACCTFILE", La, lambda r: r[:11])
    xref_by_card = load("XREFFILE", Lx, lambda r: r[:16])
    xref_by_acct = {}
    for rec in xref_by_card.values():  # alternate key without duplicates: first wins
        xref_by_acct.setdefault(rec[25:36], rec)
    disc = load("DISCGRP", Ld, lambda r: r[:16])

    out_tx, rc = [], 0
    acct = None
    acct_key = None
    xref = None
    total = Decimal(0)
    rate = Decimal(0)
    suffix = 0
    first = True
    last_acct = None

    # TRACE: COBOL L350-L370 (1050-UPDATE-ACCOUNT)
    def update_account():
        if acct is None or acct_key not in accounts:
            raise Abend("ERROR RE-WRITING ACCOUNT FILE")
        acct["ACCT-CURR-BAL"] = _wrap(acct["ACCT-CURR-BAL"] + total, 10)
        acct["ACCT-CURR-CYC-CREDIT"] = Decimal(0)
        acct["ACCT-CURR-CYC-DEBIT"] = Decimal(0)
        accounts[acct_key] = encode(La, acct)

    try:
        # TRACE: COBOL L188-L222 (PROCEDURE DIVISION)
        for key in sorted(tcat):
            t = decode(Lt, tcat[key])
            acct_id = f"{t['TRANCAT-ACCT-ID']:011d}"
            # TRACE: COBOL L194-L206 (PROCEDURE DIVISION)
            if acct_id != last_acct:
                if not first:
                    update_account()
                first = False
                total = Decimal(0)
                last_acct = acct_id
                # TRACE: COBOL L372-L391 (1100-GET-ACCT-DATA)
                if acct_id not in accounts:
                    raise Abend(f"ACCOUNT NOT FOUND: {acct_id}")
                acct_key, acct = acct_id, decode(La, accounts[acct_id])
                # TRACE: COBOL L393-L413 (1110-GET-XREF-DATA)
                if acct_id not in xref_by_acct:
                    raise Abend(f"ACCOUNT NOT FOUND: {acct_id}")
                xref = decode(Lx, xref_by_acct[acct_id])
            # TRACE: COBOL L415-L440 (1200-GET-INTEREST-RATE), L210-L213 (PROCEDURE DIVISION)
            group = acct["ACCT-GROUP-ID"].ljust(10)[:10]
            dkey = group + t["TRANCAT-TYPE-CD"].ljust(2) + f"{t['TRANCAT-CD']:04d}"
            if dkey in disc:
                rate = decode(Ld, disc[dkey])["DIS-INT-RATE"]
            else:
                # TRACE: COBOL L443-L460 (1200-A-GET-DEFAULT-INT-RATE)
                dkey = "DEFAULT   " + dkey[10:]
                if dkey not in disc:
                    raise Abend("ERROR READING DEFAULT DISCLOSURE GROUP")
                rate = decode(Ld, disc[dkey])["DIS-INT-RATE"]
            # TRACE: COBOL L214-L217 (PROCEDURE DIVISION)
            if rate != 0:
                # TRACE: COBOL L462-L470 (1300-COMPUTE-INTEREST)
                interest = _wrap(monthly_interest(t["TRAN-CAT-BAL"], rate), 9)
                total = _wrap(total + interest, 9)
                # TRACE: COBOL L473-L515 (1300-B-WRITE-TX)
                suffix += 1
                out_tx.append(encode(Lo, {
                    "TRAN-ID": f"{PARM_DATE}{suffix:06d}", "TRAN-TYPE-CD": "01", "TRAN-CAT-CD": 5,
                    "TRAN-SOURCE": "System", "TRAN-DESC": f"Int. for a/c {acct['ACCT-ID']:011d}",
                    "TRAN-AMT": interest, "TRAN-MERCHANT-ID": 0, "TRAN-CARD-NUM": xref["XREF-CARD-NUM"],
                    "TRAN-ORIG-TS": "", "TRAN-PROC-TS": ""}))
        # No final update_account(): CBACT04C's PERFORM UNTIL END-OF-FILE (lines 188-221) exits as soon as
        # the read hits end of file, so its ELSE branch never runs 1050-UPDATE-ACCOUNT for the last account.
        # GnuCOBOL leaves that account's balance unchanged, and so does this translation.
    except Abend:
        # TRACE: COBOL L628-L632 (9999-ABEND-PROGRAM)
        rc = 16
    return {"rc": rc, "TRANSACT": out_tx, "ACCTFILE": [accounts[k] for k in sorted(accounts)]}
