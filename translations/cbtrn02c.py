"""Python translation of CBTRN02C: validate each daily transaction (card in XREF, account found, within
the credit limit, not after the account's expiry), then post it: write TRANFILE, add the amount to its
category balance in TCATBALF (creating the record if needed) and to the account in ACCTFILE.
Rejects go to DALYREJS with a reason code. Matches GnuCOBOL record for record."""
import datetime

from runner import programs
from runner.paths import MISSING
from translations._cobol import get, indexed, open_abend, put, records, trunc

MID = "CBTRN02C"
# In the order the program opens them; a reclen of 0 marks an output file.
OPENS = [("DALYTRAN", 350, "ERROR OPENING DALYTRAN"), ("TRANFILE", 0, "ERROR OPENING TRANSACTION FILE"),
         ("XREFFILE", 50, "ERROR OPENING CROSS REF FILE"), ("DALYREJS", 0, "ERROR OPENING DALY REJECTS FILE"),
         ("ACCTFILE", 300, "ERROR OPENING ACCOUNT MASTER FILE"),
         ("TCATBALF", 50, "ERROR OPENING TRANSACTION BALANCE FILE")]


# TRACE: COBOL L403-L413 (1500-B-LOOKUP-ACCT)
def within_limit(limit, temp_bal) -> bool:
    return limit >= temp_bal


def run(files: dict) -> dict:
    got = {key: records(MID, key, files, reclen) if reclen else (files or {}).get(key)
           for key, reclen, _ in OPENS}
    # TRACE: COBOL L236-L252 (0000-DALYTRAN-OPEN), L254-L270 (0100-TRANFILE-OPEN), L273-L289 (0200-XREFFILE-OPEN)
    # TRACE: COBOL L291-L307 (0300-DALYREJS-OPEN), L309-L325 (0400-ACCTFILE-OPEN), L327-L343 (0500-TCATBALF-OPEN)
    for key, reclen, msg in OPENS:
        if got[key] == MISSING:  # the run abends at this OPEN; the I-O files keep what was loaded into them
            loaded = {k: [] if got[k] == MISSING else list(indexed(got[k], n).values())
                      for k, n in (("ACCTFILE", 11), ("TCATBALF", 17))}
            return {**open_abend(MID, msg, "35" if reclen else "30"), "TRANFILE": [], "DALYREJS": [], **loaded}
    spec = programs.spec(MID)
    DL, AL, CL = spec.layout("DALYTRAN"), spec.layout("ACCTFILE"), spec.layout("TCATBALF")
    xref = indexed(got["XREFFILE"], 16)
    accts = indexed(got["ACCTFILE"], 11)
    tcat = indexed(got["TCATBALF"], 17)
    out, posted, rejects = [f"START OF EXECUTION OF PROGRAM {MID}"], {}, []
    now = datetime.datetime.now()
    proc_ts = now.strftime("%Y-%m-%d-%H.%M.%S.") + f"{now.microsecond // 10000:02d}0000"
    # TRACE: COBOL L202-L219 (PROCEDURE DIVISION), L345-L369 (1000-DALYTRAN-GET-NEXT)
    for d in got["DALYTRAN"]:
        amt = get(d, DL, "DALYTRAN-AMT")
        # TRACE: COBOL L370-L378 (1500-VALIDATE-TRAN)
        reason, desc = 0, ""
        # TRACE: COBOL L380-L392 (1500-A-LOOKUP-XREF)
        x = xref.get(d[262:278])
        if x is None:
            reason, desc = 100, "INVALID CARD NUMBER FOUND"
        else:
            # TRACE: COBOL L393-L422 (1500-B-LOOKUP-ACCT)
            acct_id = x[25:36]
            a = accts.get(acct_id)
            if a is None:
                reason, desc = 101, "ACCOUNT RECORD NOT FOUND"
            else:
                temp = trunc(get(a, AL, "ACCT-CURR-CYC-CREDIT") - get(a, AL, "ACCT-CURR-CYC-DEBIT") + amt, 11, 2)
                if not within_limit(get(a, AL, "ACCT-CREDIT-LIMIT"), temp):
                    reason, desc = 102, "OVERLIMIT TRANSACTION"
                if not a[get_offset(AL, "ACCT-EXPIRAION-DATE"):][:10] >= d[278:288]:
                    reason, desc = 103, "TRANSACTION RECEIVED AFTER ACCT EXPIRATION"
        # TRACE: COBOL L446-L465 (2500-WRITE-REJECT-REC), L211-L216 (PROCEDURE DIVISION)
        if reason:
            rejects.append(d + f"{reason:04d}" + desc.ljust(76))
            continue
        # TRACE: COBOL L467-L501 (2700-UPDATE-TCATBAL)
        key = acct_id + d[16:18] + d[18:22]
        if key in tcat:
            # TRACE: COBOL L526-L542 (2700-B-UPDATE-TCATBAL-REC)
            tcat[key] = put(tcat[key], CL, "TRAN-CAT-BAL", get(tcat[key], CL, "TRAN-CAT-BAL") + amt)
        else:
            # TRACE: COBOL L503-L524 (2700-A-CREATE-TCATBAL-REC)
            out.append(f"TCATBAL record not found for key : {key}.. Creating.")
            tcat[key] = put(key + " " * 33, CL, "TRAN-CAT-BAL", amt)
        # TRACE: COBOL L545-L560 (2800-UPDATE-ACCOUNT-REC)
        a = put(a, AL, "ACCT-CURR-BAL", get(a, AL, "ACCT-CURR-BAL") + amt)
        side = "ACCT-CURR-CYC-CREDIT" if amt >= 0 else "ACCT-CURR-CYC-DEBIT"
        accts[acct_id] = put(a, AL, side, get(a, AL, side) + amt)
        # TRACE: COBOL L562-L579 (2900-WRITE-TRANSACTION-FILE), L424-L444 (2000-POST-TRANSACTION)
        if d[:16] in posted:  # TRANFILE is indexed on TRAN-ID: a second WRITE of the same id fails (status 22)
            out += ["ERROR WRITING TO TRANSACTION FILE", "FILE STATUS IS: NNNN0022", "ABENDING PROGRAM",
                    "CEE3ABD: ABEND CODE +000000999"]
            return files_out(16, out, posted, rejects, accts, tcat)
        posted[d[:16]] = d[:304] + proc_ts + " " * 20
    # TRACE: COBOL L227-L232 (PROCEDURE DIVISION)
    n = len(got["DALYTRAN"])
    out += [f"TRANSACTIONS PROCESSED :{n:09d}", f"TRANSACTIONS REJECTED  :{len(rejects):09d}",
            f"END OF EXECUTION OF PROGRAM {MID}"]
    return files_out(4 if rejects else 0, out, posted, rejects, accts, tcat)


def files_out(rc, out, posted, rejects, accts, tcat) -> dict:
    """Indexed files read back in key order, as the run's unload sees them."""
    return {"rc": rc, "stdout": "\n".join(out), "TRANFILE": [posted[k] for k in sorted(posted)], "DALYREJS": rejects,
            "ACCTFILE": list(accts.values()), "TCATBALF": [tcat[k] for k in sorted(tcat)]}


def get_offset(layout, name):
    return next(f.offset for f in layout if f.name == name)
