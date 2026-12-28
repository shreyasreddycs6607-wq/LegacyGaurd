"""Python translation of CORPT00C: Print Transaction reports by submitting batch.

Written by rule by runner/cobol2py.py, not by hand and not by an AI: one function per paragraph, one statement per
statement. translations/_machine.py holds what the statements do. The commands to CICS, DB2, IMS and MQ go to
LegacyGuard's stand-in for them (runner/region.py), the same one the original runs on."""
from translations._machine import (
    add, current_date, date_of_integer, GoBack, GoTo, initialize, integer_of_date, LOW_VALUES, move, numval_c, play, Program,
    SPACES, store, string_into, ZEROS)

DATA = r"""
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
    05 WS-PGMNAME PIC X(08) VALUE 'CORPT00C'
    05 WS-TRANID PIC X(04) VALUE 'CR00'
    05 WS-MESSAGE PIC X(80) VALUE SPACES
    05 WS-TRANSACT-FILE PIC X(08) VALUE 'TRANSACT'
    05 WS-ERR-FLG PIC X(01) VALUE 'N'
        88 ERR-FLG-ON VALUE 'Y'
        88 ERR-FLG-OFF VALUE 'N'
    05 WS-TRANSACT-EOF PIC X(01) VALUE 'N'
        88 TRANSACT-EOF VALUE 'Y'
        88 TRANSACT-NOT-EOF VALUE 'N'
    05 WS-SEND-ERASE-FLG PIC X(01) VALUE 'Y'
        88 SEND-ERASE-YES VALUE 'Y'
        88 SEND-ERASE-NO VALUE 'N'
    05 WS-END-LOOP PIC X(01) VALUE 'N'
        88 END-LOOP-YES VALUE 'Y'
        88 END-LOOP-NO VALUE 'N'
    05 WS-RESP-CD PIC S9(09) COMP VALUE ZEROS
    05 WS-REAS-CD PIC S9(09) COMP VALUE ZEROS
    05 WS-REC-COUNT PIC S9(04) COMP VALUE ZEROS
    05 WS-IDX PIC S9(04) COMP VALUE ZEROS
    05 WS-REPORT-NAME PIC X(10) VALUE SPACES
    05 WS-START-DATE
    10 WS-START-DATE-YYYY PIC X(04) VALUE SPACES
    10 FILLER PIC X(01) VALUE '-'
    10 WS-START-DATE-MM PIC X(02) VALUE SPACES
    10 FILLER PIC X(01) VALUE '-'
    10 WS-START-DATE-DD PIC X(02) VALUE SPACES
    05 WS-END-DATE
    10 WS-END-DATE-YYYY PIC X(04) VALUE SPACES
    10 FILLER PIC X(01) VALUE '-'
    10 WS-END-DATE-MM PIC X(02) VALUE SPACES
    10 FILLER PIC X(01) VALUE '-'
    10 WS-END-DATE-DD PIC X(02) VALUE SPACES
    05 WS-DATE-FORMAT PIC X(10) VALUE 'YYYY-MM-DD'
    05 WS-NUM-99 PIC 99 VALUE 0
    05 WS-NUM-9999 PIC 9999 VALUE 0
    05 WS-TRAN-AMT PIC +99999999.99
    05 WS-TRAN-DATE PIC X(08) VALUE '00/00/00'
    05 JCL-RECORD PIC X(80) VALUE ' '
01 JOB-DATA
    02 JOB-DATA-1
    05 FILLER PIC X(80) VALUE "//TRNRPT00 JOB 'TRAN REPORT',CLASS=A,MSGCLASS=0,"
    05 FILLER PIC X(80) VALUE "// NOTIFY=&SYSUID"
    05 FILLER PIC X(80) VALUE "//*"
    05 FILLER PIC X(80) VALUE "//JOBLIB JCLLIB ORDER=('AWS.M2.CARDDEMO.PROC')"
    05 FILLER PIC X(80) VALUE "//*"
    05 FILLER PIC X(80) VALUE "//STEP10 EXEC PROC=TRANREPT"
    05 FILLER PIC X(80) VALUE "//*"
    05 FILLER PIC X(80) VALUE "//STEP05R.SYMNAMES DD *"
    05 FILLER PIC X(80) VALUE "TRAN-CARD-NUM,263,16,ZD"
    05 FILLER PIC X(80) VALUE "TRAN-PROC-DT,305,10,CH"
    05 FILLER-1
    10 FILLER PIC X(18) VALUE "PARM-START-DATE,C'"
    10 PARM-START-DATE-1 PIC X(10) VALUE SPACES
    10 FILLER PIC X(52) VALUE "'"
    05 FILLER-2
    10 FILLER PIC X(16) VALUE "PARM-END-DATE,C'"
    10 PARM-END-DATE-1 PIC X(10) VALUE SPACES
    10 FILLER PIC X(54) VALUE "'"
    05 FILLER PIC X(80) VALUE "/*"
    05 FILLER PIC X(80) VALUE "//STEP10R.DATEPARM DD *"
    05 FILLER-3
    10 PARM-START-DATE-2 PIC X(10) VALUE SPACES
    10 FILLER PIC X VALUE SPACE
    10 PARM-END-DATE-2 PIC X(10) VALUE SPACES
    10 FILLER PIC X(59) VALUE SPACES
    05 FILLER PIC X(80) VALUE "/*"
    05 FILLER PIC X(80) VALUE "/*EOF"
    02 JOB-DATA-2 REDEFINES JOB-DATA-1
    05 JOB-LINES OCCURS 1000 PIC X(80)
01 CSUTLDTC-PARM
    05 CSUTLDTC-DATE PIC X(10)
    05 CSUTLDTC-DATE-FORMAT PIC X(10)
    05 CSUTLDTC-RESULT
    10 CSUTLDTC-RESULT-SEV-CD PIC X(04)
    10 FILLER PIC X(11)
    10 CSUTLDTC-RESULT-MSG-NUM PIC X(04)
    10 CSUTLDTC-RESULT-MSG PIC X(61)
01 CARDDEMO-COMMAREA
    05 CDEMO-GENERAL-INFO
    10 CDEMO-FROM-TRANID PIC X(04)
    10 CDEMO-FROM-PROGRAM PIC X(08)
    10 CDEMO-TO-TRANID PIC X(04)
    10 CDEMO-TO-PROGRAM PIC X(08)
    10 CDEMO-USER-ID PIC X(08)
    10 CDEMO-USER-TYPE PIC X(01)
        88 CDEMO-USRTYP-ADMIN VALUE 'A'
        88 CDEMO-USRTYP-USER VALUE 'U'
    10 CDEMO-PGM-CONTEXT PIC 9(01)
        88 CDEMO-PGM-ENTER VALUE 0
        88 CDEMO-PGM-REENTER VALUE 1
    05 CDEMO-CUSTOMER-INFO
    10 CDEMO-CUST-ID PIC 9(09)
    10 CDEMO-CUST-FNAME PIC X(25)
    10 CDEMO-CUST-MNAME PIC X(25)
    10 CDEMO-CUST-LNAME PIC X(25)
    05 CDEMO-ACCOUNT-INFO
    10 CDEMO-ACCT-ID PIC 9(11)
    10 CDEMO-ACCT-STATUS PIC X(01)
    05 CDEMO-CARD-INFO
    10 CDEMO-CARD-NUM PIC 9(16)
    05 CDEMO-MORE-INFO
    10 CDEMO-LAST-MAP PIC X(7)
    10 CDEMO-LAST-MAPSET PIC X(7)
01 CORPT0AI
    02 FILLER PIC X(12)
    02 TRNNAMEL COMP PIC S9(4)
    02 TRNNAMEF PIC X
    02 FILLER REDEFINES TRNNAMEF
    03 TRNNAMEA PIC X
    02 FILLER PIC X(4)
    02 TRNNAMEI PIC X(4)
    02 TITLE01L COMP PIC S9(4)
    02 TITLE01F PIC X
    02 FILLER REDEFINES TITLE01F
    03 TITLE01A PIC X
    02 FILLER PIC X(4)
    02 TITLE01I PIC X(40)
    02 CURDATEL COMP PIC S9(4)
    02 CURDATEF PIC X
    02 FILLER REDEFINES CURDATEF
    03 CURDATEA PIC X
    02 FILLER PIC X(4)
    02 CURDATEI PIC X(8)
    02 PGMNAMEL COMP PIC S9(4)
    02 PGMNAMEF PIC X
    02 FILLER REDEFINES PGMNAMEF
    03 PGMNAMEA PIC X
    02 FILLER PIC X(4)
    02 PGMNAMEI PIC X(8)
    02 TITLE02L COMP PIC S9(4)
    02 TITLE02F PIC X
    02 FILLER REDEFINES TITLE02F
    03 TITLE02A PIC X
    02 FILLER PIC X(4)
    02 TITLE02I PIC X(40)
    02 CURTIMEL COMP PIC S9(4)
    02 CURTIMEF PIC X
    02 FILLER REDEFINES CURTIMEF
    03 CURTIMEA PIC X
    02 FILLER PIC X(4)
    02 CURTIMEI PIC X(8)
    02 MONTHLYL COMP PIC S9(4)
    02 MONTHLYF PIC X
    02 FILLER REDEFINES MONTHLYF
    03 MONTHLYA PIC X
    02 FILLER PIC X(4)
    02 MONTHLYI PIC X(1)
    02 YEARLYL COMP PIC S9(4)
    02 YEARLYF PIC X
    02 FILLER REDEFINES YEARLYF
    03 YEARLYA PIC X
    02 FILLER PIC X(4)
    02 YEARLYI PIC X(1)
    02 CUSTOML COMP PIC S9(4)
    02 CUSTOMF PIC X
    02 FILLER REDEFINES CUSTOMF
    03 CUSTOMA PIC X
    02 FILLER PIC X(4)
    02 CUSTOMI PIC X(1)
    02 SDTMML COMP PIC S9(4)
    02 SDTMMF PIC X
    02 FILLER REDEFINES SDTMMF
    03 SDTMMA PIC X
    02 FILLER PIC X(4)
    02 SDTMMI PIC X(2)
    02 SDTDDL COMP PIC S9(4)
    02 SDTDDF PIC X
    02 FILLER REDEFINES SDTDDF
    03 SDTDDA PIC X
    02 FILLER PIC X(4)
    02 SDTDDI PIC X(2)
    02 SDTYYYYL COMP PIC S9(4)
    02 SDTYYYYF PIC X
    02 FILLER REDEFINES SDTYYYYF
    03 SDTYYYYA PIC X
    02 FILLER PIC X(4)
    02 SDTYYYYI PIC X(4)
    02 EDTMML COMP PIC S9(4)
    02 EDTMMF PIC X
    02 FILLER REDEFINES EDTMMF
    03 EDTMMA PIC X
    02 FILLER PIC X(4)
    02 EDTMMI PIC X(2)
    02 EDTDDL COMP PIC S9(4)
    02 EDTDDF PIC X
    02 FILLER REDEFINES EDTDDF
    03 EDTDDA PIC X
    02 FILLER PIC X(4)
    02 EDTDDI PIC X(2)
    02 EDTYYYYL COMP PIC S9(4)
    02 EDTYYYYF PIC X
    02 FILLER REDEFINES EDTYYYYF
    03 EDTYYYYA PIC X
    02 FILLER PIC X(4)
    02 EDTYYYYI PIC X(4)
    02 CONFIRML COMP PIC S9(4)
    02 CONFIRMF PIC X
    02 FILLER REDEFINES CONFIRMF
    03 CONFIRMA PIC X
    02 FILLER PIC X(4)
    02 CONFIRMI PIC X(1)
    02 ERRMSGL COMP PIC S9(4)
    02 ERRMSGF PIC X
    02 FILLER REDEFINES ERRMSGF
    03 ERRMSGA PIC X
    02 FILLER PIC X(4)
    02 ERRMSGI PIC X(78)
01 CORPT0AO REDEFINES CORPT0AI
    02 FILLER PIC X(12)
    02 FILLER PIC X(3)
    02 TRNNAMEC PIC X
    02 TRNNAMEP PIC X
    02 TRNNAMEH PIC X
    02 TRNNAMEV PIC X
    02 TRNNAMEO PIC X(4)
    02 FILLER PIC X(3)
    02 TITLE01C PIC X
    02 TITLE01P PIC X
    02 TITLE01H PIC X
    02 TITLE01V PIC X
    02 TITLE01O PIC X(40)
    02 FILLER PIC X(3)
    02 CURDATEC PIC X
    02 CURDATEP PIC X
    02 CURDATEH PIC X
    02 CURDATEV PIC X
    02 CURDATEO PIC X(8)
    02 FILLER PIC X(3)
    02 PGMNAMEC PIC X
    02 PGMNAMEP PIC X
    02 PGMNAMEH PIC X
    02 PGMNAMEV PIC X
    02 PGMNAMEO PIC X(8)
    02 FILLER PIC X(3)
    02 TITLE02C PIC X
    02 TITLE02P PIC X
    02 TITLE02H PIC X
    02 TITLE02V PIC X
    02 TITLE02O PIC X(40)
    02 FILLER PIC X(3)
    02 CURTIMEC PIC X
    02 CURTIMEP PIC X
    02 CURTIMEH PIC X
    02 CURTIMEV PIC X
    02 CURTIMEO PIC X(8)
    02 FILLER PIC X(3)
    02 MONTHLYC PIC X
    02 MONTHLYP PIC X
    02 MONTHLYH PIC X
    02 MONTHLYV PIC X
    02 MONTHLYO PIC X(1)
    02 FILLER PIC X(3)
    02 YEARLYC PIC X
    02 YEARLYP PIC X
    02 YEARLYH PIC X
    02 YEARLYV PIC X
    02 YEARLYO PIC X(1)
    02 FILLER PIC X(3)
    02 CUSTOMC PIC X
    02 CUSTOMP PIC X
    02 CUSTOMH PIC X
    02 CUSTOMV PIC X
    02 CUSTOMO PIC X(1)
    02 FILLER PIC X(3)
    02 SDTMMC PIC X
    02 SDTMMP PIC X
    02 SDTMMH PIC X
    02 SDTMMV PIC X
    02 SDTMMO PIC X(2)
    02 FILLER PIC X(3)
    02 SDTDDC PIC X
    02 SDTDDP PIC X
    02 SDTDDH PIC X
    02 SDTDDV PIC X
    02 SDTDDO PIC X(2)
    02 FILLER PIC X(3)
    02 SDTYYYYC PIC X
    02 SDTYYYYP PIC X
    02 SDTYYYYH PIC X
    02 SDTYYYYV PIC X
    02 SDTYYYYO PIC X(4)
    02 FILLER PIC X(3)
    02 EDTMMC PIC X
    02 EDTMMP PIC X
    02 EDTMMH PIC X
    02 EDTMMV PIC X
    02 EDTMMO PIC X(2)
    02 FILLER PIC X(3)
    02 EDTDDC PIC X
    02 EDTDDP PIC X
    02 EDTDDH PIC X
    02 EDTDDV PIC X
    02 EDTDDO PIC X(2)
    02 FILLER PIC X(3)
    02 EDTYYYYC PIC X
    02 EDTYYYYP PIC X
    02 EDTYYYYH PIC X
    02 EDTYYYYV PIC X
    02 EDTYYYYO PIC X(4)
    02 FILLER PIC X(3)
    02 CONFIRMC PIC X
    02 CONFIRMP PIC X
    02 CONFIRMH PIC X
    02 CONFIRMV PIC X
    02 CONFIRMO PIC X(1)
    02 FILLER PIC X(3)
    02 ERRMSGC PIC X
    02 ERRMSGP PIC X
    02 ERRMSGH PIC X
    02 ERRMSGV PIC X
    02 ERRMSGO PIC X(78)
01 CCDA-SCREEN-TITLE
    05 CCDA-TITLE01 PIC X(40) VALUE '      AWS Mainframe Modernization       '
    05 CCDA-TITLE02 PIC X(40) VALUE '              CardDemo                  '
    05 CCDA-THANK-YOU PIC X(40) VALUE 'Thank you for using CCDA application... '
01 WS-DATE-TIME
    05 WS-CURDATE-DATA
    10 WS-CURDATE
    15 WS-CURDATE-YEAR PIC 9(04)
    15 WS-CURDATE-MONTH PIC 9(02)
    15 WS-CURDATE-DAY PIC 9(02)
    10 WS-CURDATE-N REDEFINES WS-CURDATE PIC 9(08)
    10 WS-CURTIME
    15 WS-CURTIME-HOURS PIC 9(02)
    15 WS-CURTIME-MINUTE PIC 9(02)
    15 WS-CURTIME-SECOND PIC 9(02)
    15 WS-CURTIME-MILSEC PIC 9(02)
    10 WS-CURTIME-N REDEFINES WS-CURTIME PIC 9(08)
    05 WS-CURDATE-MM-DD-YY
    10 WS-CURDATE-MM PIC 9(02)
    10 FILLER PIC X(01) VALUE '/'
    10 WS-CURDATE-DD PIC 9(02)
    10 FILLER PIC X(01) VALUE '/'
    10 WS-CURDATE-YY PIC 9(02)
    05 WS-CURTIME-HH-MM-SS
    10 WS-CURTIME-HH PIC 9(02)
    10 FILLER PIC X(01) VALUE ':'
    10 WS-CURTIME-MM PIC 9(02)
    10 FILLER PIC X(01) VALUE ':'
    10 WS-CURTIME-SS PIC 9(02)
    05 WS-TIMESTAMP
    10 WS-TIMESTAMP-DT-YYYY PIC 9(04)
    10 FILLER PIC X(01) VALUE '-'
    10 WS-TIMESTAMP-DT-MM PIC 9(02)
    10 FILLER PIC X(01) VALUE '-'
    10 WS-TIMESTAMP-DT-DD PIC 9(02)
    10 FILLER PIC X(01) VALUE ' '
    10 WS-TIMESTAMP-TM-HH PIC 9(02)
    10 FILLER PIC X(01) VALUE ':'
    10 WS-TIMESTAMP-TM-MM PIC 9(02)
    10 FILLER PIC X(01) VALUE ':'
    10 WS-TIMESTAMP-TM-SS PIC 9(02)
    10 FILLER PIC X(01) VALUE '.'
    10 WS-TIMESTAMP-TM-MS6 PIC 9(06)
01 CCDA-COMMON-MESSAGES
    05 CCDA-MSG-THANK-YOU PIC X(50) VALUE 'Thank you for using CardDemo application...      '
    05 CCDA-MSG-INVALID-KEY PIC X(50) VALUE 'Invalid key pressed. Please see below...         '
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
01 DFHAID
    05 DFHNULL PIC X VALUE X'00'
    05 DFHENTER PIC X VALUE "'"
    05 DFHCLEAR PIC X VALUE '_'
    05 DFHPA1 PIC X VALUE '%'
    05 DFHPA2 PIC X VALUE '>'
    05 DFHPA3 PIC X VALUE ','
    05 DFHPF1 PIC X VALUE '1'
    05 DFHPF2 PIC X VALUE '2'
    05 DFHPF3 PIC X VALUE '3'
    05 DFHPF4 PIC X VALUE '4'
    05 DFHPF5 PIC X VALUE '5'
    05 DFHPF6 PIC X VALUE '6'
    05 DFHPF7 PIC X VALUE '7'
    05 DFHPF8 PIC X VALUE '8'
    05 DFHPF9 PIC X VALUE '9'
    05 DFHPF10 PIC X VALUE ':'
    05 DFHPF11 PIC X VALUE '#'
    05 DFHPF12 PIC X VALUE '@'
    05 DFHPF13 PIC X VALUE 'A'
    05 DFHPF14 PIC X VALUE 'B'
    05 DFHPF15 PIC X VALUE 'C'
    05 DFHPF16 PIC X VALUE 'D'
    05 DFHPF17 PIC X VALUE 'E'
    05 DFHPF18 PIC X VALUE 'F'
    05 DFHPF19 PIC X VALUE 'G'
    05 DFHPF20 PIC X VALUE 'H'
    05 DFHPF21 PIC X VALUE 'I'
    05 DFHPF22 PIC X VALUE '['
    05 DFHPF23 PIC X VALUE '.'
    05 DFHPF24 PIC X VALUE '<'
01 DFHBMSCA
    05 DFHBMPRO PIC X VALUE '-'
    05 DFHBMUNP PIC X VALUE ' '
    05 DFHBMUNN PIC X VALUE '&'
    05 DFHBMPRF PIC X VALUE '/'
    05 DFHBMASK PIC X VALUE '0'
    05 DFHBMASF PIC X VALUE '1'
    05 DFHBMASB PIC X VALUE '8'
    05 DFHBMBRY PIC X VALUE 'H'
    05 DFHBMDAR PIC X VALUE '<'
    05 DFHBMFSE PIC X VALUE 'A'
    05 DFHDFCOL PIC X VALUE X'FF'
    05 DFHBLUE PIC X VALUE '1'
    05 DFHRED PIC X VALUE '2'
    05 DFHPINK PIC X VALUE '3'
    05 DFHGREEN PIC X VALUE '4'
    05 DFHTURQ PIC X VALUE '5'
    05 DFHYELLO PIC X VALUE '6'
    05 DFHNEUTR PIC X VALUE '7'
LINKAGE:
01 DFHCOMMAREA
    05 LK-COMMAREA PIC X(01) OCCURS 1 TO 32767 DEPENDING ON EIBCALEN
"""


# TRACE: COBOL L163-L202 (MAIN-PARA)
def main_para(w):
    # TRACE: COBOL L165-L170 (MAIN-PARA)
    w.set("ERR-FLG-OFF")
    w.set("TRANSACT-NOT-EOF")
    w.set("SEND-ERASE-YES")
    move(SPACES, w["WS-MESSAGE"], w["ERRMSGO OF CORPT0AO"])
    # TRACE: COBOL L172-L197 (MAIN-PARA)
    if w["EIBCALEN"] == 0:
        move('COSGN00C', w["CDEMO-TO-PROGRAM"])
        w.perform(return_to_prev_screen)
    else:
        move(w["DFHCOMMAREA"].part(1, w["EIBCALEN"]), w["CARDDEMO-COMMAREA"])
        if not w.on("CDEMO-PGM-REENTER"):
            w.set("CDEMO-PGM-REENTER")
            move(LOW_VALUES, w["CORPT0AO"])
            move(-1, w["MONTHLYL OF CORPT0AI"])
            w.perform(send_trnrpt_screen)
        else:
            w.perform(receive_trnrpt_screen)
            if w["EIBAID"] == w["DFHENTER"]:
                w.perform(process_enter_key)
            elif w["EIBAID"] == w["DFHPF3"]:
                move('COMEN01C', w["CDEMO-TO-PROGRAM"])
                w.perform(return_to_prev_screen)
            else:
                move('Y', w["WS-ERR-FLG"])
                move(-1, w["MONTHLYL OF CORPT0AI"])
                move(w["CCDA-MSG-INVALID-KEY"], w["WS-MESSAGE"])
                w.perform(send_trnrpt_screen)
    # TRACE: COBOL L199-L202 (MAIN-PARA)
    # EXEC CICS RETURN
    w.exec('CORPT00C:199', w["EIBRESP"], w["EIBRESP2"], w["WS-TRANID"], w["CARDDEMO-COMMAREA"])
    if w["LG-ACT"] == 1:
        raise GoBack


# TRACE: COBOL L208-L456 (PROCESS-ENTER-KEY)
def process_enter_key(w):
    # TRACE: COBOL L210-L210 (PROCESS-ENTER-KEY)
    w.display('PROCESS ENTER KEY')
    # TRACE: COBOL L212-L443 (PROCESS-ENTER-KEY)
    if w["MONTHLYI OF CORPT0AI"] != SPACES and w["MONTHLYI OF CORPT0AI"] != LOW_VALUES:
        move('Monthly', w["WS-REPORT-NAME"])
        move(current_date(), w["WS-CURDATE-DATA"])
        move(w["WS-CURDATE-YEAR"], w["WS-START-DATE-YYYY"])
        move(w["WS-CURDATE-MONTH"], w["WS-START-DATE-MM"])
        move('01', w["WS-START-DATE-DD"])
        move(w["WS-START-DATE"], w["PARM-START-DATE-1"], w["PARM-START-DATE-2"])
        move(1, w["WS-CURDATE-DAY"])
        add(1, w["WS-CURDATE-MONTH"])
        if w["WS-CURDATE-MONTH"] > 12:
            add(1, w["WS-CURDATE-YEAR"])
            move(1, w["WS-CURDATE-MONTH"])
        store(date_of_integer(integer_of_date(w["WS-CURDATE-N"]) - 1), w["WS-CURDATE-N"])
        move(w["WS-CURDATE-YEAR"], w["WS-END-DATE-YYYY"])
        move(w["WS-CURDATE-MONTH"], w["WS-END-DATE-MM"])
        move(w["WS-CURDATE-DAY"], w["WS-END-DATE-DD"])
        move(w["WS-END-DATE"], w["PARM-END-DATE-1"], w["PARM-END-DATE-2"])
        w.perform(submit_job_to_intrdr)
    elif w["YEARLYI OF CORPT0AI"] != SPACES and w["YEARLYI OF CORPT0AI"] != LOW_VALUES:
        move('Yearly', w["WS-REPORT-NAME"])
        move(current_date(), w["WS-CURDATE-DATA"])
        move(w["WS-CURDATE-YEAR"], w["WS-START-DATE-YYYY"], w["WS-END-DATE-YYYY"])
        move('01', w["WS-START-DATE-MM"], w["WS-START-DATE-DD"])
        move(w["WS-START-DATE"], w["PARM-START-DATE-1"], w["PARM-START-DATE-2"])
        move('12', w["WS-END-DATE-MM"])
        move('31', w["WS-END-DATE-DD"])
        move(w["WS-END-DATE"], w["PARM-END-DATE-1"], w["PARM-END-DATE-2"])
        w.perform(submit_job_to_intrdr)
    elif w["CUSTOMI OF CORPT0AI"] != SPACES and w["CUSTOMI OF CORPT0AI"] != LOW_VALUES:
        if w["SDTMMI OF CORPT0AI"] == SPACES or w["SDTMMI OF CORPT0AI"] == LOW_VALUES:
            move('Start Date - Month can NOT be empty...', w["WS-MESSAGE"])
            move('Y', w["WS-ERR-FLG"])
            move(-1, w["SDTMML OF CORPT0AI"])
            w.perform(send_trnrpt_screen)
        elif w["SDTDDI OF CORPT0AI"] == SPACES or w["SDTDDI OF CORPT0AI"] == LOW_VALUES:
            move('Start Date - Day can NOT be empty...', w["WS-MESSAGE"])
            move('Y', w["WS-ERR-FLG"])
            move(-1, w["SDTDDL OF CORPT0AI"])
            w.perform(send_trnrpt_screen)
        elif w["SDTYYYYI OF CORPT0AI"] == SPACES or w["SDTYYYYI OF CORPT0AI"] == LOW_VALUES:
            move('Start Date - Year can NOT be empty...', w["WS-MESSAGE"])
            move('Y', w["WS-ERR-FLG"])
            move(-1, w["SDTYYYYL OF CORPT0AI"])
            w.perform(send_trnrpt_screen)
        elif w["EDTMMI OF CORPT0AI"] == SPACES or w["EDTMMI OF CORPT0AI"] == LOW_VALUES:
            move('End Date - Month can NOT be empty...', w["WS-MESSAGE"])
            move('Y', w["WS-ERR-FLG"])
            move(-1, w["EDTMML OF CORPT0AI"])
            w.perform(send_trnrpt_screen)
        elif w["EDTDDI OF CORPT0AI"] == SPACES or w["EDTDDI OF CORPT0AI"] == LOW_VALUES:
            move('End Date - Day can NOT be empty...', w["WS-MESSAGE"])
            move('Y', w["WS-ERR-FLG"])
            move(-1, w["EDTDDL OF CORPT0AI"])
            w.perform(send_trnrpt_screen)
        elif w["EDTYYYYI OF CORPT0AI"] == SPACES or w["EDTYYYYI OF CORPT0AI"] == LOW_VALUES:
            move('End Date - Year can NOT be empty...', w["WS-MESSAGE"])
            move('Y', w["WS-ERR-FLG"])
            move(-1, w["EDTYYYYL OF CORPT0AI"])
            w.perform(send_trnrpt_screen)
        else:
            pass
        store(numval_c(w["SDTMMI OF CORPT0AI"]), w["WS-NUM-99"])
        move(w["WS-NUM-99"], w["SDTMMI OF CORPT0AI"])
        store(numval_c(w["SDTDDI OF CORPT0AI"]), w["WS-NUM-99"])
        move(w["WS-NUM-99"], w["SDTDDI OF CORPT0AI"])
        store(numval_c(w["SDTYYYYI OF CORPT0AI"]), w["WS-NUM-9999"])
        move(w["WS-NUM-9999"], w["SDTYYYYI OF CORPT0AI"])
        store(numval_c(w["EDTMMI OF CORPT0AI"]), w["WS-NUM-99"])
        move(w["WS-NUM-99"], w["EDTMMI OF CORPT0AI"])
        store(numval_c(w["EDTDDI OF CORPT0AI"]), w["WS-NUM-99"])
        move(w["WS-NUM-99"], w["EDTDDI OF CORPT0AI"])
        store(numval_c(w["EDTYYYYI OF CORPT0AI"]), w["WS-NUM-9999"])
        move(w["WS-NUM-9999"], w["EDTYYYYI OF CORPT0AI"])
        if not w["SDTMMI OF CORPT0AI"].is_numeric() or w["SDTMMI OF CORPT0AI"] > '12':
            move('Start Date - Not a valid Month...', w["WS-MESSAGE"])
            move('Y', w["WS-ERR-FLG"])
            move(-1, w["SDTMML OF CORPT0AI"])
            w.perform(send_trnrpt_screen)
        if not w["SDTDDI OF CORPT0AI"].is_numeric() or w["SDTDDI OF CORPT0AI"] > '31':
            move('Start Date - Not a valid Day...', w["WS-MESSAGE"])
            move('Y', w["WS-ERR-FLG"])
            move(-1, w["SDTDDL OF CORPT0AI"])
            w.perform(send_trnrpt_screen)
        if not w["SDTYYYYI OF CORPT0AI"].is_numeric():
            move('Start Date - Not a valid Year...', w["WS-MESSAGE"])
            move('Y', w["WS-ERR-FLG"])
            move(-1, w["SDTYYYYL OF CORPT0AI"])
            w.perform(send_trnrpt_screen)
        if not w["EDTMMI OF CORPT0AI"].is_numeric() or w["EDTMMI OF CORPT0AI"] > '12':
            move('End Date - Not a valid Month...', w["WS-MESSAGE"])
            move('Y', w["WS-ERR-FLG"])
            move(-1, w["EDTMML OF CORPT0AI"])
            w.perform(send_trnrpt_screen)
        if not w["EDTDDI OF CORPT0AI"].is_numeric() or w["EDTDDI OF CORPT0AI"] > '31':
            move('End Date - Not a valid Day...', w["WS-MESSAGE"])
            move('Y', w["WS-ERR-FLG"])
            move(-1, w["EDTDDL OF CORPT0AI"])
            w.perform(send_trnrpt_screen)
        if not w["EDTYYYYI OF CORPT0AI"].is_numeric():
            move('End Date - Not a valid Year...', w["WS-MESSAGE"])
            move('Y', w["WS-ERR-FLG"])
            move(-1, w["EDTYYYYL OF CORPT0AI"])
            w.perform(send_trnrpt_screen)
        move(w["SDTYYYYI OF CORPT0AI"], w["WS-START-DATE-YYYY"])
        move(w["SDTMMI OF CORPT0AI"], w["WS-START-DATE-MM"])
        move(w["SDTDDI OF CORPT0AI"], w["WS-START-DATE-DD"])
        move(w["EDTYYYYI OF CORPT0AI"], w["WS-END-DATE-YYYY"])
        move(w["EDTMMI OF CORPT0AI"], w["WS-END-DATE-MM"])
        move(w["EDTDDI OF CORPT0AI"], w["WS-END-DATE-DD"])
        move(w["WS-START-DATE"], w["CSUTLDTC-DATE"])
        move(w["WS-DATE-FORMAT"], w["CSUTLDTC-DATE-FORMAT"])
        move(SPACES, w["CSUTLDTC-RESULT"])
        w.call('CSUTLDTC', w["CSUTLDTC-DATE"], w["CSUTLDTC-DATE-FORMAT"], w["CSUTLDTC-RESULT"])
        if w["CSUTLDTC-RESULT-SEV-CD"] == '0000':
            pass
        elif w["CSUTLDTC-RESULT-MSG-NUM"] != '2513':
            move('Start Date - Not a valid date...', w["WS-MESSAGE"])
            move('Y', w["WS-ERR-FLG"])
            move(-1, w["SDTMML OF CORPT0AI"])
            w.perform(send_trnrpt_screen)
        move(w["WS-END-DATE"], w["CSUTLDTC-DATE"])
        move(w["WS-DATE-FORMAT"], w["CSUTLDTC-DATE-FORMAT"])
        move(SPACES, w["CSUTLDTC-RESULT"])
        w.call('CSUTLDTC', w["CSUTLDTC-DATE"], w["CSUTLDTC-DATE-FORMAT"], w["CSUTLDTC-RESULT"])
        if w["CSUTLDTC-RESULT-SEV-CD"] == '0000':
            pass
        elif w["CSUTLDTC-RESULT-MSG-NUM"] != '2513':
            move('End Date - Not a valid date...', w["WS-MESSAGE"])
            move('Y', w["WS-ERR-FLG"])
            move(-1, w["EDTMML OF CORPT0AI"])
            w.perform(send_trnrpt_screen)
        move(w["WS-START-DATE"], w["PARM-START-DATE-1"], w["PARM-START-DATE-2"])
        move(w["WS-END-DATE"], w["PARM-END-DATE-1"], w["PARM-END-DATE-2"])
        move('Custom', w["WS-REPORT-NAME"])
        if not w.on("ERR-FLG-ON"):
            w.perform(submit_job_to_intrdr)
    else:
        move('Select a report type to print report...', w["WS-MESSAGE"])
        move('Y', w["WS-ERR-FLG"])
        move(-1, w["MONTHLYL OF CORPT0AI"])
        w.perform(send_trnrpt_screen)
    # TRACE: COBOL L445-L456 (PROCESS-ENTER-KEY)
    if not w.on("ERR-FLG-ON"):
        w.perform(initialize_all_fields)
        move(w["DFHGREEN"], w["ERRMSGC OF CORPT0AO"])
        string_into(w["WS-MESSAGE"], (w["WS-REPORT-NAME"], SPACES), ' report submitted for printing ...')
        move(-1, w["MONTHLYL OF CORPT0AI"])
        w.perform(send_trnrpt_screen)


# TRACE: COBOL L462-L510 (SUBMIT-JOB-TO-INTRDR)
def submit_job_to_intrdr(w):
    # TRACE: COBOL L464-L474 (SUBMIT-JOB-TO-INTRDR)
    if w["CONFIRMI OF CORPT0AI"] == SPACES or w["CONFIRMI OF CORPT0AI"] == LOW_VALUES:
        string_into(w["WS-MESSAGE"], 'Please confirm to print the ', (w["WS-REPORT-NAME"], SPACES), ' report...')
        move('Y', w["WS-ERR-FLG"])
        move(-1, w["CONFIRML OF CORPT0AI"])
        w.perform(send_trnrpt_screen)
    # TRACE: COBOL L476-L510 (SUBMIT-JOB-TO-INTRDR)
    if not w.on("ERR-FLG-ON"):
        if w["CONFIRMI OF CORPT0AI"] == 'Y' or w["CONFIRMI OF CORPT0AI"] == 'y':
            pass
        elif w["CONFIRMI OF CORPT0AI"] == 'N' or w["CONFIRMI OF CORPT0AI"] == 'n':
            w.perform(initialize_all_fields)
            move('Y', w["WS-ERR-FLG"])
            w.perform(send_trnrpt_screen)
        else:
            string_into(w["WS-MESSAGE"], '"', (w["CONFIRMI OF CORPT0AI"], SPACES), '" is not a valid value to confirm...')
            move('Y', w["WS-ERR-FLG"])
            move(-1, w["CONFIRML OF CORPT0AI"])
            w.perform(send_trnrpt_screen)
        w.set("END-LOOP-NO")
        move(1, w["WS-IDX"])
        while not (w["WS-IDX"] > 1000 or w.on("END-LOOP-YES") or w.on("ERR-FLG-ON")):
            move(w["JOB-LINES", w["WS-IDX"]], w["JCL-RECORD"])
            if w["JCL-RECORD"] == '/*EOF' or w["JCL-RECORD"] == SPACES or w["JCL-RECORD"] == LOW_VALUES:
                w.set("END-LOOP-YES")
            w.perform(wirte_jobsub_tdq)
            add(1, w["WS-IDX"])


# TRACE: COBOL L515-L535 (WIRTE-JOBSUB-TDQ)
def wirte_jobsub_tdq(w):
    # TRACE: COBOL L517-L523 (WIRTE-JOBSUB-TDQ)
    # EXEC CICS WRITEQ
    w.exec('CORPT00C:517', w["EIBRESP"], w["EIBRESP2"], 'JOBS', w["JCL-RECORD"], w["WS-RESP-CD"], w["WS-REAS-CD"])
    # TRACE: COBOL L525-L535 (WIRTE-JOBSUB-TDQ)
    if w["WS-RESP-CD"] == 0:
        pass
    else:
        w.display('RESP:', w["WS-RESP-CD"], 'REAS:', w["WS-REAS-CD"])
        move('Y', w["WS-ERR-FLG"])
        move('Unable to Write TDQ (JOBS)...', w["WS-MESSAGE"])
        move(-1, w["MONTHLYL OF CORPT0AI"])
        w.perform(send_trnrpt_screen)


# TRACE: COBOL L540-L551 (RETURN-TO-PREV-SCREEN)
def return_to_prev_screen(w):
    # TRACE: COBOL L542-L547 (RETURN-TO-PREV-SCREEN)
    if w["CDEMO-TO-PROGRAM"] == LOW_VALUES or w["CDEMO-TO-PROGRAM"] == SPACES:
        move('COSGN00C', w["CDEMO-TO-PROGRAM"])
    move(w["WS-TRANID"], w["CDEMO-FROM-TRANID"])
    move(w["WS-PGMNAME"], w["CDEMO-FROM-PROGRAM"])
    move(ZEROS, w["CDEMO-PGM-CONTEXT"])
    # TRACE: COBOL L548-L551 (RETURN-TO-PREV-SCREEN)
    # EXEC CICS XCTL
    w.exec('CORPT00C:548', w["EIBRESP"], w["EIBRESP2"], w["CDEMO-TO-PROGRAM"], w["CARDDEMO-COMMAREA"])
    if w["LG-ACT"] == 1:
        raise GoBack


# TRACE: COBOL L556-L580 (SEND-TRNRPT-SCREEN)
def send_trnrpt_screen(w):
    # TRACE: COBOL L558-L560 (SEND-TRNRPT-SCREEN)
    w.perform(populate_header_info)
    move(w["WS-MESSAGE"], w["ERRMSGO OF CORPT0AO"])
    # TRACE: COBOL L562-L578 (SEND-TRNRPT-SCREEN)
    if w.on("SEND-ERASE-YES"):
        # EXEC CICS SEND
        w.exec('CORPT00C:563', w["EIBRESP"], w["EIBRESP2"], 'CORPT0A', 'CORPT00', w["CORPT0AO"])
        if w["LG-ACT"] == 1:
            raise GoBack
    else:
        # EXEC CICS SEND
        w.exec('CORPT00C:571', w["EIBRESP"], w["EIBRESP2"], 'CORPT0A', 'CORPT00', w["CORPT0AO"])
        if w["LG-ACT"] == 1:
            raise GoBack
    # TRACE: COBOL L580-L580 (SEND-TRNRPT-SCREEN)
    raise GoTo(return_to_cics)


# TRACE: COBOL L585-L591 (RETURN-TO-CICS)
def return_to_cics(w):
    # TRACE: COBOL L587-L591 (RETURN-TO-CICS)
    # EXEC CICS RETURN
    w.exec('CORPT00C:587', w["EIBRESP"], w["EIBRESP2"], w["WS-TRANID"], w["CARDDEMO-COMMAREA"])
    if w["LG-ACT"] == 1:
        raise GoBack


# TRACE: COBOL L596-L604 (RECEIVE-TRNRPT-SCREEN)
def receive_trnrpt_screen(w):
    # EXEC CICS RECEIVE
    w.exec('CORPT00C:598', w["EIBRESP"], w["EIBRESP2"], 'CORPT0A', 'CORPT00', w["CORPT0AI"], w["WS-RESP-CD"], w["WS-REAS-CD"])


# TRACE: COBOL L609-L628 (POPULATE-HEADER-INFO)
def populate_header_info(w):
    # TRACE: COBOL L611-L628 (POPULATE-HEADER-INFO)
    move(current_date(), w["WS-CURDATE-DATA"])
    move(w["CCDA-TITLE01"], w["TITLE01O OF CORPT0AO"])
    move(w["CCDA-TITLE02"], w["TITLE02O OF CORPT0AO"])
    move(w["WS-TRANID"], w["TRNNAMEO OF CORPT0AO"])
    move(w["WS-PGMNAME"], w["PGMNAMEO OF CORPT0AO"])
    move(w["WS-CURDATE-MONTH"], w["WS-CURDATE-MM"])
    move(w["WS-CURDATE-DAY"], w["WS-CURDATE-DD"])
    move(w["WS-CURDATE-YEAR"].part(3, 2), w["WS-CURDATE-YY"])
    move(w["WS-CURDATE-MM-DD-YY"], w["CURDATEO OF CORPT0AO"])
    move(w["WS-CURTIME-HOURS"], w["WS-CURTIME-HH"])
    move(w["WS-CURTIME-MINUTE"], w["WS-CURTIME-MM"])
    move(w["WS-CURTIME-SECOND"], w["WS-CURTIME-SS"])
    move(w["WS-CURTIME-HH-MM-SS"], w["CURTIMEO OF CORPT0AO"])


# TRACE: COBOL L633-L646 (INITIALIZE-ALL-FIELDS)
def initialize_all_fields(w):
    # TRACE: COBOL L635-L646 (INITIALIZE-ALL-FIELDS)
    move(-1, w["MONTHLYL OF CORPT0AI"])
    initialize(w["MONTHLYI OF CORPT0AI"], w["YEARLYI OF CORPT0AI"], w["CUSTOMI OF CORPT0AI"], w["SDTMMI OF CORPT0AI"],
        w["SDTDDI OF CORPT0AI"], w["SDTYYYYI OF CORPT0AI"], w["EDTMMI OF CORPT0AI"], w["EDTDDI OF CORPT0AI"],
        w["EDTYYYYI OF CORPT0AI"], w["CONFIRMI OF CORPT0AI"], w["WS-MESSAGE"])


PROGRAM = Program("CORPT00C", DATA, [
    main_para, process_enter_key, submit_job_to_intrdr, wirte_jobsub_tdq, return_to_prev_screen, send_trnrpt_screen,
    return_to_cics, receive_trnrpt_screen, populate_header_info, initialize_all_fields], using=('DFHCOMMAREA',))


def run(files: dict) -> dict:
    return play(PROGRAM, files)
