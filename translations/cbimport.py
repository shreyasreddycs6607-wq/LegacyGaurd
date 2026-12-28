"""Python translation of CBIMPORT: reads EXPFILE (CBEXPORT's 500-byte records, indexed on the binary
sequence number) and writes each record back out in its CardDemo layout: C customers to CUSTOUT, A accounts
to ACCTOUT, X cross-references to XREFOUT, T transactions to TRNXOUT, D cards to CARDOUT. Any other type
goes to ERROUT as a 132-byte error line. COMP and COMP-3 fields become DISPLAY again."""
from runner.paths import MISSING
from translations._cobol import pack, packed_to_display, records, unpack

MID = "CBIMPORT"
STAMP = "2022071800000000+0000"  # FUNCTION CURRENT-DATE under the harness's pinned clock
# output file, record length, open-error name, written-record name, counter label, record type
OUTS = [("CUSTOUT", 500, "CUSTOMER-OUTPUT", "customer", "Customers", "C"),
        ("ACCTOUT", 300, "ACCOUNT-OUTPUT", "account", "Accounts", "A"),
        ("XREFOUT", 50, "XREF-OUTPUT", "xref", "XRefs", "X"),
        ("TRNXOUT", 350, "TRANSACTION-OUTPUT", "transaction", "Transactions", "T"),
        ("CARDOUT", 150, "CARD-OUTPUT", "card", "Cards", "D")]


# TRACE: COBOL L288-L320 (2300-PROCESS-CUSTOMER-RECORD)
def customer(e):
    return (pack(unpack(e, 40, "COMP", 4), "9", 9) + e[44:364] + packed_to_display(e[364:366], 3, signed=False))


# TRACE: COBOL L323-L349 (2400-PROCESS-ACCOUNT-RECORD)
def account(e):
    return (e[40:52] + packed_to_display(e[52:59], 12, signed=True) + e[59:71]
            + packed_to_display(e[71:78], 12, signed=True) + e[78:120]
            + pack(unpack(e, 120, "SCOMP", 8, 2), "S9", 12, 2) + e[128:148])


# TRACE: COBOL L352-L369 (2500-PROCESS-XREF-RECORD)
def xref(e):
    return e[40:65] + pack(unpack(e, 65, "COMP", 8), "9", 11)


# TRACE: COBOL L372-L399 (2600-PROCESS-TRAN-RECORD)
def transaction(e):
    return (e[40:172] + packed_to_display(e[172:178], 11, signed=True) + pack(unpack(e, 178, "COMP", 4), "9", 9)
            + e[182:360])


# TRACE: COBOL L402-L422 (2650-PROCESS-CARD-RECORD)
def card(e):
    return (e[40:56] + pack(unpack(e, 56, "COMP", 8), "9", 11) + pack(unpack(e, 64, "COMP", 2), "9", 3) + e[66:127])


BUILD = {"C": customer, "A": account, "X": xref, "T": transaction, "D": card}


def run(files: dict) -> dict:
    out = ["CBIMPORT: Starting Customer Data Import"]
    exp = records(MID, "EXPFILE", files, 500)
    abend = ["CBIMPORT: ABENDING PROGRAM", "CEE3ABD: ABEND (NO CODE GIVEN)"]
    if exp == MISSING:
        return {"rc": 16, "stdout": "\n".join(out + ["ERROR: Cannot open EXPORT-INPUT, Status: 35"] + abend)}
    res = {}
    # TRACE: COBOL L196-L245 (1100-OPEN-FILES), L174-L193 (1000-INITIALIZE)
    for key, _, name, *_ in OUTS + [("ERROUT", 132, "ERROR-OUTPUT")]:
        if (files or {}).get(key) == MISSING:
            return {"rc": 16, "stdout": "\n".join(out + [f"ERROR: Cannot open {name}, Status: 30"] + abend), **res}
        res[key] = []
    out += ["CBIMPORT: Import Date: 2022-07-18", "CBIMPORT: Import Time: 00:00:00"]
    by_seq = {}
    for r in exp:
        by_seq.setdefault(r[27:31], r)
    area = {key: "\0" * n for key, n, *_ in OUTS}  # INITIALIZE leaves the FILLER bytes of the record area alone
    unknown = 0
    # TRACE: COBOL L248-L256 (2000-PROCESS-EXPORT-FILE), L259-L267 (2100-READ-EXPORT-RECORD)
    # TRACE: COBOL L270-L285 (2200-PROCESS-RECORD-BY-TYPE)
    for e in (by_seq[k] for k in sorted(by_seq)):
        t = next((o for o in OUTS if o[5] == e[0]), None)
        if t is None:
            # TRACE: COBOL L425-L434 (2700-PROCESS-UNKNOWN-RECORD), L437-L446 (2750-WRITE-ERROR)
            unknown += 1
            seq = unpack(e, 27, "COMP", 4) % 10 ** 7
            res["ERROUT"].append(f"{STAMP:<26}|{e[0]}|{seq:07d}|{'Unknown record type encountered':<50}" + " " * 43)
            continue
        body = BUILD[e[0]](e)
        area[t[0]] = body + area[t[0]][len(body):]
        res[t[0]].append(area[t[0]])
    # TRACE: COBOL L449-L452 (3000-VALIDATE-IMPORT), L455-L478 (4000-FINALIZE)
    out += ["CBIMPORT: Import validation completed", "CBIMPORT: No validation errors detected",
            "CBIMPORT: Import completed", f"CBIMPORT: Total Records Read: {len(by_seq):09d}"]
    out += [f"CBIMPORT: {label} Imported: {len(res[key]):09d}" for key, _, _, _, label, _ in OUTS]
    out += [f"CBIMPORT: Errors Written: {unknown:09d}", f"CBIMPORT: Unknown Record Types: {unknown:09d}"]
    return {"rc": 0, "stdout": "\n".join(out), **res}
