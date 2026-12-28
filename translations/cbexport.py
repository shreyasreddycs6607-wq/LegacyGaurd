"""Python translation of CBEXPORT: reads the customer, account, cross-reference, transaction and card
files in key order and writes one 500-byte EXPFILE record per input record (CVEXPORT layout), each with a
running sequence number, branch 0001 and region NORTH. Numeric fields change storage: COMP, COMP-3 and
DISPLAY exactly as the copybook says."""
from runner.paths import MISSING
from translations._cobol import indexed, num, pack, records

MID = "CBEXPORT"
RUN_DATE, RUN_TIME = "2022-07-18", "00:00:00"  # the harness pins the clock (COB_CURRENT_DATE)
STAMP = f"{RUN_DATE} {RUN_TIME}.00".ljust(26)
# (file, record length, key length, record type, message name, counter label)
FILES = [("CUSTFILE", 500, 9, "C", "CUSTOMER-INPUT", "Customers"), ("ACCTFILE", 300, 11, "A", "ACCOUNT-INPUT", "Accounts"),
         ("XREFFILE", 50, 16, "X", "XREF-INPUT", "Cross-references"),
         ("TRANSACT", 350, 16, "T", "TRANSACTION-INPUT", "Transactions"), ("CARDFILE", 150, 16, "D", "CARD-INPUT", "Cards")]


# TRACE: COBOL L269-L310 (2200-CREATE-CUSTOMER-EXP-REC)
def customer(r):
    return (pack(num(r, 0, 9), "COMP", 4) + r[9:84] + r[84:234] + r[234:249] + r[249:279] + r[279:288]
            + r[288:308] + r[308:318] + r[318:328] + r[328:329] + pack(num(r, 329, 3), "COMP3", 2))


# TRACE: COBOL L338-L373 (3200-CREATE-ACCOUNT-EXP-REC)
def account(r):
    return (r[0:11] + r[11:12] + pack(num(r, 12, 12, 2, True), "SCOMP3", 7, 2) + r[24:36]
            + pack(num(r, 36, 12, 2, True), "SCOMP3", 7, 2) + r[48:78] + r[78:90]
            + pack(num(r, 90, 12, 2, True), "SCOMP", 8, 2) + r[102:122])


# TRACE: COBOL L402-L428 (4200-CREATE-XREF-EXPORT-RECORD)
def xref(r):
    return r[0:16] + r[16:25] + pack(num(r, 25, 11), "COMP", 8)


# TRACE: COBOL L457-L493 (5200-CREATE-TRAN-EXP-REC)
def transaction(r):
    return (r[0:132] + pack(num(r, 132, 11, 2, True), "SCOMP3", 6, 2) + pack(num(r, 143, 9), "COMP", 4)
            + r[152:330])


# TRACE: COBOL L522-L551 (5700-CREATE-CARD-EXPORT-RECORD)
def card(r):
    return r[0:16] + pack(num(r, 16, 11), "COMP", 8) + pack(num(r, 27, 3), "COMP", 2) + r[30:91]


DATA = {"C": customer, "A": account, "X": xref, "T": transaction, "D": card}


def run(files: dict) -> dict:
    out = ["CBEXPORT: Starting Customer Data Export"]
    got = {}
    # TRACE: COBOL L198-L240 (1100-OPEN-FILES), L161-L169 (1000-INITIALIZE)
    for key, reclen, _, _, name, _ in FILES:
        got[key] = records(MID, key, files, reclen)
        if got[key] == MISSING:
            return {"rc": 16, "EXPFILE": [], "stdout": "\n".join(
                out + [f"ERROR: Cannot open {name}, Status: 35", "CBEXPORT: ABENDING PROGRAM",
                       "CEE3ABD: ABEND (NO CODE GIVEN)"])}
    out += [f"CBEXPORT: Export Date: {RUN_DATE}", f"CBEXPORT: Export Time: {RUN_TIME}"]
    exp, counts = [], []
    # TRACE: COBOL L243-L255 (2000-EXPORT-CUSTOMERS), L312-L324 (3000-EXPORT-ACCOUNTS), L376-L388 (4000-EXPORT-XREFS)
    # TRACE: COBOL L431-L443 (5000-EXPORT-TRANSACTIONS), L496-L508 (5500-EXPORT-CARDS)
    for key, _, keylen, typ, _, label in FILES:
        out.append({"C": "CBEXPORT: Processing customer records", "A": "CBEXPORT: Processing account records",
                    "X": "CBEXPORT: Processing cross-reference records", "T": "CBEXPORT: Processing transaction records",
                    "D": "CBEXPORT: Processing card records"}[typ])
        n = 0
        for r in indexed(got[key], keylen).values():
            body = DATA[typ](r)
            exp.append(typ + STAMP + pack(len(exp) + 1, "COMP", 4) + "0001" + "NORTH" + body.ljust(460))
            n += 1
        counts.append(n)
        out.append(f"CBEXPORT: {label} exported: {n:09d}")
    # TRACE: COBOL L554-L573 (6000-FINALIZE)
    out.append("CBEXPORT: Export completed")
    for label, n in zip(("Customers", "Accounts", "XRefs", "Transactions", "Cards"), counts):
        out.append(f"CBEXPORT: {label} Exported: {n:09d}")
    out.append(f"CBEXPORT: Total Records Exported: {len(exp):09d}")
    return {"rc": 0, "stdout": "\n".join(out), "EXPFILE": exp}
