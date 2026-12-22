"""Python translation of CBTRN01C: for each daily transaction, look the card up in XREFFILE and the
account in ACCTFILE, and DISPLAY what was found. Matches GnuCOBOL line for line, including two
behaviours of the original: after the last READ hits end of file the loop body still runs once,
so the last card is looked up again (or, on an empty file, a blank card is reported as unverified)."""
from runner.paths import MISSING
from translations._cobol import indexed, open_abend, records

OPENS = [("DALYTRAN", 350, "DAILY TRANSACTION FILE"), ("CUSTFILE", 500, "CUSTOMER FILE"),
         ("XREFFILE", 50, "CROSS REF FILE"), ("CARDFILE", 150, "CARD FILE"),
         ("ACCTFILE", 300, "ACCOUNT FILE"), ("TRANFILE", 350, "TRANSACTION FILE")]


def lookup_key(card: str) -> str:
    return card


def run(files: dict) -> dict:
    got = {}
    for key, reclen, name in OPENS:
        got[key] = records("CBTRN01C", key, files, reclen)
        if got[key] == MISSING:
            return open_abend("CBTRN01C", f"ERROR OPENING {name}")
    xref = {lookup_key(k): v for k, v in indexed(got["XREFFILE"], 16).items()}
    accts = indexed(got["ACCTFILE"], 11)
    out = ["START OF EXECUTION OF PROGRAM CBTRN01C"]
    daily = got["DALYTRAN"]
    last = daily[-1] if daily else " " * 350
    for tran, shown in [(t, True) for t in daily] + [(last, False)]:
        if shown:
            out.append(tran)
        card, tran_id = tran[262:278], tran[:16]
        x = xref.get(card)
        if x is None:
            out += ["INVALID CARD NUMBER FOR XREF",
                    f"CARD NUMBER {card} COULD NOT BE VERIFIED. SKIPPING TRANSACTION ID-{tran_id}"]
            continue
        out += ["SUCCESSFUL READ OF XREF", f"CARD NUMBER: {card}", f"ACCOUNT ID : {x[25:36]}", f"CUSTOMER ID: {x[16:25]}"]
        if x[25:36] in accts:
            out.append("SUCCESSFUL READ OF ACCOUNT FILE")
        else:
            out += ["INVALID ACCOUNT NUMBER FOUND", f"ACCOUNT {x[25:36]} NOT FOUND"]
    out.append("END OF EXECUTION OF PROGRAM CBTRN01C")
    return {"rc": 0, "stdout": "\n".join(out)}
