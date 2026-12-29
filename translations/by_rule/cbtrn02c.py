"""Python translation of CBTRN02C: Post the records from daily transaction file.

Written by rule by runner/cobol2py.py, not by hand and not by an AI: one function per paragraph, one statement per
statement. translations/_machine.py holds what the statements do, and the files. The translations in other
languages are made from this one (runner/polyglot.py)."""
from translations._machine import add, current_date, GoBack, initialize, move, play, Program, SPACES, store

DATA = r"""
FILE:
01 FD-TRAN-RECORD
    05 FD-TRAN-ID PIC X(16)
    05 FD-CUST-DATA PIC X(334)
01 FD-TRANFILE-REC
    05 FD-TRANS-ID PIC X(16)
    05 FD-ACCT-DATA PIC X(334)
01 FD-XREFFILE-REC
    05 FD-XREF-CARD-NUM PIC X(16)
    05 FD-XREF-DATA PIC X(34)
01 FD-REJS-RECORD
    05 FD-REJECT-RECORD PIC X(350)
    05 FD-VALIDATION-TRAILER PIC X(80)
01 FD-ACCTFILE-REC
    05 FD-ACCT-ID PIC 9(11)
    05 FD-ACCT-DATA PIC X(289)
01 FD-TRAN-CAT-BAL-RECORD
    05 FD-TRAN-CAT-KEY
    10 FD-TRANCAT-ACCT-ID PIC 9(11)
    10 FD-TRANCAT-TYPE-CD PIC X(02)
    10 FD-TRANCAT-CD PIC 9(04)
    05 FD-FD-TRAN-CAT-DATA PIC X(33)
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
01 CARD-XREF-RECORD
    05 XREF-CARD-NUM PIC X(16)
    05 XREF-CUST-ID PIC 9(09)
    05 XREF-ACCT-ID PIC 9(11)
    05 FILLER PIC X(14)
01 XREFFILE-STATUS
    05 XREFFILE-STAT1 PIC X
    05 XREFFILE-STAT2 PIC X
01 DALYREJS-STATUS
    05 DALYREJS-STAT1 PIC X
    05 DALYREJS-STAT2 PIC X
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
01 TRAN-CAT-BAL-RECORD
    05 TRAN-CAT-KEY
    10 TRANCAT-ACCT-ID PIC 9(11)
    10 TRANCAT-TYPE-CD PIC X(02)
    10 TRANCAT-CD PIC 9(04)
    05 TRAN-CAT-BAL PIC S9(09)V99
    05 FILLER PIC X(22)
01 TCATBALF-STATUS
    05 TCATBALF-STAT1 PIC X
    05 TCATBALF-STAT2 PIC X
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
01 END-OF-FILE PIC X(01) VALUE 'N'
01 ABCODE PIC S9(9) BINARY
01 TIMING PIC S9(9) BINARY
01 COBOL-TS
    05 COB-YYYY PIC X(04)
    05 COB-MM PIC X(02)
    05 COB-DD PIC X(02)
    05 COB-HH PIC X(02)
    05 COB-MIN PIC X(02)
    05 COB-SS PIC X(02)
    05 COB-MIL PIC X(02)
    05 COB-REST PIC X(05)
01 DB2-FORMAT-TS PIC X(26)
01 FILLER REDEFINES DB2-FORMAT-TS
    06 DB2-YYYY PIC X(004)
    06 DB2-STREEP-1 PIC X
    06 DB2-MM PIC X(002)
    06 DB2-STREEP-2 PIC X
    06 DB2-DD PIC X(002)
    06 DB2-STREEP-3 PIC X
    06 DB2-HH PIC X(002)
    06 DB2-DOT-1 PIC X
    06 DB2-MIN PIC X(002)
    06 DB2-DOT-2 PIC X
    06 DB2-SS PIC X(002)
    06 DB2-DOT-3 PIC X
    06 DB2-MIL PIC 9(002)
    06 DB2-REST PIC X(04)
01 REJECT-RECORD
    05 REJECT-TRAN-DATA PIC X(350)
    05 VALIDATION-TRAILER PIC X(80)
01 WS-VALIDATION-TRAILER
    05 WS-VALIDATION-FAIL-REASON PIC 9(04)
    05 WS-VALIDATION-FAIL-REASON-DESC PIC X(76)
01 WS-COUNTERS
    05 WS-TRANSACTION-COUNT PIC 9(09) VALUE 0
    05 WS-REJECT-COUNT PIC 9(09) VALUE 0
    05 WS-TEMP-BAL PIC S9(09)V99
01 WS-FLAGS
    05 WS-CREATE-TRANCAT-REC PIC X(01) VALUE 'N'
"""


# TRACE: COBOL L193-L234 (PROCEDURE DIVISION)
def procedure_division(w):
    # TRACE: COBOL L194-L200 (PROCEDURE DIVISION)
    w.display('START OF EXECUTION OF PROGRAM CBTRN02C')
    w.perform(p_0000_dalytran_open)
    w.perform(p_0100_tranfile_open)
    w.perform(p_0200_xreffile_open)
    w.perform(p_0300_dalyrejs_open)
    w.perform(p_0400_acctfile_open)
    w.perform(p_0500_tcatbalf_open)
    # TRACE: COBOL L202-L219 (PROCEDURE DIVISION)
    while not (w["END-OF-FILE"] == 'Y'):
        if w["END-OF-FILE"] == 'N':
            w.perform(p_1000_dalytran_get_next)
            if w["END-OF-FILE"] == 'N':
                add(1, w["WS-TRANSACTION-COUNT"])
                move(0, w["WS-VALIDATION-FAIL-REASON"])
                move(SPACES, w["WS-VALIDATION-FAIL-REASON-DESC"])
                w.perform(p_1500_validate_tran)
                if w["WS-VALIDATION-FAIL-REASON"] == 0:
                    w.perform(p_2000_post_transaction)
                else:
                    add(1, w["WS-REJECT-COUNT"])
                    w.perform(p_2500_write_reject_rec)
    # TRACE: COBOL L221-L234 (PROCEDURE DIVISION)
    w.perform(p_9000_dalytran_close)
    w.perform(p_9100_tranfile_close)
    w.perform(p_9200_xreffile_close)
    w.perform(p_9300_dalyrejs_close)
    w.perform(p_9400_acctfile_close)
    w.perform(p_9500_tcatbalf_close)
    w.display('TRANSACTIONS PROCESSED :', w["WS-TRANSACTION-COUNT"])
    w.display('TRANSACTIONS REJECTED  :', w["WS-REJECT-COUNT"])
    if w["WS-REJECT-COUNT"] > 0:
        move(4, w["RETURN-CODE"])
    w.display('END OF EXECUTION OF PROGRAM CBTRN02C')
    raise GoBack


# TRACE: COBOL L236-L252 (0000-DALYTRAN-OPEN)
def p_0000_dalytran_open(w):
    # TRACE: COBOL L237-L238 (0000-DALYTRAN-OPEN)
    move(8, w["APPL-RESULT"])
    w.open("DALYTRAN-FILE", "INPUT")
    # TRACE: COBOL L239-L243 (0000-DALYTRAN-OPEN)
    if w["DALYTRAN-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L244-L251 (0000-DALYTRAN-OPEN)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR OPENING DALYTRAN')
        move(w["DALYTRAN-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L254-L270 (0100-TRANFILE-OPEN)
def p_0100_tranfile_open(w):
    # TRACE: COBOL L255-L256 (0100-TRANFILE-OPEN)
    move(8, w["APPL-RESULT"])
    w.open("TRANSACT-FILE", "OUTPUT")
    # TRACE: COBOL L257-L261 (0100-TRANFILE-OPEN)
    if w["TRANFILE-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L262-L269 (0100-TRANFILE-OPEN)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR OPENING TRANSACTION FILE')
        move(w["TRANFILE-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L273-L289 (0200-XREFFILE-OPEN)
def p_0200_xreffile_open(w):
    # TRACE: COBOL L274-L275 (0200-XREFFILE-OPEN)
    move(8, w["APPL-RESULT"])
    w.open("XREF-FILE", "INPUT")
    # TRACE: COBOL L276-L280 (0200-XREFFILE-OPEN)
    if w["XREFFILE-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L281-L288 (0200-XREFFILE-OPEN)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR OPENING CROSS REF FILE')
        move(w["XREFFILE-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L291-L307 (0300-DALYREJS-OPEN)
def p_0300_dalyrejs_open(w):
    # TRACE: COBOL L292-L293 (0300-DALYREJS-OPEN)
    move(8, w["APPL-RESULT"])
    w.open("DALYREJS-FILE", "OUTPUT")
    # TRACE: COBOL L294-L298 (0300-DALYREJS-OPEN)
    if w["DALYREJS-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L299-L306 (0300-DALYREJS-OPEN)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR OPENING DALY REJECTS FILE')
        move(w["DALYREJS-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L309-L325 (0400-ACCTFILE-OPEN)
def p_0400_acctfile_open(w):
    # TRACE: COBOL L310-L311 (0400-ACCTFILE-OPEN)
    move(8, w["APPL-RESULT"])
    w.open("ACCOUNT-FILE", "I-O")
    # TRACE: COBOL L312-L316 (0400-ACCTFILE-OPEN)
    if w["ACCTFILE-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L317-L324 (0400-ACCTFILE-OPEN)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR OPENING ACCOUNT MASTER FILE')
        move(w["ACCTFILE-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L327-L343 (0500-TCATBALF-OPEN)
def p_0500_tcatbalf_open(w):
    # TRACE: COBOL L328-L329 (0500-TCATBALF-OPEN)
    move(8, w["APPL-RESULT"])
    w.open("TCATBAL-FILE", "I-O")
    # TRACE: COBOL L330-L334 (0500-TCATBALF-OPEN)
    if w["TCATBALF-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L335-L342 (0500-TCATBALF-OPEN)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR OPENING TRANSACTION BALANCE FILE')
        move(w["TCATBALF-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L345-L369 (1000-DALYTRAN-GET-NEXT)
def p_1000_dalytran_get_next(w):
    # TRACE: COBOL L346-L346 (1000-DALYTRAN-GET-NEXT)
    w.read("DALYTRAN-FILE", w["DALYTRAN-RECORD"])
    # TRACE: COBOL L347-L356 (1000-DALYTRAN-GET-NEXT)
    if w["DALYTRAN-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    elif w["DALYTRAN-STATUS"] == '10':
        move(16, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L357-L368 (1000-DALYTRAN-GET-NEXT)
    if w.on("APPL-AOK"):
        pass
    elif w.on("APPL-EOF"):
        move('Y', w["END-OF-FILE"])
    else:
        w.display('ERROR READING DALYTRAN FILE')
        move(w["DALYTRAN-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L370-L378 (1500-VALIDATE-TRAN)
def p_1500_validate_tran(w):
    # TRACE: COBOL L371-L376 (1500-VALIDATE-TRAN)
    w.perform(p_1500_a_lookup_xref)
    if w["WS-VALIDATION-FAIL-REASON"] == 0:
        w.perform(p_1500_b_lookup_acct)


# TRACE: COBOL L380-L392 (1500-A-LOOKUP-XREF)
def p_1500_a_lookup_xref(w):
    # TRACE: COBOL L382-L382 (1500-A-LOOKUP-XREF)
    move(w["DALYTRAN-CARD-NUM"], w["FD-XREF-CARD-NUM"])
    # TRACE: COBOL L383-L391 (1500-A-LOOKUP-XREF)
    if not w.find("XREF-FILE", w["CARD-XREF-RECORD"]):
        move(100, w["WS-VALIDATION-FAIL-REASON"])
        move('INVALID CARD NUMBER FOUND', w["WS-VALIDATION-FAIL-REASON-DESC"])


# TRACE: COBOL L393-L422 (1500-B-LOOKUP-ACCT)
def p_1500_b_lookup_acct(w):
    # TRACE: COBOL L394-L394 (1500-B-LOOKUP-ACCT)
    move(w["XREF-ACCT-ID"], w["FD-ACCT-ID"])
    # TRACE: COBOL L395-L421 (1500-B-LOOKUP-ACCT)
    if w.find("ACCOUNT-FILE", w["ACCOUNT-RECORD"]):
        store(w["ACCT-CURR-CYC-CREDIT"] - w["ACCT-CURR-CYC-DEBIT"] + w["DALYTRAN-AMT"], w["WS-TEMP-BAL"])
        if w["ACCT-CREDIT-LIMIT"] >= w["WS-TEMP-BAL"]:
            pass
        else:
            move(102, w["WS-VALIDATION-FAIL-REASON"])
            move('OVERLIMIT TRANSACTION', w["WS-VALIDATION-FAIL-REASON-DESC"])
        if w["ACCT-EXPIRAION-DATE"] >= w["DALYTRAN-ORIG-TS"].part(1, 10):
            pass
        else:
            move(103, w["WS-VALIDATION-FAIL-REASON"])
            move('TRANSACTION RECEIVED AFTER ACCT EXPIRATION', w["WS-VALIDATION-FAIL-REASON-DESC"])
    else:
        move(101, w["WS-VALIDATION-FAIL-REASON"])
        move('ACCOUNT RECORD NOT FOUND', w["WS-VALIDATION-FAIL-REASON-DESC"])


# TRACE: COBOL L424-L444 (2000-POST-TRANSACTION)
def p_2000_post_transaction(w):
    # TRACE: COBOL L425-L442 (2000-POST-TRANSACTION)
    move(w["DALYTRAN-ID"], w["TRAN-ID"])
    move(w["DALYTRAN-TYPE-CD"], w["TRAN-TYPE-CD"])
    move(w["DALYTRAN-CAT-CD"], w["TRAN-CAT-CD"])
    move(w["DALYTRAN-SOURCE"], w["TRAN-SOURCE"])
    move(w["DALYTRAN-DESC"], w["TRAN-DESC"])
    move(w["DALYTRAN-AMT"], w["TRAN-AMT"])
    move(w["DALYTRAN-MERCHANT-ID"], w["TRAN-MERCHANT-ID"])
    move(w["DALYTRAN-MERCHANT-NAME"], w["TRAN-MERCHANT-NAME"])
    move(w["DALYTRAN-MERCHANT-CITY"], w["TRAN-MERCHANT-CITY"])
    move(w["DALYTRAN-MERCHANT-ZIP"], w["TRAN-MERCHANT-ZIP"])
    move(w["DALYTRAN-CARD-NUM"], w["TRAN-CARD-NUM"])
    move(w["DALYTRAN-ORIG-TS"], w["TRAN-ORIG-TS"])
    w.perform(z_get_db2_format_timestamp)
    move(w["DB2-FORMAT-TS"], w["TRAN-PROC-TS"])
    w.perform(p_2700_update_tcatbal)
    w.perform(p_2800_update_account_rec)
    w.perform(p_2900_write_transaction_file)


# TRACE: COBOL L446-L465 (2500-WRITE-REJECT-REC)
def p_2500_write_reject_rec(w):
    # TRACE: COBOL L447-L451 (2500-WRITE-REJECT-REC)
    move(w["DALYTRAN-RECORD"], w["REJECT-TRAN-DATA"])
    move(w["WS-VALIDATION-TRAILER"], w["VALIDATION-TRAILER"])
    move(8, w["APPL-RESULT"])
    move(w["REJECT-RECORD"], w["FD-REJS-RECORD"])
    w.write("DALYREJS-FILE")
    # TRACE: COBOL L452-L456 (2500-WRITE-REJECT-REC)
    if w["DALYREJS-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L457-L464 (2500-WRITE-REJECT-REC)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR WRITING TO REJECTS FILE')
        move(w["DALYREJS-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L467-L501 (2700-UPDATE-TCATBAL)
def p_2700_update_tcatbal(w):
    # TRACE: COBOL L469-L473 (2700-UPDATE-TCATBAL)
    move(w["XREF-ACCT-ID"], w["FD-TRANCAT-ACCT-ID"])
    move(w["DALYTRAN-TYPE-CD"], w["FD-TRANCAT-TYPE-CD"])
    move(w["DALYTRAN-CAT-CD"], w["FD-TRANCAT-CD"])
    move('N', w["WS-CREATE-TRANCAT-REC"])
    # TRACE: COBOL L474-L479 (2700-UPDATE-TCATBAL)
    if not w.find("TCATBAL-FILE", w["TRAN-CAT-BAL-RECORD"]):
        w.display('TCATBAL record not found for key : ', w["FD-TRAN-CAT-KEY"], '.. Creating.')
        move('Y', w["WS-CREATE-TRANCAT-REC"])
    # TRACE: COBOL L481-L485 (2700-UPDATE-TCATBAL)
    if w["TCATBALF-STATUS"] == '00' or w["TCATBALF-STATUS"] == '23':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L486-L493 (2700-UPDATE-TCATBAL)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR READING TRANSACTION BALANCE FILE')
        move(w["TCATBALF-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)
    # TRACE: COBOL L495-L499 (2700-UPDATE-TCATBAL)
    if w["WS-CREATE-TRANCAT-REC"] == 'Y':
        w.perform(p_2700_a_create_tcatbal_rec)
    else:
        w.perform(p_2700_b_update_tcatbal_rec)


# TRACE: COBOL L503-L524 (2700-A-CREATE-TCATBAL-REC)
def p_2700_a_create_tcatbal_rec(w):
    # TRACE: COBOL L504-L510 (2700-A-CREATE-TCATBAL-REC)
    initialize(w["TRAN-CAT-BAL-RECORD"])
    move(w["XREF-ACCT-ID"], w["TRANCAT-ACCT-ID"])
    move(w["DALYTRAN-TYPE-CD"], w["TRANCAT-TYPE-CD"])
    move(w["DALYTRAN-CAT-CD"], w["TRANCAT-CD"])
    add(w["DALYTRAN-AMT"], w["TRAN-CAT-BAL"])
    move(w["TRAN-CAT-BAL-RECORD"], w["FD-TRAN-CAT-BAL-RECORD"])
    w.write("TCATBAL-FILE")
    # TRACE: COBOL L512-L516 (2700-A-CREATE-TCATBAL-REC)
    if w["TCATBALF-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L517-L524 (2700-A-CREATE-TCATBAL-REC)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR WRITING TRANSACTION BALANCE FILE')
        move(w["TCATBALF-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L526-L542 (2700-B-UPDATE-TCATBAL-REC)
def p_2700_b_update_tcatbal_rec(w):
    # TRACE: COBOL L527-L528 (2700-B-UPDATE-TCATBAL-REC)
    add(w["DALYTRAN-AMT"], w["TRAN-CAT-BAL"])
    move(w["TRAN-CAT-BAL-RECORD"], w["FD-TRAN-CAT-BAL-RECORD"])
    w.rewrite("TCATBAL-FILE")
    # TRACE: COBOL L530-L534 (2700-B-UPDATE-TCATBAL-REC)
    if w["TCATBALF-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L535-L542 (2700-B-UPDATE-TCATBAL-REC)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR REWRITING TRANSACTION BALANCE FILE')
        move(w["TCATBALF-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L545-L560 (2800-UPDATE-ACCOUNT-REC)
def p_2800_update_account_rec(w):
    # TRACE: COBOL L547-L547 (2800-UPDATE-ACCOUNT-REC)
    add(w["DALYTRAN-AMT"], w["ACCT-CURR-BAL"])
    # TRACE: COBOL L548-L552 (2800-UPDATE-ACCOUNT-REC)
    if w["DALYTRAN-AMT"] >= 0:
        add(w["DALYTRAN-AMT"], w["ACCT-CURR-CYC-CREDIT"])
    else:
        add(w["DALYTRAN-AMT"], w["ACCT-CURR-CYC-DEBIT"])
    # TRACE: COBOL L554-L559 (2800-UPDATE-ACCOUNT-REC)
    move(w["ACCOUNT-RECORD"], w["FD-ACCTFILE-REC"])
    if not w.rewrite("ACCOUNT-FILE"):
        move(109, w["WS-VALIDATION-FAIL-REASON"])
        move('ACCOUNT RECORD NOT FOUND', w["WS-VALIDATION-FAIL-REASON-DESC"])


# TRACE: COBOL L562-L579 (2900-WRITE-TRANSACTION-FILE)
def p_2900_write_transaction_file(w):
    # TRACE: COBOL L563-L564 (2900-WRITE-TRANSACTION-FILE)
    move(8, w["APPL-RESULT"])
    move(w["TRAN-RECORD"], w["FD-TRANFILE-REC"])
    w.write("TRANSACT-FILE")
    # TRACE: COBOL L566-L570 (2900-WRITE-TRANSACTION-FILE)
    if w["TRANFILE-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L571-L578 (2900-WRITE-TRANSACTION-FILE)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR WRITING TO TRANSACTION FILE')
        move(w["TRANFILE-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L582-L598 (9000-DALYTRAN-CLOSE)
def p_9000_dalytran_close(w):
    # TRACE: COBOL L583-L584 (9000-DALYTRAN-CLOSE)
    move(8, w["APPL-RESULT"])
    w.close("DALYTRAN-FILE")
    # TRACE: COBOL L585-L589 (9000-DALYTRAN-CLOSE)
    if w["DALYTRAN-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L590-L597 (9000-DALYTRAN-CLOSE)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR CLOSING DALYTRAN FILE')
        move(w["DALYTRAN-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L600-L616 (9100-TRANFILE-CLOSE)
def p_9100_tranfile_close(w):
    # TRACE: COBOL L601-L602 (9100-TRANFILE-CLOSE)
    move(8, w["APPL-RESULT"])
    w.close("TRANSACT-FILE")
    # TRACE: COBOL L603-L607 (9100-TRANFILE-CLOSE)
    if w["TRANFILE-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L608-L615 (9100-TRANFILE-CLOSE)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR CLOSING TRANSACTION FILE')
        move(w["TRANFILE-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L619-L635 (9200-XREFFILE-CLOSE)
def p_9200_xreffile_close(w):
    # TRACE: COBOL L620-L621 (9200-XREFFILE-CLOSE)
    move(8, w["APPL-RESULT"])
    w.close("XREF-FILE")
    # TRACE: COBOL L622-L626 (9200-XREFFILE-CLOSE)
    if w["XREFFILE-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L627-L634 (9200-XREFFILE-CLOSE)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR CLOSING CROSS REF FILE')
        move(w["XREFFILE-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L637-L653 (9300-DALYREJS-CLOSE)
def p_9300_dalyrejs_close(w):
    # TRACE: COBOL L638-L639 (9300-DALYREJS-CLOSE)
    move(8, w["APPL-RESULT"])
    w.close("DALYREJS-FILE")
    # TRACE: COBOL L640-L644 (9300-DALYREJS-CLOSE)
    if w["DALYREJS-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L645-L652 (9300-DALYREJS-CLOSE)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR CLOSING DAILY REJECTS FILE')
        move(w["XREFFILE-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L655-L671 (9400-ACCTFILE-CLOSE)
def p_9400_acctfile_close(w):
    # TRACE: COBOL L656-L657 (9400-ACCTFILE-CLOSE)
    move(8, w["APPL-RESULT"])
    w.close("ACCOUNT-FILE")
    # TRACE: COBOL L658-L662 (9400-ACCTFILE-CLOSE)
    if w["ACCTFILE-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L663-L670 (9400-ACCTFILE-CLOSE)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR CLOSING ACCOUNT FILE')
        move(w["ACCTFILE-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L674-L690 (9500-TCATBALF-CLOSE)
def p_9500_tcatbalf_close(w):
    # TRACE: COBOL L675-L676 (9500-TCATBALF-CLOSE)
    move(8, w["APPL-RESULT"])
    w.close("TCATBAL-FILE")
    # TRACE: COBOL L677-L681 (9500-TCATBALF-CLOSE)
    if w["TCATBALF-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L682-L689 (9500-TCATBALF-CLOSE)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR CLOSING TRANSACTION BALANCE FILE')
        move(w["TCATBALF-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L692-L705 (Z-GET-DB2-FORMAT-TIMESTAMP)
def z_get_db2_format_timestamp(w):
    # TRACE: COBOL L693-L703 (Z-GET-DB2-FORMAT-TIMESTAMP)
    move(current_date(), w["COBOL-TS"])
    move(w["COB-YYYY"], w["DB2-YYYY"])
    move(w["COB-MM"], w["DB2-MM"])
    move(w["COB-DD"], w["DB2-DD"])
    move(w["COB-HH"], w["DB2-HH"])
    move(w["COB-MIN"], w["DB2-MIN"])
    move(w["COB-SS"], w["DB2-SS"])
    move(w["COB-MIL"], w["DB2-MIL"])
    move('0000', w["DB2-REST"])
    move('-', w["DB2-STREEP-1"], w["DB2-STREEP-2"], w["DB2-STREEP-3"])
    move('.', w["DB2-DOT-1"], w["DB2-DOT-2"], w["DB2-DOT-3"])


# TRACE: COBOL L707-L711 (9999-ABEND-PROGRAM)
def p_9999_abend_program(w):
    # TRACE: COBOL L708-L711 (9999-ABEND-PROGRAM)
    w.display('ABENDING PROGRAM')
    move(0, w["TIMING"])
    move(999, w["ABCODE"])
    w.abend(w["ABCODE"])


# TRACE: COBOL L714-L727 (9910-DISPLAY-IO-STATUS)
def p_9910_display_io_status(w):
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


PROGRAM = Program("CBTRN02C", DATA, [
    procedure_division, p_0000_dalytran_open, p_0100_tranfile_open, p_0200_xreffile_open, p_0300_dalyrejs_open,
    p_0400_acctfile_open, p_0500_tcatbalf_open, p_1000_dalytran_get_next, p_1500_validate_tran, p_1500_a_lookup_xref,
    p_1500_b_lookup_acct, p_2000_post_transaction, p_2500_write_reject_rec, p_2700_update_tcatbal, p_2700_a_create_tcatbal_rec,
    p_2700_b_update_tcatbal_rec, p_2800_update_account_rec, p_2900_write_transaction_file, p_9000_dalytran_close,
    p_9100_tranfile_close, p_9200_xreffile_close, p_9300_dalyrejs_close, p_9400_acctfile_close, p_9500_tcatbalf_close,
    z_get_db2_format_timestamp, p_9999_abend_program, p_9910_display_io_status], using=(), files={'DALYTRAN-FILE': ('DALYTRAN', 'FD-TRAN-RECORD', 'DALYTRAN-STATUS'), 'TRANSACT-FILE': ('TRANFILE', 'FD-TRANFILE-REC', 'TRANFILE-STATUS', 'FD-TRANS-ID', ''), 'XREF-FILE': ('XREFFILE', 'FD-XREFFILE-REC', 'XREFFILE-STATUS', 'FD-XREF-CARD-NUM', ''), 'DALYREJS-FILE': ('DALYREJS', 'FD-REJS-RECORD', 'DALYREJS-STATUS'), 'ACCOUNT-FILE': ('ACCTFILE', 'FD-ACCTFILE-REC', 'ACCTFILE-STATUS', 'FD-ACCT-ID', ''), 'TCATBAL-FILE': ('TCATBALF', 'FD-TRAN-CAT-BAL-RECORD', 'TCATBALF-STATUS', 'FD-TRAN-CAT-KEY', '')})


def run(files: dict) -> dict:
    return play(PROGRAM, files)
