"""Python translation of COBIL00C: Bill Payment - Pay account balance in full and a.

Written by rule by runner/cobol2py.py, not by hand and not by an AI: one function per paragraph, one statement per
statement. translations/_machine.py holds what the statements do. The commands to CICS, DB2, IMS and MQ go to
LegacyGuard's stand-in for them (runner/region.py), the same one the original runs on."""
from translations._machine import (
    add, current_date, GoBack, HIGH_VALUES, initialize, LOW_VALUES, move, Num, play, Program, SPACES, store, string_into, ZEROS)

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
    05 WS-PGMNAME PIC X(08) VALUE 'COBIL00C'
    05 WS-TRANID PIC X(04) VALUE 'CB00'
    05 WS-MESSAGE PIC X(80) VALUE SPACES
    05 WS-TRANSACT-FILE PIC X(08) VALUE 'TRANSACT'
    05 WS-ACCTDAT-FILE PIC X(08) VALUE 'ACCTDAT '
    05 WS-CXACAIX-FILE PIC X(08) VALUE 'CXACAIX '
    05 WS-ERR-FLG PIC X(01) VALUE 'N'
        88 ERR-FLG-ON VALUE 'Y'
        88 ERR-FLG-OFF VALUE 'N'
    05 WS-RESP-CD PIC S9(09) COMP VALUE ZEROS
    05 WS-REAS-CD PIC S9(09) COMP VALUE ZEROS
    05 WS-USR-MODIFIED PIC X(01) VALUE 'N'
        88 USR-MODIFIED-YES VALUE 'Y'
        88 USR-MODIFIED-NO VALUE 'N'
    05 WS-CONF-PAY-FLG PIC X(01) VALUE 'N'
        88 CONF-PAY-YES VALUE 'Y'
        88 CONF-PAY-NO VALUE 'N'
    05 WS-TRAN-AMT PIC +99999999.99
    05 WS-CURR-BAL PIC +9999999999.99
    05 WS-TRAN-ID-NUM PIC 9(16) VALUE ZEROS
    05 WS-TRAN-DATE PIC X(08) VALUE '00/00/00'
    05 WS-ABS-TIME PIC S9(15) COMP-3 VALUE 0
    05 WS-CUR-DATE-X10 PIC X(10) VALUE SPACES
    05 WS-CUR-TIME-X08 PIC X(08) VALUE SPACES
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
    05 CDEMO-CB00-INFO
    10 CDEMO-CB00-TRNID-FIRST PIC X(16)
    10 CDEMO-CB00-TRNID-LAST PIC X(16)
    10 CDEMO-CB00-PAGE-NUM PIC 9(08)
    10 CDEMO-CB00-NEXT-PAGE-FLG PIC X(01) VALUE 'N'
        88 NEXT-PAGE-YES VALUE 'Y'
        88 NEXT-PAGE-NO VALUE 'N'
    10 CDEMO-CB00-TRN-SEL-FLG PIC X(01)
    10 CDEMO-CB00-TRN-SELECTED PIC X(16)
01 COBIL0AI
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
    02 ACTIDINL COMP PIC S9(4)
    02 ACTIDINF PIC X
    02 FILLER REDEFINES ACTIDINF
    03 ACTIDINA PIC X
    02 FILLER PIC X(4)
    02 ACTIDINI PIC X(11)
    02 CURBALL COMP PIC S9(4)
    02 CURBALF PIC X
    02 FILLER REDEFINES CURBALF
    03 CURBALA PIC X
    02 FILLER PIC X(4)
    02 CURBALI PIC X(14)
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
01 COBIL0AO REDEFINES COBIL0AI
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
    02 ACTIDINC PIC X
    02 ACTIDINP PIC X
    02 ACTIDINH PIC X
    02 ACTIDINV PIC X
    02 ACTIDINO PIC X(11)
    02 FILLER PIC X(3)
    02 CURBALC PIC X
    02 CURBALP PIC X
    02 CURBALH PIC X
    02 CURBALV PIC X
    02 CURBALO PIC X(14)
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
01 CARD-XREF-RECORD
    05 XREF-CARD-NUM PIC X(16)
    05 XREF-CUST-ID PIC 9(09)
    05 XREF-ACCT-ID PIC 9(11)
    05 FILLER PIC X(14)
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


# TRACE: COBOL L99-L149 (MAIN-PARA)
def main_para(w):
    # TRACE: COBOL L101-L105 (MAIN-PARA)
    w.set("ERR-FLG-OFF")
    w.set("USR-MODIFIED-NO")
    move(SPACES, w["WS-MESSAGE"], w["ERRMSGO OF COBIL0AO"])
    # TRACE: COBOL L107-L144 (MAIN-PARA)
    if w["EIBCALEN"] == 0:
        move('COSGN00C', w["CDEMO-TO-PROGRAM"])
        w.perform(return_to_prev_screen)
    else:
        move(w["DFHCOMMAREA"].part(1, w["EIBCALEN"]), w["CARDDEMO-COMMAREA"])
        if not w.on("CDEMO-PGM-REENTER"):
            w.set("CDEMO-PGM-REENTER")
            move(LOW_VALUES, w["COBIL0AO"])
            move(-1, w["ACTIDINL OF COBIL0AI"])
            if w["CDEMO-CB00-TRN-SELECTED"] != SPACES and w["CDEMO-CB00-TRN-SELECTED"] != LOW_VALUES:
                move(w["CDEMO-CB00-TRN-SELECTED"], w["ACTIDINI OF COBIL0AI"])
                w.perform(process_enter_key)
            w.perform(send_billpay_screen)
        else:
            w.perform(receive_billpay_screen)
            if w["EIBAID"] == w["DFHENTER"]:
                w.perform(process_enter_key)
            elif w["EIBAID"] == w["DFHPF3"]:
                if w["CDEMO-FROM-PROGRAM"] == SPACES or w["CDEMO-FROM-PROGRAM"] == LOW_VALUES:
                    move('COMEN01C', w["CDEMO-TO-PROGRAM"])
                else:
                    move(w["CDEMO-FROM-PROGRAM"], w["CDEMO-TO-PROGRAM"])
                w.perform(return_to_prev_screen)
            elif w["EIBAID"] == w["DFHPF4"]:
                w.perform(clear_current_screen)
            else:
                move('Y', w["WS-ERR-FLG"])
                move(w["CCDA-MSG-INVALID-KEY"], w["WS-MESSAGE"])
                w.perform(send_billpay_screen)
    # TRACE: COBOL L146-L149 (MAIN-PARA)
    # EXEC CICS RETURN
    w.exec('COBIL00C:146', w["EIBRESP"], w["EIBRESP2"], w["WS-TRANID"], w["CARDDEMO-COMMAREA"])
    if w["LG-ACT"] == 1:
        raise GoBack


# TRACE: COBOL L154-L244 (PROCESS-ENTER-KEY)
def process_enter_key(w):
    # TRACE: COBOL L156-L156 (PROCESS-ENTER-KEY)
    w.set("CONF-PAY-NO")
    # TRACE: COBOL L158-L167 (PROCESS-ENTER-KEY)
    if w["ACTIDINI OF COBIL0AI"] == SPACES or w["ACTIDINI OF COBIL0AI"] == LOW_VALUES:
        move('Y', w["WS-ERR-FLG"])
        move('Acct ID can NOT be empty...', w["WS-MESSAGE"])
        move(-1, w["ACTIDINL OF COBIL0AI"])
        w.perform(send_billpay_screen)
    else:
        pass
    # TRACE: COBOL L169-L195 (PROCESS-ENTER-KEY)
    if not w.on("ERR-FLG-ON"):
        move(w["ACTIDINI OF COBIL0AI"], w["ACCT-ID"], w["XREF-ACCT-ID"])
        if w["CONFIRMI OF COBIL0AI"] == 'Y' or w["CONFIRMI OF COBIL0AI"] == 'y':
            w.set("CONF-PAY-YES")
            w.perform(read_acctdat_file)
        elif w["CONFIRMI OF COBIL0AI"] == 'N' or w["CONFIRMI OF COBIL0AI"] == 'n':
            w.perform(clear_current_screen)
            move('Y', w["WS-ERR-FLG"])
        elif w["CONFIRMI OF COBIL0AI"] == SPACES or w["CONFIRMI OF COBIL0AI"] == LOW_VALUES:
            w.perform(read_acctdat_file)
        else:
            move('Y', w["WS-ERR-FLG"])
            move('Invalid value. Valid values are (Y/N)...', w["WS-MESSAGE"])
            move(-1, w["CONFIRML OF COBIL0AI"])
            w.perform(send_billpay_screen)
        move(w["ACCT-CURR-BAL"], w["WS-CURR-BAL"])
        move(w["WS-CURR-BAL"], w["CURBALI OF COBIL0AI"])
    # TRACE: COBOL L197-L206 (PROCESS-ENTER-KEY)
    if not w.on("ERR-FLG-ON"):
        if w["ACCT-CURR-BAL"] <= ZEROS and w["ACTIDINI OF COBIL0AI"] != SPACES and w["ACTIDINI OF COBIL0AI"] != LOW_VALUES:
            move('Y', w["WS-ERR-FLG"])
            move('You have nothing to pay...', w["WS-MESSAGE"])
            move(-1, w["ACTIDINL OF COBIL0AI"])
            w.perform(send_billpay_screen)
    # TRACE: COBOL L208-L244 (PROCESS-ENTER-KEY)
    if not w.on("ERR-FLG-ON"):
        if w.on("CONF-PAY-YES"):
            w.perform(read_cxacaix_file)
            move(HIGH_VALUES, w["TRAN-ID"])
            w.perform(startbr_transact_file)
            w.perform(readprev_transact_file)
            w.perform(endbr_transact_file)
            move(w["TRAN-ID"], w["WS-TRAN-ID-NUM"])
            add(1, w["WS-TRAN-ID-NUM"])
            initialize(w["TRAN-RECORD"])
            move(w["WS-TRAN-ID-NUM"], w["TRAN-ID"])
            move('02', w["TRAN-TYPE-CD"])
            move(2, w["TRAN-CAT-CD"])
            move('POS TERM', w["TRAN-SOURCE"])
            move('BILL PAYMENT - ONLINE', w["TRAN-DESC"])
            move(w["ACCT-CURR-BAL"], w["TRAN-AMT"])
            move(w["XREF-CARD-NUM"], w["TRAN-CARD-NUM"])
            move(999999999, w["TRAN-MERCHANT-ID"])
            move('BILL PAYMENT', w["TRAN-MERCHANT-NAME"])
            move('N/A', w["TRAN-MERCHANT-CITY"])
            move('N/A', w["TRAN-MERCHANT-ZIP"])
            w.perform(get_current_timestamp)
            move(w["WS-TIMESTAMP"], w["TRAN-ORIG-TS"], w["TRAN-PROC-TS"])
            w.perform(write_transact_file)
            store(w["ACCT-CURR-BAL"] - w["TRAN-AMT"], w["ACCT-CURR-BAL"])
            w.perform(update_acctdat_file)
        else:
            move('Confirm to make a bill payment...', w["WS-MESSAGE"])
            move(-1, w["CONFIRML OF COBIL0AI"])
        w.perform(send_billpay_screen)


# TRACE: COBOL L249-L267 (GET-CURRENT-TIMESTAMP)
def get_current_timestamp(w):
    # TRACE: COBOL L251-L253 (GET-CURRENT-TIMESTAMP)
    # EXEC CICS ASKTIME
    w.exec('COBIL00C:251', w["EIBRESP"], w["EIBRESP2"], w["WS-ABS-TIME"])
    if w["LG-ACT"] == 1:
        raise GoBack
    # TRACE: COBOL L255-L261 (GET-CURRENT-TIMESTAMP)
    # EXEC CICS FORMATTIME
    w.exec('COBIL00C:255', w["EIBRESP"], w["EIBRESP2"], w["WS-ABS-TIME"], w["WS-CUR-DATE-X10"], '-', w["WS-CUR-TIME-X08"], ':')
    if w["LG-ACT"] == 1:
        raise GoBack
    # TRACE: COBOL L263-L266 (GET-CURRENT-TIMESTAMP)
    initialize(w["WS-TIMESTAMP"])
    move(w["WS-CUR-DATE-X10"], w["WS-TIMESTAMP"].part(Num('01'), 10))
    move(w["WS-CUR-TIME-X08"], w["WS-TIMESTAMP"].part(12, Num('08')))
    move(ZEROS, w["WS-TIMESTAMP-TM-MS6"])


# TRACE: COBOL L273-L284 (RETURN-TO-PREV-SCREEN)
def return_to_prev_screen(w):
    # TRACE: COBOL L275-L280 (RETURN-TO-PREV-SCREEN)
    if w["CDEMO-TO-PROGRAM"] == LOW_VALUES or w["CDEMO-TO-PROGRAM"] == SPACES:
        move('COSGN00C', w["CDEMO-TO-PROGRAM"])
    move(w["WS-TRANID"], w["CDEMO-FROM-TRANID"])
    move(w["WS-PGMNAME"], w["CDEMO-FROM-PROGRAM"])
    move(ZEROS, w["CDEMO-PGM-CONTEXT"])
    # TRACE: COBOL L281-L284 (RETURN-TO-PREV-SCREEN)
    # EXEC CICS XCTL
    w.exec('COBIL00C:281', w["EIBRESP"], w["EIBRESP2"], w["CDEMO-TO-PROGRAM"], w["CARDDEMO-COMMAREA"])
    if w["LG-ACT"] == 1:
        raise GoBack


# TRACE: COBOL L289-L301 (SEND-BILLPAY-SCREEN)
def send_billpay_screen(w):
    # TRACE: COBOL L291-L293 (SEND-BILLPAY-SCREEN)
    w.perform(populate_header_info)
    move(w["WS-MESSAGE"], w["ERRMSGO OF COBIL0AO"])
    # TRACE: COBOL L295-L301 (SEND-BILLPAY-SCREEN)
    # EXEC CICS SEND
    w.exec('COBIL00C:295', w["EIBRESP"], w["EIBRESP2"], 'COBIL0A', 'COBIL00', w["COBIL0AO"])
    if w["LG-ACT"] == 1:
        raise GoBack


# TRACE: COBOL L306-L314 (RECEIVE-BILLPAY-SCREEN)
def receive_billpay_screen(w):
    # EXEC CICS RECEIVE
    w.exec('COBIL00C:308', w["EIBRESP"], w["EIBRESP2"], 'COBIL0A', 'COBIL00', w["COBIL0AI"], w["WS-RESP-CD"], w["WS-REAS-CD"])


# TRACE: COBOL L319-L338 (POPULATE-HEADER-INFO)
def populate_header_info(w):
    # TRACE: COBOL L321-L338 (POPULATE-HEADER-INFO)
    move(current_date(), w["WS-CURDATE-DATA"])
    move(w["CCDA-TITLE01"], w["TITLE01O OF COBIL0AO"])
    move(w["CCDA-TITLE02"], w["TITLE02O OF COBIL0AO"])
    move(w["WS-TRANID"], w["TRNNAMEO OF COBIL0AO"])
    move(w["WS-PGMNAME"], w["PGMNAMEO OF COBIL0AO"])
    move(w["WS-CURDATE-MONTH"], w["WS-CURDATE-MM"])
    move(w["WS-CURDATE-DAY"], w["WS-CURDATE-DD"])
    move(w["WS-CURDATE-YEAR"].part(3, 2), w["WS-CURDATE-YY"])
    move(w["WS-CURDATE-MM-DD-YY"], w["CURDATEO OF COBIL0AO"])
    move(w["WS-CURTIME-HOURS"], w["WS-CURTIME-HH"])
    move(w["WS-CURTIME-MINUTE"], w["WS-CURTIME-MM"])
    move(w["WS-CURTIME-SECOND"], w["WS-CURTIME-SS"])
    move(w["WS-CURTIME-HH-MM-SS"], w["CURTIMEO OF COBIL0AO"])


# TRACE: COBOL L343-L372 (READ-ACCTDAT-FILE)
def read_acctdat_file(w):
    # TRACE: COBOL L345-L354 (READ-ACCTDAT-FILE)
    # EXEC CICS READ
    w.exec('COBIL00C:345', w["EIBRESP"], w["EIBRESP2"], w["WS-ACCTDAT-FILE"], w["ACCOUNT-RECORD"], w["ACCT-ID"],
        w["WS-RESP-CD"], w["WS-REAS-CD"])
    # TRACE: COBOL L356-L372 (READ-ACCTDAT-FILE)
    if w["WS-RESP-CD"] == 0:
        pass
    elif w["WS-RESP-CD"] == 13:
        move('Y', w["WS-ERR-FLG"])
        move('Account ID NOT found...', w["WS-MESSAGE"])
        move(-1, w["ACTIDINL OF COBIL0AI"])
        w.perform(send_billpay_screen)
    else:
        w.display('RESP:', w["WS-RESP-CD"], 'REAS:', w["WS-REAS-CD"])
        move('Y', w["WS-ERR-FLG"])
        move('Unable to lookup Account...', w["WS-MESSAGE"])
        move(-1, w["ACTIDINL OF COBIL0AI"])
        w.perform(send_billpay_screen)


# TRACE: COBOL L377-L403 (UPDATE-ACCTDAT-FILE)
def update_acctdat_file(w):
    # TRACE: COBOL L379-L385 (UPDATE-ACCTDAT-FILE)
    # EXEC CICS REWRITE
    w.exec('COBIL00C:379', w["EIBRESP"], w["EIBRESP2"], w["WS-ACCTDAT-FILE"], w["ACCOUNT-RECORD"], w["WS-RESP-CD"],
        w["WS-REAS-CD"])
    # TRACE: COBOL L387-L403 (UPDATE-ACCTDAT-FILE)
    if w["WS-RESP-CD"] == 0:
        pass
    elif w["WS-RESP-CD"] == 13:
        move('Y', w["WS-ERR-FLG"])
        move('Account ID NOT found...', w["WS-MESSAGE"])
        move(-1, w["ACTIDINL OF COBIL0AI"])
        w.perform(send_billpay_screen)
    else:
        w.display('RESP:', w["WS-RESP-CD"], 'REAS:', w["WS-REAS-CD"])
        move('Y', w["WS-ERR-FLG"])
        move('Unable to Update Account...', w["WS-MESSAGE"])
        move(-1, w["ACTIDINL OF COBIL0AI"])
        w.perform(send_billpay_screen)


# TRACE: COBOL L408-L436 (READ-CXACAIX-FILE)
def read_cxacaix_file(w):
    # TRACE: COBOL L410-L418 (READ-CXACAIX-FILE)
    # EXEC CICS READ
    w.exec('COBIL00C:410', w["EIBRESP"], w["EIBRESP2"], w["WS-CXACAIX-FILE"], w["CARD-XREF-RECORD"], w["XREF-ACCT-ID"],
        w["WS-RESP-CD"], w["WS-REAS-CD"])
    # TRACE: COBOL L420-L436 (READ-CXACAIX-FILE)
    if w["WS-RESP-CD"] == 0:
        pass
    elif w["WS-RESP-CD"] == 13:
        move('Y', w["WS-ERR-FLG"])
        move('Account ID NOT found...', w["WS-MESSAGE"])
        move(-1, w["ACTIDINL OF COBIL0AI"])
        w.perform(send_billpay_screen)
    else:
        w.display('RESP:', w["WS-RESP-CD"], 'REAS:', w["WS-REAS-CD"])
        move('Y', w["WS-ERR-FLG"])
        move('Unable to lookup XREF AIX file...', w["WS-MESSAGE"])
        move(-1, w["ACTIDINL OF COBIL0AI"])
        w.perform(send_billpay_screen)


# TRACE: COBOL L441-L467 (STARTBR-TRANSACT-FILE)
def startbr_transact_file(w):
    # TRACE: COBOL L443-L449 (STARTBR-TRANSACT-FILE)
    # EXEC CICS STARTBR
    w.exec('COBIL00C:443', w["EIBRESP"], w["EIBRESP2"], w["WS-TRANSACT-FILE"], w["TRAN-ID"], w["WS-RESP-CD"], w["WS-REAS-CD"])
    # TRACE: COBOL L451-L467 (STARTBR-TRANSACT-FILE)
    if w["WS-RESP-CD"] == 0:
        pass
    elif w["WS-RESP-CD"] == 13:
        move('Y', w["WS-ERR-FLG"])
        move('Transaction ID NOT found...', w["WS-MESSAGE"])
        move(-1, w["ACTIDINL OF COBIL0AI"])
        w.perform(send_billpay_screen)
    else:
        w.display('RESP:', w["WS-RESP-CD"], 'REAS:', w["WS-REAS-CD"])
        move('Y', w["WS-ERR-FLG"])
        move('Unable to lookup Transaction...', w["WS-MESSAGE"])
        move(-1, w["ACTIDINL OF COBIL0AI"])
        w.perform(send_billpay_screen)


# TRACE: COBOL L472-L496 (READPREV-TRANSACT-FILE)
def readprev_transact_file(w):
    # TRACE: COBOL L474-L482 (READPREV-TRANSACT-FILE)
    # EXEC CICS READPREV
    w.exec('COBIL00C:474', w["EIBRESP"], w["EIBRESP2"], w["WS-TRANSACT-FILE"], w["TRAN-RECORD"], w["TRAN-ID"], w["WS-RESP-CD"],
        w["WS-REAS-CD"])
    # TRACE: COBOL L484-L496 (READPREV-TRANSACT-FILE)
    if w["WS-RESP-CD"] == 0:
        pass
    elif w["WS-RESP-CD"] == 20:
        move(ZEROS, w["TRAN-ID"])
    else:
        w.display('RESP:', w["WS-RESP-CD"], 'REAS:', w["WS-REAS-CD"])
        move('Y', w["WS-ERR-FLG"])
        move('Unable to lookup Transaction...', w["WS-MESSAGE"])
        move(-1, w["ACTIDINL OF COBIL0AI"])
        w.perform(send_billpay_screen)


# TRACE: COBOL L501-L505 (ENDBR-TRANSACT-FILE)
def endbr_transact_file(w):
    # TRACE: COBOL L503-L505 (ENDBR-TRANSACT-FILE)
    # EXEC CICS ENDBR
    w.exec('COBIL00C:503', w["EIBRESP"], w["EIBRESP2"], w["WS-TRANSACT-FILE"])
    if w["LG-ACT"] == 1:
        raise GoBack


# TRACE: COBOL L510-L547 (WRITE-TRANSACT-FILE)
def write_transact_file(w):
    # TRACE: COBOL L512-L520 (WRITE-TRANSACT-FILE)
    # EXEC CICS WRITE
    w.exec('COBIL00C:512', w["EIBRESP"], w["EIBRESP2"], w["WS-TRANSACT-FILE"], w["TRAN-RECORD"], w["TRAN-ID"], w["WS-RESP-CD"],
        w["WS-REAS-CD"])
    # TRACE: COBOL L522-L547 (WRITE-TRANSACT-FILE)
    if w["WS-RESP-CD"] == 0:
        w.perform(initialize_all_fields)
        move(SPACES, w["WS-MESSAGE"])
        move(w["DFHGREEN"], w["ERRMSGC OF COBIL0AO"])
        string_into(w["WS-MESSAGE"], 'Payment successful. ', ' Your Transaction ID is ', (w["TRAN-ID"], SPACES), '.')
        w.perform(send_billpay_screen)
    elif w["WS-RESP-CD"] == 15 or w["WS-RESP-CD"] == 14:
        move('Y', w["WS-ERR-FLG"])
        move('Tran ID already exist...', w["WS-MESSAGE"])
        move(-1, w["ACTIDINL OF COBIL0AI"])
        w.perform(send_billpay_screen)
    else:
        w.display('RESP:', w["WS-RESP-CD"], 'REAS:', w["WS-REAS-CD"])
        move('Y', w["WS-ERR-FLG"])
        move('Unable to Add Bill pay Transaction...', w["WS-MESSAGE"])
        move(-1, w["ACTIDINL OF COBIL0AI"])
        w.perform(send_billpay_screen)


# TRACE: COBOL L552-L555 (CLEAR-CURRENT-SCREEN)
def clear_current_screen(w):
    # TRACE: COBOL L554-L555 (CLEAR-CURRENT-SCREEN)
    w.perform(initialize_all_fields)
    w.perform(send_billpay_screen)


# TRACE: COBOL L560-L566 (INITIALIZE-ALL-FIELDS)
def initialize_all_fields(w):
    # TRACE: COBOL L562-L566 (INITIALIZE-ALL-FIELDS)
    move(-1, w["ACTIDINL OF COBIL0AI"])
    move(SPACES, w["ACTIDINI OF COBIL0AI"], w["CURBALI OF COBIL0AI"], w["CONFIRMI OF COBIL0AI"], w["WS-MESSAGE"])


PROGRAM = Program("COBIL00C", DATA, [
    main_para, process_enter_key, get_current_timestamp, return_to_prev_screen, send_billpay_screen, receive_billpay_screen,
    populate_header_info, read_acctdat_file, update_acctdat_file, read_cxacaix_file, startbr_transact_file,
    readprev_transact_file, endbr_transact_file, write_transact_file, clear_current_screen, initialize_all_fields], using=('DFHCOMMAREA',))


def run(files: dict) -> dict:
    return play(PROGRAM, files)
