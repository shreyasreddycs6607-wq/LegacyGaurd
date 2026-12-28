"""Python translation of CBPAUP0C: Delete Expired Pending Authoriation Messages.

Written by rule by runner/cobol2py.py, not by hand and not by an AI: one function per paragraph, one statement per
statement. translations/_machine.py holds what the statements do. The commands to CICS, DB2, IMS and MQ go to
LegacyGuard's stand-in for them (runner/region.py), the same one the original runs on."""
from translations._machine import add, GoBack, LOW_VALUES, move, play, Program, SPACES, store, subtract

DATA = r"""
FILE:
WORKING:
01 DFHEIBLK EXTERNAL
    05 EIBTIME PIC S9(7) COMP-3
    05 EIBDATE PIC S9(7) COMP-3
    05 EIBTRNID PIC X(4)
    05 EIBCALEN PIC S9(4) COMP
    05 EIBAID PIC X
    05 EIBRESP PIC S9(8) COMP
    05 EIBRESP2 PIC S9(8) COMP
    05 DIBSTAT PIC X(2)
    05 LG-ACT PIC S9(9) COMP
01 WS-VARIABLES
    05 WS-PGMNAME PIC X(08) VALUE 'CBPAUP0C'
    05 CURRENT-DATE PIC 9(06)
    05 CURRENT-YYDDD PIC 9(05)
    05 WS-AUTH-DATE PIC 9(05)
    05 WS-EXPIRY-DAYS PIC S9(4) COMP
    05 WS-DAY-DIFF PIC S9(4) COMP
    05 IDX PIC S9(4) COMP
    05 WS-CURR-APP-ID PIC 9(11)
    05 WS-NO-CHKP PIC 9(8) VALUE 0
    05 WS-AUTH-SMRY-PROC-CNT PIC 9(8) VALUE 0
    05 WS-TOT-REC-WRITTEN PIC S9(8) COMP VALUE 0
    05 WS-NO-SUMRY-READ PIC S9(8) COMP VALUE 0
    05 WS-NO-SUMRY-DELETED PIC S9(8) COMP VALUE 0
    05 WS-NO-DTL-READ PIC S9(8) COMP VALUE 0
    05 WS-NO-DTL-DELETED PIC S9(8) COMP VALUE 0
    05 WS-ERR-FLG PIC X(01) VALUE 'N'
        88 ERR-FLG-ON VALUE 'Y'
        88 ERR-FLG-OFF VALUE 'N'
    05 WS-END-OF-AUTHDB-FLAG PIC X(01) VALUE 'N'
        88 END-OF-AUTHDB VALUE 'Y'
        88 NOT-END-OF-AUTHDB VALUE 'N'
    05 WS-MORE-AUTHS-FLAG PIC X(01) VALUE 'N'
        88 MORE-AUTHS VALUE 'Y'
        88 NO-MORE-AUTHS VALUE 'N'
    05 WS-QUALIFY-DELETE-FLAG PIC X(01) VALUE 'N'
        88 QUALIFIED-FOR-DELETE VALUE 'Y'
        88 NOT-QUALIFIED-FOR-DELETE VALUE 'N'
    05 WS-INFILE-STATUS PIC X(02) VALUE SPACES
    05 WS-CUSTID-STATUS PIC X(02) VALUE SPACES
        88 END-OF-FILE VALUE '10'
    05 WK-CHKPT-ID
    10 FILLER PIC X(04) VALUE 'RMAD'
    10 WK-CHKPT-ID-CTR PIC 9(04) VALUE ZEROES
01 WS-IMS-VARIABLES
    05 PSB-NAME PIC X(8) VALUE 'PSBPAUTB'
    05 PCB-OFFSET
    10 PAUT-PCB-NUM PIC S9(4) COMP VALUE +2
    05 IMS-RETURN-CODE PIC X(02)
        88 STATUS-OK VALUE '  ' 'FW'
        88 SEGMENT-NOT-FOUND VALUE 'GE'
        88 DUPLICATE-SEGMENT-FOUND VALUE 'II'
        88 WRONG-PARENTAGE VALUE 'GP'
        88 END-OF-DB VALUE 'GB'
        88 DATABASE-UNAVAILABLE VALUE 'BA'
        88 PSB-SCHEDULED-MORE-THAN-ONCE VALUE 'TC'
        88 COULD-NOT-SCHEDULE-PSB VALUE 'TE'
        88 RETRY-CONDITION VALUE 'BA' 'FH' 'TE'
    05 WS-IMS-PSB-SCHD-FLG PIC X(1)
        88 IMS-PSB-SCHD VALUE 'Y'
        88 IMS-PSB-NOT-SCHD VALUE 'N'
01 PRM-INFO
    05 P-EXPIRY-DAYS PIC 9(02)
    05 FILLER PIC X(01)
    05 P-CHKP-FREQ PIC X(05)
    05 FILLER PIC X(01)
    05 P-CHKP-DIS-FREQ PIC X(05)
    05 FILLER PIC X(01)
    05 P-DEBUG-FLAG PIC X(01)
        88 DEBUG-ON VALUE 'Y'
        88 DEBUG-OFF VALUE 'N'
    05 FILLER PIC X(01)
01 PENDING-AUTH-SUMMARY
    05 PA-ACCT-ID PIC S9(11) COMP-3
    05 PA-CUST-ID PIC 9(09)
    05 PA-AUTH-STATUS PIC X(01)
    05 PA-ACCOUNT-STATUS PIC X(02) OCCURS 5
    05 PA-CREDIT-LIMIT PIC S9(09)V99 COMP-3
    05 PA-CASH-LIMIT PIC S9(09)V99 COMP-3
    05 PA-CREDIT-BALANCE PIC S9(09)V99 COMP-3
    05 PA-CASH-BALANCE PIC S9(09)V99 COMP-3
    05 PA-APPROVED-AUTH-CNT PIC S9(04) COMP
    05 PA-DECLINED-AUTH-CNT PIC S9(04) COMP
    05 PA-APPROVED-AUTH-AMT PIC S9(09)V99 COMP-3
    05 PA-DECLINED-AUTH-AMT PIC S9(09)V99 COMP-3
    05 FILLER PIC X(34)
01 PENDING-AUTH-DETAILS
    05 PA-AUTHORIZATION-KEY
    10 PA-AUTH-DATE-9C PIC S9(05) COMP-3
    10 PA-AUTH-TIME-9C PIC S9(09) COMP-3
    05 PA-AUTH-ORIG-DATE PIC X(06)
    05 PA-AUTH-ORIG-TIME PIC X(06)
    05 PA-CARD-NUM PIC X(16)
    05 PA-AUTH-TYPE PIC X(04)
    05 PA-CARD-EXPIRY-DATE PIC X(04)
    05 PA-MESSAGE-TYPE PIC X(06)
    05 PA-MESSAGE-SOURCE PIC X(06)
    05 PA-AUTH-ID-CODE PIC X(06)
    05 PA-AUTH-RESP-CODE PIC X(02)
        88 PA-AUTH-APPROVED VALUE '00'
    05 PA-AUTH-RESP-REASON PIC X(04)
    05 PA-PROCESSING-CODE PIC 9(06)
    05 PA-TRANSACTION-AMT PIC S9(10)V99 COMP-3
    05 PA-APPROVED-AMT PIC S9(10)V99 COMP-3
    05 PA-MERCHANT-CATAGORY-CODE PIC X(04)
    05 PA-ACQR-COUNTRY-CODE PIC X(03)
    05 PA-POS-ENTRY-MODE PIC 9(02)
    05 PA-MERCHANT-ID PIC X(15)
    05 PA-MERCHANT-NAME PIC X(22)
    05 PA-MERCHANT-CITY PIC X(13)
    05 PA-MERCHANT-STATE PIC X(02)
    05 PA-MERCHANT-ZIP PIC X(09)
    05 PA-TRANSACTION-ID PIC X(15)
    05 PA-MATCH-STATUS PIC X(01)
        88 PA-MATCH-PENDING VALUE 'P'
        88 PA-MATCH-AUTH-DECLINED VALUE 'D'
        88 PA-MATCH-PENDING-EXPIRED VALUE 'E'
        88 PA-MATCHED-WITH-TRAN VALUE 'M'
    05 PA-AUTH-FRAUD PIC X(01)
        88 PA-FRAUD-CONFIRMED VALUE 'F'
        88 PA-FRAUD-REMOVED VALUE 'R'
    05 PA-FRAUD-RPT-DATE PIC X(08)
    05 FILLER PIC X(17)
LINKAGE:
01 IO-PCB-MASK PIC X
01 PGM-PCB-MASK PIC X
"""


# TRACE: COBOL L136-L180 (MAIN-PARA)
def main_para(w):
    # TRACE: COBOL L138-L140 (MAIN-PARA)
    w.perform(p_1000_initialize, p_1000_exit)
    w.perform(p_2000_find_next_auth_summary, p_2000_exit)
    # TRACE: COBOL L142-L167 (MAIN-PARA)
    while not (w.on("ERR-FLG-ON") or w.on("END-OF-AUTHDB")):
        w.perform(p_3000_find_next_auth_dtl, p_3000_exit)
        while not (w.on("NO-MORE-AUTHS")):
            w.perform(p_4000_check_if_expired, p_4000_exit)
            if w.on("QUALIFIED-FOR-DELETE"):
                w.perform(p_5000_delete_auth_dtl, p_5000_exit)
            w.perform(p_3000_find_next_auth_dtl, p_3000_exit)
        if w["PA-APPROVED-AUTH-CNT"] <= 0 and w["PA-APPROVED-AUTH-CNT"] <= 0:
            w.perform(p_6000_delete_auth_summary, p_6000_exit)
        if w["WS-AUTH-SMRY-PROC-CNT"] > w["P-CHKP-FREQ"]:
            w.perform(p_9000_take_checkpoint, p_9000_exit)
            move(0, w["WS-AUTH-SMRY-PROC-CNT"])
        w.perform(p_2000_find_next_auth_summary, p_2000_exit)
    # TRACE: COBOL L169-L180 (MAIN-PARA)
    w.perform(p_9000_take_checkpoint, p_9000_exit)
    w.display(' ')
    w.display('*-------------------------------------*')
    w.display('# TOTAL SUMMARY READ  :', w["WS-NO-SUMRY-READ"])
    w.display('# SUMMARY REC DELETED :', w["WS-NO-SUMRY-DELETED"])
    w.display('# TOTAL DETAILS READ  :', w["WS-NO-DTL-READ"])
    w.display('# DETAILS REC DELETED :', w["WS-NO-DTL-DELETED"])
    w.display('*-------------------------------------*')
    w.display(' ')
    raise GoBack


# TRACE: COBOL L183-L210 (1000-INITIALIZE)
def p_1000_initialize(w):
    # TRACE: COBOL L186-L194 (1000-INITIALIZE)
    w.accept(w["CURRENT-DATE"], "DATE")
    w.accept(w["CURRENT-YYDDD"], "DAY")
    w.accept(w["PRM-INFO"], "SYSIN")
    w.display('STARTING PROGRAM CBPAUP0C::')
    w.display('*-------------------------------------*')
    w.display('CBPAUP0C PARM RECEIVED :', w["PRM-INFO"])
    w.display('TODAYS DATE            :', w["CURRENT-YYDDD"])
    w.display(' ')
    # TRACE: COBOL L196-L200 (1000-INITIALIZE)
    if w["P-EXPIRY-DAYS"].is_numeric():
        move(w["P-EXPIRY-DAYS"], w["WS-EXPIRY-DAYS"])
    else:
        move(5, w["WS-EXPIRY-DAYS"])
    # TRACE: COBOL L201-L209 (1000-INITIALIZE)
    if w["P-CHKP-FREQ"] == SPACES or w["P-CHKP-FREQ"] == 0 or w["P-CHKP-FREQ"] == LOW_VALUES:
        move(5, w["P-CHKP-FREQ"])
    if w["P-CHKP-DIS-FREQ"] == SPACES or w["P-CHKP-DIS-FREQ"] == 0 or w["P-CHKP-DIS-FREQ"] == LOW_VALUES:
        move(10, w["P-CHKP-DIS-FREQ"])
    if w["P-DEBUG-FLAG"] != 'Y':
        move('N', w["P-DEBUG-FLAG"])


# TRACE: COBOL L212-L213 (1000-EXIT)
def p_1000_exit(w):
    pass


# TRACE: COBOL L216-L242 (2000-FIND-NEXT-AUTH-SUMMARY)
def p_2000_find_next_auth_summary(w):
    # TRACE: COBOL L219-L221 (2000-FIND-NEXT-AUTH-SUMMARY)
    if w.on("DEBUG-ON"):
        w.display('DEBUG: AUTH SMRY READ : ', w["WS-NO-SUMRY-READ"])
    # TRACE: COBOL L223-L226 (2000-FIND-NEXT-AUTH-SUMMARY)
    # EXEC DLI GN
    w.exec('CBPAUP0C:223', w["DIBSTAT"], w["PENDING-AUTH-SUMMARY"])
    # TRACE: COBOL L228-L241 (2000-FIND-NEXT-AUTH-SUMMARY)
    if w["DIBSTAT"] == '  ':
        w.set("NOT-END-OF-AUTHDB")
        add(1, w["WS-NO-SUMRY-READ"])
        add(1, w["WS-AUTH-SMRY-PROC-CNT"])
        move(w["PA-ACCT-ID"], w["WS-CURR-APP-ID"])
    elif w["DIBSTAT"] == 'GB':
        w.set("END-OF-AUTHDB")
    else:
        w.display('AUTH SUMMARY READ FAILED  :', w["DIBSTAT"])
        w.display('SUMMARY READ BEFORE ABEND :', w["WS-NO-SUMRY-READ"])
        w.perform(p_9999_abend)


# TRACE: COBOL L243-L244 (2000-EXIT)
def p_2000_exit(w):
    pass


# TRACE: COBOL L248-L272 (3000-FIND-NEXT-AUTH-DTL)
def p_3000_find_next_auth_dtl(w):
    # TRACE: COBOL L251-L253 (3000-FIND-NEXT-AUTH-DTL)
    if w.on("DEBUG-ON"):
        w.display('DEBUG: AUTH DTL READ : ', w["WS-NO-DTL-READ"])
    # TRACE: COBOL L255-L258 (3000-FIND-NEXT-AUTH-DTL)
    # EXEC DLI GNP
    w.exec('CBPAUP0C:255', w["DIBSTAT"], w["PENDING-AUTH-DETAILS"])
    # TRACE: COBOL L259-L271 (3000-FIND-NEXT-AUTH-DTL)
    if w["DIBSTAT"] == '  ':
        w.set("MORE-AUTHS")
        add(1, w["WS-NO-DTL-READ"])
    elif w["DIBSTAT"] == 'GE' or w["DIBSTAT"] == 'GB':
        w.set("NO-MORE-AUTHS")
    else:
        w.display('AUTH DETAIL READ FAILED  :', w["DIBSTAT"])
        w.display('SUMMARY AUTH APP ID      :', w["PA-ACCT-ID"])
        w.display('DETAIL READ BEFORE ABEND :', w["WS-NO-DTL-READ"])
        w.perform(p_9999_abend)


# TRACE: COBOL L273-L274 (3000-EXIT)
def p_3000_exit(w):
    pass


# TRACE: COBOL L277-L298 (4000-CHECK-IF-EXPIRED)
def p_4000_check_if_expired(w):
    # TRACE: COBOL L280-L282 (4000-CHECK-IF-EXPIRED)
    store(99999 - w["PA-AUTH-DATE-9C"], w["WS-AUTH-DATE"])
    store(w["CURRENT-YYDDD"] - w["WS-AUTH-DATE"], w["WS-DAY-DIFF"])
    # TRACE: COBOL L284-L296 (4000-CHECK-IF-EXPIRED)
    if w["WS-DAY-DIFF"] >= w["WS-EXPIRY-DAYS"]:
        w.set("QUALIFIED-FOR-DELETE")
        if w["PA-AUTH-RESP-CODE"] == '00':
            subtract(1, w["PA-APPROVED-AUTH-CNT"])
            subtract(w["PA-APPROVED-AMT"], w["PA-APPROVED-AUTH-AMT"])
        else:
            subtract(1, w["PA-DECLINED-AUTH-CNT"])
            subtract(w["PA-TRANSACTION-AMT"], w["PA-DECLINED-AUTH-AMT"])
    else:
        w.set("NOT-QUALIFIED-FOR-DELETE")


# TRACE: COBOL L299-L300 (4000-EXIT)
def p_4000_exit(w):
    pass


# TRACE: COBOL L303-L323 (5000-DELETE-AUTH-DTL)
def p_5000_delete_auth_dtl(w):
    # TRACE: COBOL L306-L308 (5000-DELETE-AUTH-DTL)
    if w.on("DEBUG-ON"):
        w.display('DEBUG: AUTH DTL DLET : ', w["PA-ACCT-ID"])
    # TRACE: COBOL L310-L313 (5000-DELETE-AUTH-DTL)
    # EXEC DLI DLET
    w.exec('CBPAUP0C:310', w["DIBSTAT"], w["PENDING-AUTH-DETAILS"])
    # TRACE: COBOL L315-L321 (5000-DELETE-AUTH-DTL)
    if w["DIBSTAT"] == SPACES:
        add(1, w["WS-NO-DTL-DELETED"])
    else:
        w.display('AUTH DETAIL DELETE FAILED :', w["DIBSTAT"])
        w.display('AUTH APP ID               :', w["PA-ACCT-ID"])
        w.perform(p_9999_abend)


# TRACE: COBOL L324-L325 (5000-EXIT)
def p_5000_exit(w):
    pass


# TRACE: COBOL L328-L347 (6000-DELETE-AUTH-SUMMARY)
def p_6000_delete_auth_summary(w):
    # TRACE: COBOL L331-L333 (6000-DELETE-AUTH-SUMMARY)
    if w.on("DEBUG-ON"):
        w.display('DEBUG: AUTH SMRY DLET : ', w["PA-ACCT-ID"])
    # TRACE: COBOL L335-L338 (6000-DELETE-AUTH-SUMMARY)
    # EXEC DLI DLET
    w.exec('CBPAUP0C:335', w["DIBSTAT"], w["PENDING-AUTH-SUMMARY"])
    # TRACE: COBOL L340-L346 (6000-DELETE-AUTH-SUMMARY)
    if w["DIBSTAT"] == SPACES:
        add(1, w["WS-NO-SUMRY-DELETED"])
    else:
        w.display('AUTH SUMMARY DELETE FAILED :', w["DIBSTAT"])
        w.display('AUTH APP ID                :', w["PA-ACCT-ID"])
        w.perform(p_9999_abend)


# TRACE: COBOL L348-L349 (6000-EXIT)
def p_6000_exit(w):
    pass


# TRACE: COBOL L352-L372 (9000-TAKE-CHECKPOINT)
def p_9000_take_checkpoint(w):
    # TRACE: COBOL L355-L356 (9000-TAKE-CHECKPOINT)
    # EXEC DLI CHKP
    w.exec('CBPAUP0C:355', w["DIBSTAT"])
    # TRACE: COBOL L358-L370 (9000-TAKE-CHECKPOINT)
    if w["DIBSTAT"] == SPACES:
        add(1, w["WS-NO-CHKP"])
        if w["WS-NO-CHKP"] >= w["P-CHKP-DIS-FREQ"]:
            move(0, w["WS-NO-CHKP"])
            w.display('CHKP SUCCESS: AUTH COUNT - ', w["WS-NO-SUMRY-READ"], ', APP ID - ', w["WS-CURR-APP-ID"])
    else:
        w.display('CHKP FAILED: DIBSTAT - ', w["DIBSTAT"], ', REC COUNT - ', w["WS-NO-SUMRY-READ"], ', APP ID - ',
            w["WS-CURR-APP-ID"])
        w.perform(p_9999_abend)


# TRACE: COBOL L373-L374 (9000-EXIT)
def p_9000_exit(w):
    pass


# TRACE: COBOL L377-L383 (9999-ABEND)
def p_9999_abend(w):
    # TRACE: COBOL L380-L383 (9999-ABEND)
    w.display('CBPAUP0C ABENDING ...')
    move(16, w["RETURN-CODE"])
    raise GoBack


# TRACE: COBOL L385-L386 (9999-EXIT)
def p_9999_exit(w):
    pass


PROGRAM = Program("CBPAUP0C", DATA, [
    main_para, p_1000_initialize, p_1000_exit, p_2000_find_next_auth_summary, p_2000_exit, p_3000_find_next_auth_dtl,
    p_3000_exit, p_4000_check_if_expired, p_4000_exit, p_5000_delete_auth_dtl, p_5000_exit, p_6000_delete_auth_summary,
    p_6000_exit, p_9000_take_checkpoint, p_9000_exit, p_9999_abend, p_9999_exit], using=('IO-PCB-MASK', 'PGM-PCB-MASK'))


def run(files: dict) -> dict:
    return play(PROGRAM, files)
