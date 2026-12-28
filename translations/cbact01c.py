"""Python translation of CBACT01C: reads ACCTFILE (indexed, 300-byte CVACT01Y) in key order, DISPLAYs each
account, and writes three files per account:
  OUTFILE  107-byte copy with the reissue date reformatted to YYYYMMDD by COBDATFT and a COMP-3 cycle debit,
  ARRYFILE 110-byte record holding a 5-entry table (balance, COMP-3 debit) with fixed demo values,
  VBRCFILE two variable-length records, 12 and 39 bytes.
Kept quirk: the cycle debit is only set (to 2525.00) when the account's debit is zero; otherwise the output
keeps whatever the record area held before (NUL bytes for the first record)."""
from runner.paths import MISSING
from translations._cobol import indexed, num, open_abend, pack, records

MID = "CBACT01C"
OUTPUTS = ("OUTFILE", "ARRYFILE", "VBRCFILE")


# TRACE: COBOL L200-L213 (1100-DISPLAY-ACCT-RECORD)
def shown(r: str, offset: int) -> str:
    """DISPLAY of a PIC S9(10)V99 field: its 12 digits, then the sign."""
    v = num(r, offset, 12, 2, True)
    return f"{int(abs(v) * 100):012d}{'-' if v < 0 else '+'}"


def s9(r: str, offset: int) -> str:  # MOVE between two PIC S9(10)V99 DISPLAY fields
    return pack(num(r, offset, 12, 2, True), "S9", 12, 2)


def run(files: dict) -> dict:
    accts = records(MID, "ACCTFILE", files, 300)
    # TRACE: COBOL L317-L333 (0000-ACCTFILE-OPEN)
    if accts == MISSING:
        return {**open_abend(MID, "ERROR OPENING ACCTFILE"), **{k: [] for k in OUTPUTS}}
    opened = {}
    # TRACE: COBOL L334-L350 (2000-OUTFILE-OPEN), L352-L368 (3000-ARRFILE-OPEN), L370-L386 (4000-VBRFILE-OPEN)
    for k, msg in zip(OUTPUTS, ("ERROR OPENING OUTFILE", "ERROR OPENING ARRAYFILE", "ERROR OPENING VBRC FILE")):
        if (files or {}).get(k) == MISSING:
            return {**open_abend(MID, msg + "30", "30"), **opened}
        opened[k] = []
    out, debit = [f"START OF EXECUTION OF PROGRAM {MID}"], "\0" * 7
    # TRACE: COBOL L165-L198 (1000-ACCTFILE-GET-NEXT), L147-L154 (PROCEDURE DIVISION)
    for r in indexed(accts, 11).values():
        # TRACE: COBOL L200-L213 (1100-DISPLAY-ACCT-RECORD)
        out += [f"ACCT-ID                 :{r[0:11]}", f"ACCT-ACTIVE-STATUS      :{r[11]}",
                f"ACCT-CURR-BAL           :{shown(r, 12)}", f"ACCT-CREDIT-LIMIT       :{shown(r, 24)}",
                f"ACCT-CASH-CREDIT-LIMIT  :{shown(r, 36)}", f"ACCT-OPEN-DATE          :{r[48:58]}",
                f"ACCT-EXPIRAION-DATE     :{r[58:68]}", f"ACCT-REISSUE-DATE       :{r[68:78]}",
                f"ACCT-CURR-CYC-CREDIT    :{shown(r, 78)}", f"ACCT-CURR-CYC-DEBIT     :{shown(r, 90)}",
                f"ACCT-GROUP-ID           :{r[112:122]}", "-" * 49]
        # TRACE: COBOL L215-L240 (1300-POPUL-ACCT-RECORD)
        reissue = (r[68:72] + r[73:75] + r[76:78]).ljust(10)  # COBDATFT: YYYY-MM-DD in, YYYYMMDD out
        if num(r, 90, 12, 2, True) == 0:
            debit = pack(2525, "SCOMP3", 7, 2)
        # TRACE: COBOL L242-L251 (1350-WRITE-ACCT-RECORD)
        opened["OUTFILE"].append(r[0:12] + s9(r, 12) + s9(r, 24) + s9(r, 36) + r[48:68] + reissue + s9(r, 78)
                                 + debit + r[112:122])
        # TRACE: COBOL L253-L261 (1400-POPUL-ARRAY-RECORD), L263-L274 (1450-WRITE-ARRY-RECORD)
        bal = s9(r, 12)
        table = [(bal, 1005), (bal, 1525), (pack(-1025, "S9", 12, 2), -2500), (pack(0, "S9", 12, 2), 0),
                 (pack(0, "S9", 12, 2), 0)]
        opened["ARRYFILE"].append(r[0:11] + "".join(b + pack(d, "SCOMP3", 7, 2) for b, d in table) + " " * 4)
        # TRACE: COBOL L276-L285 (1500-POPUL-VBRC-RECORD), L287-L300 (1550-WRITE-VB1-RECORD), L302-L315 (1575-WRITE-VB2-RECORD)
        vb1, vb2 = r[0:12], r[0:11] + bal + s9(r, 24) + r[68:72]
        out += [f"VBRC-REC1:{vb1}", f"VBRC-REC2:{vb2}", r]
        opened["VBRCFILE"] += [vb1, vb2]
    out.append(f"END OF EXECUTION OF PROGRAM {MID}")
    return {"rc": 0, "stdout": "\n".join(out), **opened}
