"""Python translation of CBTRN01C: Post the records from daily transaction file.

Written by rule by runner/cobol2py.py, not by hand and not by an AI: one function per paragraph, one statement per
statement. translations/_machine.py holds what the statements do, and the files. The translations in other
languages are made from this one (runner/polyglot.py)."""
from translations._machine import GoBack, move, play, Program, store

DATA = r"""
FILE:
01 FD-TRAN-RECORD
    05 FD-TRAN-ID PIC X(16)
    05 FD-CUST-DATA PIC X(334)
01 FD-CUSTFILE-REC
    05 FD-CUST-ID PIC 9(09)
    05 FD-CUST-DATA PIC X(491)
01 FD-XREFFILE-REC
    05 FD-XREF-CARD-NUM PIC X(16)
    05 FD-XREF-DATA PIC X(34)
01 FD-CARDFILE-REC
    05 FD-CARD-NUM PIC X(16)
    05 FD-CARD-DATA PIC X(134)
01 FD-ACCTFILE-REC
    05 FD-ACCT-ID PIC 9(11)
    05 FD-ACCT-DATA PIC X(289)
01 FD-TRANFILE-REC
    05 FD-TRANS-ID PIC X(16)
    05 FD-ACCT-DATA PIC X(334)
WORKING:
01 DALYTRAN-RECORD
    05 DALYTRAN-ID PIC X(16)
    05 DALYTRAN-TYPE-CD PIC X(02)
    05 DALYTRAN-CAT-CD PIC 9(04)
    05 DALYTRAN-SOURCE PIC X(10)
    05 DALYTRAN-DESC PIC X(100)
    05 DALYTRAN-AMT PIC S9(09)V99
    05 DALYTRAN-MERCHANT-ID PIC 9(09)
    05 DALYTRAN-MERCHANT-NAME PIC X(50)
    05 DALYTRAN-MERCHANT-CITY PIC X(50)
    05 DALYTRAN-MERCHANT-ZIP PIC X(10)
    05 DALYTRAN-CARD-NUM PIC X(16)
    05 DALYTRAN-ORIG-TS PIC X(26)
    05 DALYTRAN-PROC-TS PIC X(26)
    05 FILLER PIC X(20)
01 DALYTRAN-STATUS
    05 DALYTRAN-STAT1 PIC X
    05 DALYTRAN-STAT2 PIC X
01 CUSTOMER-RECORD
    05 CUST-ID PIC 9(09)
    05 CUST-FIRST-NAME PIC X(25)
    05 CUST-MIDDLE-NAME PIC X(25)
    05 CUST-LAST-NAME PIC X(25)
    05 CUST-ADDR-LINE-1 PIC X(50)
    05 CUST-ADDR-LINE-2 PIC X(50)
    05 CUST-ADDR-LINE-3 PIC X(50)
    05 CUST-ADDR-STATE-CD PIC X(02)
    05 CUST-ADDR-COUNTRY-CD PIC X(03)
    05 CUST-ADDR-ZIP PIC X(10)
    05 CUST-PHONE-NUM-1 PIC X(15)
    05 CUST-PHONE-NUM-2 PIC X(15)
    05 CUST-SSN PIC 9(09)
    05 CUST-GOVT-ISSUED-ID PIC X(20)
    05 CUST-DOB-YYYY-MM-DD PIC X(10)
    05 CUST-EFT-ACCOUNT-ID PIC X(10)
    05 CUST-PRI-CARD-HOLDER-IND PIC X(01)
    05 CUST-FICO-CREDIT-SCORE PIC 9(03)
    05 FILLER PIC X(168)
01 CUSTFILE-STATUS
    05 CUSTFILE-STAT1 PIC X
    05 CUSTFILE-STAT2 PIC X
01 CARD-XREF-RECORD
    05 XREF-CARD-NUM PIC X(16)
    05 XREF-CUST-ID PIC 9(09)
    05 XREF-ACCT-ID PIC 9(11)
    05 FILLER PIC X(14)
01 XREFFILE-STATUS
    05 XREFFILE-STAT1 PIC X
    05 XREFFILE-STAT2 PIC X
01 CARD-RECORD
    05 CARD-NUM PIC X(16)
    05 CARD-ACCT-ID PIC 9(11)
    05 CARD-CVV-CD PIC 9(03)
    05 CARD-EMBOSSED-NAME PIC X(50)
    05 CARD-EXPIRAION-DATE PIC X(10)
    05 CARD-ACTIVE-STATUS PIC X(01)
    05 FILLER PIC X(59)
01 CARDFILE-STATUS
    05 CARDFILE-STAT1 PIC X
    05 CARDFILE-STAT2 PIC X
01 ACCOUNT-RECORD
    05 ACCT-ID PIC 9(11)
    05 ACCT-ACTIVE-STATUS PIC X(01)
    05 ACCT-CURR-BAL PIC S9(10)V99
    05 ACCT-CREDIT-LIMIT PIC S9(10)V99
    05 ACCT-CASH-CREDIT-LIMIT PIC S9(10)V99
    05 ACCT-OPEN-DATE PIC X(10)
    05 ACCT-EXPIRAION-DATE PIC X(10)
    05 ACCT-REISSUE-DATE PIC X(10)
    05 ACCT-CURR-CYC-CREDIT PIC S9(10)V99
    05 ACCT-CURR-CYC-DEBIT PIC S9(10)V99
    05 ACCT-ADDR-ZIP PIC X(10)
    05 ACCT-GROUP-ID PIC X(10)
    05 FILLER PIC X(178)
01 ACCTFILE-STATUS
    05 ACCTFILE-STAT1 PIC X
    05 ACCTFILE-STAT2 PIC X
01 TRAN-RECORD
    05 TRAN-ID PIC X(16)
    05 TRAN-TYPE-CD PIC X(02)
    05 TRAN-CAT-CD PIC 9(04)
    05 TRAN-SOURCE PIC X(10)
    05 TRAN-DESC PIC X(100)
    05 TRAN-AMT PIC S9(09)V99
    05 TRAN-MERCHANT-ID PIC 9(09)
    05 TRAN-MERCHANT-NAME PIC X(50)
    05 TRAN-MERCHANT-CITY PIC X(50)
    05 TRAN-MERCHANT-ZIP PIC X(10)
    05 TRAN-CARD-NUM PIC X(16)
    05 TRAN-ORIG-TS PIC X(26)
    05 TRAN-PROC-TS PIC X(26)
    05 FILLER PIC X(20)
01 TRANFILE-STATUS
    05 TRANFILE-STAT1 PIC X
    05 TRANFILE-STAT2 PIC X
01 IO-STATUS
    05 IO-STAT1 PIC X
    05 IO-STAT2 PIC X
01 TWO-BYTES-BINARY PIC 9(4) BINARY
01 TWO-BYTES-ALPHA REDEFINES TWO-BYTES-BINARY
    05 TWO-BYTES-LEFT PIC X
    05 TWO-BYTES-RIGHT PIC X
01 IO-STATUS-04
    05 IO-STATUS-0401 PIC 9 VALUE 0
    05 IO-STATUS-0403 PIC 999 VALUE 0
01 APPL-RESULT PIC S9(9) COMP
        88 APPL-AOK VALUE 0
        88 APPL-EOF VALUE 16
01 END-OF-DAILY-TRANS-FILE PIC X(01) VALUE 'N'
01 ABCODE PIC S9(9) BINARY
01 TIMING PIC S9(9) BINARY
01 WS-MISC-VARIABLES
    05 WS-XREF-READ-STATUS PIC 9(04)
    05 WS-ACCT-READ-STATUS PIC 9(04)
"""


# TRACE: COBOL L155-L197 (MAIN-PARA)
def main_para(w):
    # TRACE: COBOL L156-L162 (MAIN-PARA)
    w.display('START OF EXECUTION OF PROGRAM CBTRN01C')
    w.perform(p_0000_dalytran_open)
    w.perform(p_0100_custfile_open)
    w.perform(p_0200_xreffile_open)
    w.perform(p_0300_cardfile_open)
    w.perform(p_0400_acctfile_open)
    w.perform(p_0500_tranfile_open)
    # TRACE: COBOL L164-L186 (MAIN-PARA)
    while not (w["END-OF-DAILY-TRANS-FILE"] == 'Y'):
        if w["END-OF-DAILY-TRANS-FILE"] == 'N':
            w.perform(p_1000_dalytran_get_next)
            if w["END-OF-DAILY-TRANS-FILE"] == 'N':
                w.display(w["DALYTRAN-RECORD"])
            move(0, w["WS-XREF-READ-STATUS"])
            move(w["DALYTRAN-CARD-NUM"], w["XREF-CARD-NUM"])
            w.perform(p_2000_lookup_xref)
            if w["WS-XREF-READ-STATUS"] == 0:
                move(0, w["WS-ACCT-READ-STATUS"])
                move(w["XREF-ACCT-ID"], w["ACCT-ID"])
                w.perform(p_3000_read_account)
                if w["WS-ACCT-READ-STATUS"] != 0:
                    w.display('ACCOUNT ', w["ACCT-ID"], ' NOT FOUND')
            else:
                w.display('CARD NUMBER ', w["DALYTRAN-CARD-NUM"], ' COULD NOT BE VERIFIED. SKIPPING TRANSACTION ID-',
                    w["DALYTRAN-ID"])
    # TRACE: COBOL L188-L197 (MAIN-PARA)
    w.perform(p_9000_dalytran_close)
    w.perform(p_9100_custfile_close)
    w.perform(p_9200_xreffile_close)
    w.perform(p_9300_cardfile_close)
    w.perform(p_9400_acctfile_close)
    w.perform(p_9500_tranfile_close)
    w.display('END OF EXECUTION OF PROGRAM CBTRN01C')
    raise GoBack


# TRACE: COBOL L202-L225 (1000-DALYTRAN-GET-NEXT)
def p_1000_dalytran_get_next(w):
    # TRACE: COBOL L203-L203 (1000-DALYTRAN-GET-NEXT)
    w.read("DALYTRAN-FILE", w["DALYTRAN-RECORD"])
    # TRACE: COBOL L204-L212 (1000-DALYTRAN-GET-NEXT)
    if w["DALYTRAN-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    elif w["DALYTRAN-STATUS"] == '10':
        move(16, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L213-L224 (1000-DALYTRAN-GET-NEXT)
    if w.on("APPL-AOK"):
        pass
    elif w.on("APPL-EOF"):
        move('Y', w["END-OF-DAILY-TRANS-FILE"])
    else:
        w.display('ERROR READING DAILY TRANSACTION FILE')
        move(w["DALYTRAN-STATUS"], w["IO-STATUS"])
        w.perform(z_display_io_status)
        w.perform(z_abend_program)


# TRACE: COBOL L227-L239 (2000-LOOKUP-XREF)
def p_2000_lookup_xref(w):
    # TRACE: COBOL L228-L228 (2000-LOOKUP-XREF)
    move(w["XREF-CARD-NUM"], w["FD-XREF-CARD-NUM"])
    # TRACE: COBOL L229-L239 (2000-LOOKUP-XREF)
    if w.find("XREF-FILE", w["CARD-XREF-RECORD"]):
        w.display('SUCCESSFUL READ OF XREF')
        w.display('CARD NUMBER: ', w["XREF-CARD-NUM"])
        w.display('ACCOUNT ID : ', w["XREF-ACCT-ID"])
        w.display('CUSTOMER ID: ', w["XREF-CUST-ID"])
    else:
        w.display('INVALID CARD NUMBER FOR XREF')
        move(4, w["WS-XREF-READ-STATUS"])


# TRACE: COBOL L241-L250 (3000-READ-ACCOUNT)
def p_3000_read_account(w):
    # TRACE: COBOL L242-L242 (3000-READ-ACCOUNT)
    move(w["ACCT-ID"], w["FD-ACCT-ID"])
    # TRACE: COBOL L243-L250 (3000-READ-ACCOUNT)
    if w.find("ACCOUNT-FILE", w["ACCOUNT-RECORD"]):
        w.display('SUCCESSFUL READ OF ACCOUNT FILE')
    else:
        w.display('INVALID ACCOUNT NUMBER FOUND')
        move(4, w["WS-ACCT-READ-STATUS"])


# TRACE: COBOL L252-L268 (0000-DALYTRAN-OPEN)
def p_0000_dalytran_open(w):
    # TRACE: COBOL L253-L254 (0000-DALYTRAN-OPEN)
    move(8, w["APPL-RESULT"])
    w.open("DALYTRAN-FILE", "INPUT")
    # TRACE: COBOL L255-L259 (0000-DALYTRAN-OPEN)
    if w["DALYTRAN-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L260-L267 (0000-DALYTRAN-OPEN)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR OPENING DAILY TRANSACTION FILE')
        move(w["DALYTRAN-STATUS"], w["IO-STATUS"])
        w.perform(z_display_io_status)
        w.perform(z_abend_program)


# TRACE: COBOL L271-L287 (0100-CUSTFILE-OPEN)
def p_0100_custfile_open(w):
    # TRACE: COBOL L272-L273 (0100-CUSTFILE-OPEN)
    move(8, w["APPL-RESULT"])
    w.open("CUSTOMER-FILE", "INPUT")
    # TRACE: COBOL L274-L278 (0100-CUSTFILE-OPEN)
    if w["CUSTFILE-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L279-L286 (0100-CUSTFILE-OPEN)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR OPENING CUSTOMER FILE')
        move(w["CUSTFILE-STATUS"], w["IO-STATUS"])
        w.perform(z_display_io_status)
        w.perform(z_abend_program)


# TRACE: COBOL L289-L305 (0200-XREFFILE-OPEN)
def p_0200_xreffile_open(w):
    # TRACE: COBOL L290-L291 (0200-XREFFILE-OPEN)
    move(8, w["APPL-RESULT"])
    w.open("XREF-FILE", "INPUT")
    # TRACE: COBOL L292-L296 (0200-XREFFILE-OPEN)
    if w["XREFFILE-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L297-L304 (0200-XREFFILE-OPEN)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR OPENING CROSS REF FILE')
        move(w["XREFFILE-STATUS"], w["IO-STATUS"])
        w.perform(z_display_io_status)
        w.perform(z_abend_program)


# TRACE: COBOL L307-L323 (0300-CARDFILE-OPEN)
def p_0300_cardfile_open(w):
    # TRACE: COBOL L308-L309 (0300-CARDFILE-OPEN)
    move(8, w["APPL-RESULT"])
    w.open("CARD-FILE", "INPUT")
    # TRACE: COBOL L310-L314 (0300-CARDFILE-OPEN)
    if w["CARDFILE-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L315-L322 (0300-CARDFILE-OPEN)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR OPENING CARD FILE')
        move(w["CARDFILE-STATUS"], w["IO-STATUS"])
        w.perform(z_display_io_status)
        w.perform(z_abend_program)


# TRACE: COBOL L325-L341 (0400-ACCTFILE-OPEN)
def p_0400_acctfile_open(w):
    # TRACE: COBOL L326-L327 (0400-ACCTFILE-OPEN)
    move(8, w["APPL-RESULT"])
    w.open("ACCOUNT-FILE", "INPUT")
    # TRACE: COBOL L328-L332 (0400-ACCTFILE-OPEN)
    if w["ACCTFILE-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L333-L340 (0400-ACCTFILE-OPEN)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR OPENING ACCOUNT FILE')
        move(w["ACCTFILE-STATUS"], w["IO-STATUS"])
        w.perform(z_display_io_status)
        w.perform(z_abend_program)


# TRACE: COBOL L343-L359 (0500-TRANFILE-OPEN)
def p_0500_tranfile_open(w):
    # TRACE: COBOL L344-L345 (0500-TRANFILE-OPEN)
    move(8, w["APPL-RESULT"])
    w.open("TRANSACT-FILE", "INPUT")
    # TRACE: COBOL L346-L350 (0500-TRANFILE-OPEN)
    if w["TRANFILE-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L351-L358 (0500-TRANFILE-OPEN)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR OPENING TRANSACTION FILE')
        move(w["TRANFILE-STATUS"], w["IO-STATUS"])
        w.perform(z_display_io_status)
        w.perform(z_abend_program)


# TRACE: COBOL L361-L377 (9000-DALYTRAN-CLOSE)
def p_9000_dalytran_close(w):
    # TRACE: COBOL L362-L363 (9000-DALYTRAN-CLOSE)
    store(0 + 8, w["APPL-RESULT"])
    w.close("DALYTRAN-FILE")
    # TRACE: COBOL L364-L368 (9000-DALYTRAN-CLOSE)
    if w["DALYTRAN-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L369-L376 (9000-DALYTRAN-CLOSE)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR CLOSING CUSTOMER FILE')
        move(w["CUSTFILE-STATUS"], w["IO-STATUS"])
        w.perform(z_display_io_status)
        w.perform(z_abend_program)


# TRACE: COBOL L379-L395 (9100-CUSTFILE-CLOSE)
def p_9100_custfile_close(w):
    # TRACE: COBOL L380-L381 (9100-CUSTFILE-CLOSE)
    store(0 + 8, w["APPL-RESULT"])
    w.close("CUSTOMER-FILE")
    # TRACE: COBOL L382-L386 (9100-CUSTFILE-CLOSE)
    if w["CUSTFILE-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L387-L394 (9100-CUSTFILE-CLOSE)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR CLOSING CUSTOMER FILE')
        move(w["CUSTFILE-STATUS"], w["IO-STATUS"])
        w.perform(z_display_io_status)
        w.perform(z_abend_program)


# TRACE: COBOL L397-L413 (9200-XREFFILE-CLOSE)
def p_9200_xreffile_close(w):
    # TRACE: COBOL L398-L399 (9200-XREFFILE-CLOSE)
    store(0 + 8, w["APPL-RESULT"])
    w.close("XREF-FILE")
    # TRACE: COBOL L400-L404 (9200-XREFFILE-CLOSE)
    if w["XREFFILE-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L405-L412 (9200-XREFFILE-CLOSE)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR CLOSING CROSS REF FILE')
        move(w["XREFFILE-STATUS"], w["IO-STATUS"])
        w.perform(z_display_io_status)
        w.perform(z_abend_program)


# TRACE: COBOL L415-L431 (9300-CARDFILE-CLOSE)
def p_9300_cardfile_close(w):
    # TRACE: COBOL L416-L417 (9300-CARDFILE-CLOSE)
    store(0 + 8, w["APPL-RESULT"])
    w.close("CARD-FILE")
    # TRACE: COBOL L418-L422 (9300-CARDFILE-CLOSE)
    if w["CARDFILE-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L423-L430 (9300-CARDFILE-CLOSE)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR CLOSING CARD FILE')
        move(w["CARDFILE-STATUS"], w["IO-STATUS"])
        w.perform(z_display_io_status)
        w.perform(z_abend_program)


# TRACE: COBOL L433-L449 (9400-ACCTFILE-CLOSE)
def p_9400_acctfile_close(w):
    # TRACE: COBOL L434-L435 (9400-ACCTFILE-CLOSE)
    store(0 + 8, w["APPL-RESULT"])
    w.close("ACCOUNT-FILE")
    # TRACE: COBOL L436-L440 (9400-ACCTFILE-CLOSE)
    if w["ACCTFILE-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L441-L448 (9400-ACCTFILE-CLOSE)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR CLOSING ACCOUNT FILE')
        move(w["ACCTFILE-STATUS"], w["IO-STATUS"])
        w.perform(z_display_io_status)
        w.perform(z_abend_program)


# TRACE: COBOL L451-L467 (9500-TRANFILE-CLOSE)
def p_9500_tranfile_close(w):
    # TRACE: COBOL L452-L453 (9500-TRANFILE-CLOSE)
    store(0 + 8, w["APPL-RESULT"])
    w.close("TRANSACT-FILE")
    # TRACE: COBOL L454-L458 (9500-TRANFILE-CLOSE)
    if w["TRANFILE-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L459-L466 (9500-TRANFILE-CLOSE)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR CLOSING TRANSACTION FILE')
        move(w["TRANFILE-STATUS"], w["IO-STATUS"])
        w.perform(z_display_io_status)
        w.perform(z_abend_program)


# TRACE: COBOL L469-L473 (Z-ABEND-PROGRAM)
def z_abend_program(w):
    # TRACE: COBOL L470-L473 (Z-ABEND-PROGRAM)
    w.display('ABENDING PROGRAM')
    move(0, w["TIMING"])
    move(999, w["ABCODE"])
    w.abend(w["ABCODE"])


# TRACE: COBOL L476-L489 (Z-DISPLAY-IO-STATUS)
def z_display_io_status(w):
    if not w["IO-STATUS"].is_numeric() or w["IO-STAT1"] == '9':
        move(w["IO-STAT1"], w["IO-STATUS-04"].part(1, 1))
        move(0, w["TWO-BYTES-BINARY"])
        move(w["IO-STAT2"], w["TWO-BYTES-RIGHT"])
        move(w["TWO-BYTES-BINARY"], w["IO-STATUS-0403"])
        w.display('FILE STATUS IS: NNNN', w["IO-STATUS-04"])
    else:
        move('0000', w["IO-STATUS-04"])
        move(w["IO-STATUS"], w["IO-STATUS-04"].part(3, 2))
        w.display('FILE STATUS IS: NNNN', w["IO-STATUS-04"])


PROGRAM = Program("CBTRN01C", DATA, [
    main_para, p_1000_dalytran_get_next, p_2000_lookup_xref, p_3000_read_account, p_0000_dalytran_open, p_0100_custfile_open,
    p_0200_xreffile_open, p_0300_cardfile_open, p_0400_acctfile_open, p_0500_tranfile_open, p_9000_dalytran_close,
    p_9100_custfile_close, p_9200_xreffile_close, p_9300_cardfile_close, p_9400_acctfile_close, p_9500_tranfile_close,
    z_abend_program, z_display_io_status], using=(), files={'DALYTRAN-FILE': ('DALYTRAN', 'FD-TRAN-RECORD', 'DALYTRAN-STATUS'), 'CUSTOMER-FILE': ('CUSTFILE', 'FD-CUSTFILE-REC', 'CUSTFILE-STATUS', 'FD-CUST-ID', ''), 'XREF-FILE': ('XREFFILE', 'FD-XREFFILE-REC', 'XREFFILE-STATUS', 'FD-XREF-CARD-NUM', ''), 'CARD-FILE': ('CARDFILE', 'FD-CARDFILE-REC', 'CARDFILE-STATUS', 'FD-CARD-NUM', ''), 'ACCOUNT-FILE': ('ACCTFILE', 'FD-ACCTFILE-REC', 'ACCTFILE-STATUS', 'FD-ACCT-ID', ''), 'TRANSACT-FILE': ('TRANFILE', 'FD-TRANFILE-REC', 'TRANFILE-STATUS', 'FD-TRANS-ID', '')})


def run(files: dict) -> dict:
    return play(PROGRAM, files)
