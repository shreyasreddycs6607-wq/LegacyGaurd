"""Python translation of CBSTM03B: Does file processing related to Transact Report.

Written by rule by runner/cobol2py.py, not by hand and not by an AI: one function per paragraph, one statement per
statement. translations/_machine.py holds what the statements do, and the files. The translations in other
languages are made from this one (runner/polyglot.py)."""
from translations._machine import GoBack, GoTo, move, play, Program

DATA = r"""
FILE:
01 FD-TRNXFILE-REC
    05 FD-TRNXS-ID
    10 FD-TRNX-CARD PIC X(16)
    10 FD-TRNX-ID PIC X(16)
    05 FD-ACCT-DATA PIC X(318)
01 FD-XREFFILE-REC
    05 FD-XREF-CARD-NUM PIC X(16)
    05 FD-XREF-DATA PIC X(34)
01 FD-CUSTFILE-REC
    05 FD-CUST-ID PIC X(09)
    05 FD-CUST-DATA PIC X(491)
01 FD-ACCTFILE-REC
    05 FD-ACCT-ID PIC 9(11)
    05 FD-ACCT-DATA PIC X(289)
WORKING:
01 TRNXFILE-STATUS
    05 TRNXFILE-STAT1 PIC X
    05 TRNXFILE-STAT2 PIC X
01 XREFFILE-STATUS
    05 XREFFILE-STAT1 PIC X
    05 XREFFILE-STAT2 PIC X
01 CUSTFILE-STATUS
    05 CUSTFILE-STAT1 PIC X
    05 CUSTFILE-STAT2 PIC X
01 ACCTFILE-STATUS
    05 ACCTFILE-STAT1 PIC X
    05 ACCTFILE-STAT2 PIC X
LINKAGE:
01 LK-M03B-AREA
    05 LK-M03B-DD PIC X(08)
    05 LK-M03B-OPER PIC X(01)
        88 M03B-OPEN VALUE 'O'
        88 M03B-CLOSE VALUE 'C'
        88 M03B-READ VALUE 'R'
        88 M03B-READ-K VALUE 'K'
        88 M03B-WRITE VALUE 'W'
        88 M03B-REWRITE VALUE 'Z'
    05 LK-M03B-RC PIC X(02)
    05 LK-M03B-KEY PIC X(25)
    05 LK-M03B-KEY-LN PIC S9(4)
    05 LK-M03B-FLDT PIC X(1000)
"""


# TRACE: COBOL L116-L128 (0000-START)
def p_0000_start(w):
    if w["LK-M03B-DD"] == 'TRNXFILE':
        w.perform(p_1000_trnxfile_proc, p_1999_exit)
    elif w["LK-M03B-DD"] == 'XREFFILE':
        w.perform(p_2000_xreffile_proc, p_2999_exit)
    elif w["LK-M03B-DD"] == 'CUSTFILE':
        w.perform(p_3000_custfile_proc, p_3999_exit)
    elif w["LK-M03B-DD"] == 'ACCTFILE':
        w.perform(p_4000_acctfile_proc, p_4999_exit)
    else:
        raise GoTo(p_9999_goback)


# TRACE: COBOL L130-L131 (9999-GOBACK)
def p_9999_goback(w):
    raise GoBack


# TRACE: COBOL L133-L149 (1000-TRNXFILE-PROC)
def p_1000_trnxfile_proc(w):
    # TRACE: COBOL L135-L138 (1000-TRNXFILE-PROC)
    if w.on("M03B-OPEN"):
        w.open("TRNX-FILE", "INPUT")
        raise GoTo(p_1900_exit)
    # TRACE: COBOL L140-L144 (1000-TRNXFILE-PROC)
    if w.on("M03B-READ"):
        w.read("TRNX-FILE", w["LK-M03B-FLDT"])
        raise GoTo(p_1900_exit)
    # TRACE: COBOL L146-L149 (1000-TRNXFILE-PROC)
    if w.on("M03B-CLOSE"):
        w.close("TRNX-FILE")
        raise GoTo(p_1900_exit)


# TRACE: COBOL L151-L152 (1900-EXIT)
def p_1900_exit(w):
    move(w["TRNXFILE-STATUS"], w["LK-M03B-RC"])


# TRACE: COBOL L154-L155 (1999-EXIT)
def p_1999_exit(w):
    pass


# TRACE: COBOL L157-L173 (2000-XREFFILE-PROC)
def p_2000_xreffile_proc(w):
    # TRACE: COBOL L159-L162 (2000-XREFFILE-PROC)
    if w.on("M03B-OPEN"):
        w.open("XREF-FILE", "INPUT")
        raise GoTo(p_2900_exit)
    # TRACE: COBOL L164-L168 (2000-XREFFILE-PROC)
    if w.on("M03B-READ"):
        w.read("XREF-FILE", w["LK-M03B-FLDT"])
        raise GoTo(p_2900_exit)
    # TRACE: COBOL L170-L173 (2000-XREFFILE-PROC)
    if w.on("M03B-CLOSE"):
        w.close("XREF-FILE")
        raise GoTo(p_2900_exit)


# TRACE: COBOL L175-L176 (2900-EXIT)
def p_2900_exit(w):
    move(w["XREFFILE-STATUS"], w["LK-M03B-RC"])


# TRACE: COBOL L178-L179 (2999-EXIT)
def p_2999_exit(w):
    pass


# TRACE: COBOL L181-L198 (3000-CUSTFILE-PROC)
def p_3000_custfile_proc(w):
    # TRACE: COBOL L183-L186 (3000-CUSTFILE-PROC)
    if w.on("M03B-OPEN"):
        w.open("CUST-FILE", "INPUT")
        raise GoTo(p_3900_exit)
    # TRACE: COBOL L188-L193 (3000-CUSTFILE-PROC)
    if w.on("M03B-READ-K"):
        move(w["LK-M03B-KEY"].part(1, w["LK-M03B-KEY-LN"]), w["FD-CUST-ID"])
        w.find("CUST-FILE", w["LK-M03B-FLDT"])
        raise GoTo(p_3900_exit)
    # TRACE: COBOL L195-L198 (3000-CUSTFILE-PROC)
    if w.on("M03B-CLOSE"):
        w.close("CUST-FILE")
        raise GoTo(p_3900_exit)


# TRACE: COBOL L200-L201 (3900-EXIT)
def p_3900_exit(w):
    move(w["CUSTFILE-STATUS"], w["LK-M03B-RC"])


# TRACE: COBOL L203-L204 (3999-EXIT)
def p_3999_exit(w):
    pass


# TRACE: COBOL L206-L223 (4000-ACCTFILE-PROC)
def p_4000_acctfile_proc(w):
    # TRACE: COBOL L208-L211 (4000-ACCTFILE-PROC)
    if w.on("M03B-OPEN"):
        w.open("ACCT-FILE", "INPUT")
        raise GoTo(p_4900_exit)
    # TRACE: COBOL L213-L218 (4000-ACCTFILE-PROC)
    if w.on("M03B-READ-K"):
        move(w["LK-M03B-KEY"].part(1, w["LK-M03B-KEY-LN"]), w["FD-ACCT-ID"])
        w.find("ACCT-FILE", w["LK-M03B-FLDT"])
        raise GoTo(p_4900_exit)
    # TRACE: COBOL L220-L223 (4000-ACCTFILE-PROC)
    if w.on("M03B-CLOSE"):
        w.close("ACCT-FILE")
        raise GoTo(p_4900_exit)


# TRACE: COBOL L225-L226 (4900-EXIT)
def p_4900_exit(w):
    move(w["ACCTFILE-STATUS"], w["LK-M03B-RC"])


# TRACE: COBOL L228-L229 (4999-EXIT)
def p_4999_exit(w):
    pass


PROGRAM = Program("CBSTM03B", DATA, [
    p_0000_start, p_9999_goback, p_1000_trnxfile_proc, p_1900_exit, p_1999_exit, p_2000_xreffile_proc, p_2900_exit, p_2999_exit,
    p_3000_custfile_proc, p_3900_exit, p_3999_exit, p_4000_acctfile_proc, p_4900_exit, p_4999_exit], using=('LK-M03B-AREA',), files={'TRNX-FILE': ('TRNXFILE', 'FD-TRNXFILE-REC', 'TRNXFILE-STATUS'), 'XREF-FILE': ('XREFFILE', 'FD-XREFFILE-REC', 'XREFFILE-STATUS'), 'CUST-FILE': ('CUSTFILE', 'FD-CUSTFILE-REC', 'CUSTFILE-STATUS', 'FD-CUST-ID', ''), 'ACCT-FILE': ('ACCTFILE', 'FD-ACCTFILE-REC', 'ACCTFILE-STATUS', 'FD-ACCT-ID', '')})


def run(files: dict) -> dict:
    return play(PROGRAM, files)
