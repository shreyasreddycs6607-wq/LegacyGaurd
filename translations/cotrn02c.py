"""Python translation of COTRN02C: Add a new Transaction to TRANSACT file.

Written by rule by runner/cobol2py.py, not by hand and not by an AI: one function per paragraph, one statement per
statement. translations/_machine.py holds what the statements do. The commands to CICS, DB2, IMS and MQ go to
LegacyGuard's stand-in for them (runner/region.py), the same one the original runs on."""
from translations._machine import (
    add, current_date, GoBack, HIGH_VALUES, initialize, LOW_VALUES, move, numval, numval_c, play, Program, SPACES, store,
    string_into, ZEROS)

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
    05 WS-PGMNAME PIC X(08) VALUE 'COTRN02C'
    05 WS-TRANID PIC X(04) VALUE 'CT02'
    05 WS-MESSAGE PIC X(80) VALUE SPACES
    05 WS-TRANSACT-FILE PIC X(08) VALUE 'TRANSACT'
    05 WS-ACCTDAT-FILE PIC X(08) VALUE 'ACCTDAT '
    05 WS-CCXREF-FILE PIC X(08) VALUE 'CCXREF  '
    05 WS-CXACAIX-FILE PIC X(08) VALUE 'CXACAIX '
    05 WS-ERR-FLG PIC X(01) VALUE 'N'
        88 ERR-FLG-ON VALUE 'Y'
        88 ERR-FLG-OFF VALUE 'N'
    05 WS-RESP-CD PIC S9(09) COMP VALUE ZEROS
    05 WS-REAS-CD PIC S9(09) COMP VALUE ZEROS
    05 WS-USR-MODIFIED PIC X(01) VALUE 'N'
        88 USR-MODIFIED-YES VALUE 'Y'
        88 USR-MODIFIED-NO VALUE 'N'
    05 WS-TRAN-AMT PIC +99999999.99
    05 WS-TRAN-DATE PIC X(08) VALUE '00/00/00'
    05 WS-ACCT-ID-N PIC 9(11) VALUE 0
    05 WS-CARD-NUM-N PIC 9(16) VALUE 0
    05 WS-TRAN-ID-N PIC 9(16) VALUE ZEROS
    05 WS-TRAN-AMT-N PIC S9(9)V99 VALUE ZERO
    05 WS-TRAN-AMT-E PIC +99999999.99 VALUE ZEROS
    05 WS-DATE-FORMAT PIC X(10) VALUE 'YYYY-MM-DD'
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
    05 CDEMO-CT02-INFO
    10 CDEMO-CT02-TRNID-FIRST PIC X(16)
    10 CDEMO-CT02-TRNID-LAST PIC X(16)
    10 CDEMO-CT02-PAGE-NUM PIC 9(08)
    10 CDEMO-CT02-NEXT-PAGE-FLG PIC X(01) VALUE 'N'
        88 NEXT-PAGE-YES VALUE 'Y'
        88 NEXT-PAGE-NO VALUE 'N'
    10 CDEMO-CT02-TRN-SEL-FLG PIC X(01)
    10 CDEMO-CT02-TRN-SELECTED PIC X(16)
01 COTRN2AI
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
    02 CARDNINL COMP PIC S9(4)
    02 CARDNINF PIC X
    02 FILLER REDEFINES CARDNINF
    03 CARDNINA PIC X
    02 FILLER PIC X(4)
    02 CARDNINI PIC X(16)
    02 TTYPCDL COMP PIC S9(4)
    02 TTYPCDF PIC X
    02 FILLER REDEFINES TTYPCDF
    03 TTYPCDA PIC X
    02 FILLER PIC X(4)
    02 TTYPCDI PIC X(2)
    02 TCATCDL COMP PIC S9(4)
    02 TCATCDF PIC X
    02 FILLER REDEFINES TCATCDF
    03 TCATCDA PIC X
    02 FILLER PIC X(4)
    02 TCATCDI PIC X(4)
    02 TRNSRCL COMP PIC S9(4)
    02 TRNSRCF PIC X
    02 FILLER REDEFINES TRNSRCF
    03 TRNSRCA PIC X
    02 FILLER PIC X(4)
    02 TRNSRCI PIC X(10)
    02 TDESCL COMP PIC S9(4)
    02 TDESCF PIC X
    02 FILLER REDEFINES TDESCF
    03 TDESCA PIC X
    02 FILLER PIC X(4)
    02 TDESCI PIC X(60)
    02 TRNAMTL COMP PIC S9(4)
    02 TRNAMTF PIC X
    02 FILLER REDEFINES TRNAMTF
    03 TRNAMTA PIC X
    02 FILLER PIC X(4)
    02 TRNAMTI PIC X(12)
    02 TORIGDTL COMP PIC S9(4)
    02 TORIGDTF PIC X
    02 FILLER REDEFINES TORIGDTF
    03 TORIGDTA PIC X
    02 FILLER PIC X(4)
    02 TORIGDTI PIC X(10)
    02 TPROCDTL COMP PIC S9(4)
    02 TPROCDTF PIC X
    02 FILLER REDEFINES TPROCDTF
    03 TPROCDTA PIC X
    02 FILLER PIC X(4)
    02 TPROCDTI PIC X(10)
    02 MIDL COMP PIC S9(4)
    02 MIDF PIC X
    02 FILLER REDEFINES MIDF
    03 MIDA PIC X
    02 FILLER PIC X(4)
    02 MIDI PIC X(9)
    02 MNAMEL COMP PIC S9(4)
    02 MNAMEF PIC X
    02 FILLER REDEFINES MNAMEF
    03 MNAMEA PIC X
    02 FILLER PIC X(4)
    02 MNAMEI PIC X(30)
    02 MCITYL COMP PIC S9(4)
    02 MCITYF PIC X
    02 FILLER REDEFINES MCITYF
    03 MCITYA PIC X
    02 FILLER PIC X(4)
    02 MCITYI PIC X(25)
    02 MZIPL COMP PIC S9(4)
    02 MZIPF PIC X
    02 FILLER REDEFINES MZIPF
    03 MZIPA PIC X
    02 FILLER PIC X(4)
    02 MZIPI PIC X(10)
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
01 COTRN2AO REDEFINES COTRN2AI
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
    02 CARDNINC PIC X
    02 CARDNINP PIC X
    02 CARDNINH PIC X
    02 CARDNINV PIC X
    02 CARDNINO PIC X(16)
    02 FILLER PIC X(3)
    02 TTYPCDC PIC X
    02 TTYPCDP PIC X
    02 TTYPCDH PIC X
    02 TTYPCDV PIC X
    02 TTYPCDO PIC X(2)
    02 FILLER PIC X(3)
    02 TCATCDC PIC X
    02 TCATCDP PIC X
    02 TCATCDH PIC X
    02 TCATCDV PIC X
    02 TCATCDO PIC X(4)
    02 FILLER PIC X(3)
    02 TRNSRCC PIC X
    02 TRNSRCP PIC X
    02 TRNSRCH PIC X
    02 TRNSRCV PIC X
    02 TRNSRCO PIC X(10)
    02 FILLER PIC X(3)
    02 TDESCC PIC X
    02 TDESCP PIC X
    02 TDESCH PIC X
    02 TDESCV PIC X
    02 TDESCO PIC X(60)
    02 FILLER PIC X(3)
    02 TRNAMTC PIC X
    02 TRNAMTP PIC X
    02 TRNAMTH PIC X
    02 TRNAMTV PIC X
    02 TRNAMTO PIC X(12)
    02 FILLER PIC X(3)
    02 TORIGDTC PIC X
    02 TORIGDTP PIC X
    02 TORIGDTH PIC X
    02 TORIGDTV PIC X
    02 TORIGDTO PIC X(10)
    02 FILLER PIC X(3)
    02 TPROCDTC PIC X
    02 TPROCDTP PIC X
    02 TPROCDTH PIC X
    02 TPROCDTV PIC X
    02 TPROCDTO PIC X(10)
    02 FILLER PIC X(3)
    02 MIDC PIC X
    02 MIDP PIC X
    02 MIDH PIC X
    02 MIDV PIC X
    02 MIDO PIC X(9)
    02 FILLER PIC X(3)
    02 MNAMEC PIC X
    02 MNAMEP PIC X
    02 MNAMEH PIC X
    02 MNAMEV PIC X
    02 MNAMEO PIC X(30)
    02 FILLER PIC X(3)
    02 MCITYC PIC X
    02 MCITYP PIC X
    02 MCITYH PIC X
    02 MCITYV PIC X
    02 MCITYO PIC X(25)
    02 FILLER PIC X(3)
    02 MZIPC PIC X
    02 MZIPP PIC X
    02 MZIPH PIC X
    02 MZIPV PIC X
    02 MZIPO PIC X(10)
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


# TRACE: COBOL L107-L159 (MAIN-PARA)
def main_para(w):
    # TRACE: COBOL L109-L113 (MAIN-PARA)
    w.set("ERR-FLG-OFF")
    w.set("USR-MODIFIED-NO")
    move(SPACES, w["WS-MESSAGE"], w["ERRMSGO OF COTRN2AO"])
    # TRACE: COBOL L115-L154 (MAIN-PARA)
    if w["EIBCALEN"] == 0:
        move('COSGN00C', w["CDEMO-TO-PROGRAM"])
        w.perform(return_to_prev_screen)
    else:
        move(w["DFHCOMMAREA"].part(1, w["EIBCALEN"]), w["CARDDEMO-COMMAREA"])
        if not w.on("CDEMO-PGM-REENTER"):
            w.set("CDEMO-PGM-REENTER")
            move(LOW_VALUES, w["COTRN2AO"])
            move(-1, w["ACTIDINL OF COTRN2AI"])
            if w["CDEMO-CT02-TRN-SELECTED"] != SPACES and w["CDEMO-CT02-TRN-SELECTED"] != LOW_VALUES:
                move(w["CDEMO-CT02-TRN-SELECTED"], w["CARDNINI OF COTRN2AI"])
                w.perform(process_enter_key)
            w.perform(send_trnadd_screen)
        else:
            w.perform(receive_trnadd_screen)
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
            elif w["EIBAID"] == w["DFHPF5"]:
                w.perform(copy_last_tran_data)
            else:
                move('Y', w["WS-ERR-FLG"])
                move(w["CCDA-MSG-INVALID-KEY"], w["WS-MESSAGE"])
                w.perform(send_trnadd_screen)
    # TRACE: COBOL L156-L159 (MAIN-PARA)
    # EXEC CICS RETURN
    w.exec('COTRN02C:156', w["EIBRESP"], w["EIBRESP2"], w["WS-TRANID"], w["CARDDEMO-COMMAREA"])
    if w["LG-ACT"] == 1:
        raise GoBack


# TRACE: COBOL L164-L188 (PROCESS-ENTER-KEY)
def process_enter_key(w):
    # TRACE: COBOL L166-L167 (PROCESS-ENTER-KEY)
    w.perform(validate_input_key_fields)
    w.perform(validate_input_data_fields)
    # TRACE: COBOL L169-L188 (PROCESS-ENTER-KEY)
    if w["CONFIRMI OF COTRN2AI"] == 'Y' or w["CONFIRMI OF COTRN2AI"] == 'y':
        w.perform(add_transaction)
    elif (w["CONFIRMI OF COTRN2AI"] == 'N' or w["CONFIRMI OF COTRN2AI"] == 'n' or w["CONFIRMI OF COTRN2AI"] == SPACES
            or w["CONFIRMI OF COTRN2AI"] == LOW_VALUES):
        move('Y', w["WS-ERR-FLG"])
        move('Confirm to add this transaction...', w["WS-MESSAGE"])
        move(-1, w["CONFIRML OF COTRN2AI"])
        w.perform(send_trnadd_screen)
    else:
        move('Y', w["WS-ERR-FLG"])
        move('Invalid value. Valid values are (Y/N)...', w["WS-MESSAGE"])
        move(-1, w["CONFIRML OF COTRN2AI"])
        w.perform(send_trnadd_screen)


# TRACE: COBOL L193-L230 (VALIDATE-INPUT-KEY-FIELDS)
def validate_input_key_fields(w):
    if w["ACTIDINI OF COTRN2AI"] != SPACES and w["ACTIDINI OF COTRN2AI"] != LOW_VALUES:
        if not w["ACTIDINI OF COTRN2AI"].is_numeric():
            move('Y', w["WS-ERR-FLG"])
            move('Account ID must be Numeric...', w["WS-MESSAGE"])
            move(-1, w["ACTIDINL OF COTRN2AI"])
            w.perform(send_trnadd_screen)
        store(numval(w["ACTIDINI OF COTRN2AI"]), w["WS-ACCT-ID-N"])
        move(w["WS-ACCT-ID-N"], w["XREF-ACCT-ID"], w["ACTIDINI OF COTRN2AI"])
        w.perform(read_cxacaix_file)
        move(w["XREF-CARD-NUM"], w["CARDNINI OF COTRN2AI"])
    elif w["CARDNINI OF COTRN2AI"] != SPACES and w["CARDNINI OF COTRN2AI"] != LOW_VALUES:
        if not w["CARDNINI OF COTRN2AI"].is_numeric():
            move('Y', w["WS-ERR-FLG"])
            move('Card Number must be Numeric...', w["WS-MESSAGE"])
            move(-1, w["CARDNINL OF COTRN2AI"])
            w.perform(send_trnadd_screen)
        store(numval(w["CARDNINI OF COTRN2AI"]), w["WS-CARD-NUM-N"])
        move(w["WS-CARD-NUM-N"], w["XREF-CARD-NUM"], w["CARDNINI OF COTRN2AI"])
        w.perform(read_ccxref_file)
        move(w["XREF-ACCT-ID"], w["ACTIDINI OF COTRN2AI"])
    else:
        move('Y', w["WS-ERR-FLG"])
        move('Account or Card Number must be entered...', w["WS-MESSAGE"])
        move(-1, w["ACTIDINL OF COTRN2AI"])
        w.perform(send_trnadd_screen)


# TRACE: COBOL L235-L437 (VALIDATE-INPUT-DATA-FIELDS)
def validate_input_data_fields(w):
    # TRACE: COBOL L237-L249 (VALIDATE-INPUT-DATA-FIELDS)
    if w.on("ERR-FLG-ON"):
        move(SPACES, w["TTYPCDI OF COTRN2AI"], w["TCATCDI OF COTRN2AI"], w["TRNSRCI OF COTRN2AI"], w["TRNAMTI OF COTRN2AI"],
            w["TDESCI OF COTRN2AI"], w["TORIGDTI OF COTRN2AI"], w["TPROCDTI OF COTRN2AI"], w["MIDI OF COTRN2AI"],
            w["MNAMEI OF COTRN2AI"], w["MCITYI OF COTRN2AI"], w["MZIPI OF COTRN2AI"])
    # TRACE: COBOL L251-L320 (VALIDATE-INPUT-DATA-FIELDS)
    if w["TTYPCDI OF COTRN2AI"] == SPACES or w["TTYPCDI OF COTRN2AI"] == LOW_VALUES:
        move('Y', w["WS-ERR-FLG"])
        move('Type CD can NOT be empty...', w["WS-MESSAGE"])
        move(-1, w["TTYPCDL OF COTRN2AI"])
        w.perform(send_trnadd_screen)
    elif w["TCATCDI OF COTRN2AI"] == SPACES or w["TCATCDI OF COTRN2AI"] == LOW_VALUES:
        move('Y', w["WS-ERR-FLG"])
        move('Category CD can NOT be empty...', w["WS-MESSAGE"])
        move(-1, w["TCATCDL OF COTRN2AI"])
        w.perform(send_trnadd_screen)
    elif w["TRNSRCI OF COTRN2AI"] == SPACES or w["TRNSRCI OF COTRN2AI"] == LOW_VALUES:
        move('Y', w["WS-ERR-FLG"])
        move('Source can NOT be empty...', w["WS-MESSAGE"])
        move(-1, w["TRNSRCL OF COTRN2AI"])
        w.perform(send_trnadd_screen)
    elif w["TDESCI OF COTRN2AI"] == SPACES or w["TDESCI OF COTRN2AI"] == LOW_VALUES:
        move('Y', w["WS-ERR-FLG"])
        move('Description can NOT be empty...', w["WS-MESSAGE"])
        move(-1, w["TDESCL OF COTRN2AI"])
        w.perform(send_trnadd_screen)
    elif w["TRNAMTI OF COTRN2AI"] == SPACES or w["TRNAMTI OF COTRN2AI"] == LOW_VALUES:
        move('Y', w["WS-ERR-FLG"])
        move('Amount can NOT be empty...', w["WS-MESSAGE"])
        move(-1, w["TRNAMTL OF COTRN2AI"])
        w.perform(send_trnadd_screen)
    elif w["TORIGDTI OF COTRN2AI"] == SPACES or w["TORIGDTI OF COTRN2AI"] == LOW_VALUES:
        move('Y', w["WS-ERR-FLG"])
        move('Orig Date can NOT be empty...', w["WS-MESSAGE"])
        move(-1, w["TORIGDTL OF COTRN2AI"])
        w.perform(send_trnadd_screen)
    elif w["TPROCDTI OF COTRN2AI"] == SPACES or w["TPROCDTI OF COTRN2AI"] == LOW_VALUES:
        move('Y', w["WS-ERR-FLG"])
        move('Proc Date can NOT be empty...', w["WS-MESSAGE"])
        move(-1, w["TPROCDTL OF COTRN2AI"])
        w.perform(send_trnadd_screen)
    elif w["MIDI OF COTRN2AI"] == SPACES or w["MIDI OF COTRN2AI"] == LOW_VALUES:
        move('Y', w["WS-ERR-FLG"])
        move('Merchant ID can NOT be empty...', w["WS-MESSAGE"])
        move(-1, w["MIDL OF COTRN2AI"])
        w.perform(send_trnadd_screen)
    elif w["MNAMEI OF COTRN2AI"] == SPACES or w["MNAMEI OF COTRN2AI"] == LOW_VALUES:
        move('Y', w["WS-ERR-FLG"])
        move('Merchant Name can NOT be empty...', w["WS-MESSAGE"])
        move(-1, w["MNAMEL OF COTRN2AI"])
        w.perform(send_trnadd_screen)
    elif w["MCITYI OF COTRN2AI"] == SPACES or w["MCITYI OF COTRN2AI"] == LOW_VALUES:
        move('Y', w["WS-ERR-FLG"])
        move('Merchant City can NOT be empty...', w["WS-MESSAGE"])
        move(-1, w["MCITYL OF COTRN2AI"])
        w.perform(send_trnadd_screen)
    elif w["MZIPI OF COTRN2AI"] == SPACES or w["MZIPI OF COTRN2AI"] == LOW_VALUES:
        move('Y', w["WS-ERR-FLG"])
        move('Merchant Zip can NOT be empty...', w["WS-MESSAGE"])
        move(-1, w["MZIPL OF COTRN2AI"])
        w.perform(send_trnadd_screen)
    else:
        pass
    # TRACE: COBOL L322-L337 (VALIDATE-INPUT-DATA-FIELDS)
    if not w["TTYPCDI OF COTRN2AI"].is_numeric():
        move('Y', w["WS-ERR-FLG"])
        move('Type CD must be Numeric...', w["WS-MESSAGE"])
        move(-1, w["TTYPCDL OF COTRN2AI"])
        w.perform(send_trnadd_screen)
    elif not w["TCATCDI OF COTRN2AI"].is_numeric():
        move('Y', w["WS-ERR-FLG"])
        move('Category CD must be Numeric...', w["WS-MESSAGE"])
        move(-1, w["TCATCDL OF COTRN2AI"])
        w.perform(send_trnadd_screen)
    else:
        pass
    # TRACE: COBOL L339-L351 (VALIDATE-INPUT-DATA-FIELDS)
    if ((w["TRNAMTI OF COTRN2AI"].part(1, 1) != '-' and w["TRNAMTI OF COTRN2AI"].part(1, 1) != '+')
            or not w["TRNAMTI OF COTRN2AI"].part(2, 8).is_numeric() or w["TRNAMTI OF COTRN2AI"].part(10, 1) != '.'
            or not w["TRNAMTI OF COTRN2AI"].part(11, 2).is_numeric()):
        move('Y', w["WS-ERR-FLG"])
        move('Amount should be in format -99999999.99', w["WS-MESSAGE"])
        move(-1, w["TRNAMTL OF COTRN2AI"])
        w.perform(send_trnadd_screen)
    else:
        pass
    # TRACE: COBOL L353-L366 (VALIDATE-INPUT-DATA-FIELDS)
    if (not w["TORIGDTI OF COTRN2AI"].part(1, 4).is_numeric() or w["TORIGDTI OF COTRN2AI"].part(5, 1) != '-'
            or not w["TORIGDTI OF COTRN2AI"].part(6, 2).is_numeric() or w["TORIGDTI OF COTRN2AI"].part(8, 1) != '-'
            or not w["TORIGDTI OF COTRN2AI"].part(9, 2).is_numeric()):
        move('Y', w["WS-ERR-FLG"])
        move('Orig Date should be in format YYYY-MM-DD', w["WS-MESSAGE"])
        move(-1, w["TORIGDTL OF COTRN2AI"])
        w.perform(send_trnadd_screen)
    else:
        pass
    # TRACE: COBOL L368-L381 (VALIDATE-INPUT-DATA-FIELDS)
    if (not w["TPROCDTI OF COTRN2AI"].part(1, 4).is_numeric() or w["TPROCDTI OF COTRN2AI"].part(5, 1) != '-'
            or not w["TPROCDTI OF COTRN2AI"].part(6, 2).is_numeric() or w["TPROCDTI OF COTRN2AI"].part(8, 1) != '-'
            or not w["TPROCDTI OF COTRN2AI"].part(9, 2).is_numeric()):
        move('Y', w["WS-ERR-FLG"])
        move('Proc Date should be in format YYYY-MM-DD', w["WS-MESSAGE"])
        move(-1, w["TPROCDTL OF COTRN2AI"])
        w.perform(send_trnadd_screen)
    else:
        pass
    # TRACE: COBOL L383-L395 (VALIDATE-INPUT-DATA-FIELDS)
    store(numval_c(w["TRNAMTI OF COTRN2AI"]), w["WS-TRAN-AMT-N"])
    move(w["WS-TRAN-AMT-N"], w["WS-TRAN-AMT-E"])
    move(w["WS-TRAN-AMT-E"], w["TRNAMTI OF COTRN2AI"])
    move(w["TORIGDTI OF COTRN2AI"], w["CSUTLDTC-DATE"])
    move(w["WS-DATE-FORMAT"], w["CSUTLDTC-DATE-FORMAT"])
    move(SPACES, w["CSUTLDTC-RESULT"])
    w.call('CSUTLDTC', w["CSUTLDTC-DATE"], w["CSUTLDTC-DATE-FORMAT"], w["CSUTLDTC-RESULT"])
    # TRACE: COBOL L397-L407 (VALIDATE-INPUT-DATA-FIELDS)
    if w["CSUTLDTC-RESULT-SEV-CD"] == '0000':
        pass
    elif w["CSUTLDTC-RESULT-MSG-NUM"] != '2513':
        move('Orig Date - Not a valid date...', w["WS-MESSAGE"])
        move('Y', w["WS-ERR-FLG"])
        move(-1, w["TORIGDTL OF COTRN2AI"])
        w.perform(send_trnadd_screen)
    # TRACE: COBOL L409-L415 (VALIDATE-INPUT-DATA-FIELDS)
    move(w["TPROCDTI OF COTRN2AI"], w["CSUTLDTC-DATE"])
    move(w["WS-DATE-FORMAT"], w["CSUTLDTC-DATE-FORMAT"])
    move(SPACES, w["CSUTLDTC-RESULT"])
    w.call('CSUTLDTC', w["CSUTLDTC-DATE"], w["CSUTLDTC-DATE-FORMAT"], w["CSUTLDTC-RESULT"])
    # TRACE: COBOL L417-L427 (VALIDATE-INPUT-DATA-FIELDS)
    if w["CSUTLDTC-RESULT-SEV-CD"] == '0000':
        pass
    elif w["CSUTLDTC-RESULT-MSG-NUM"] != '2513':
        move('Proc Date - Not a valid date...', w["WS-MESSAGE"])
        move('Y', w["WS-ERR-FLG"])
        move(-1, w["TPROCDTL OF COTRN2AI"])
        w.perform(send_trnadd_screen)
    # TRACE: COBOL L430-L436 (VALIDATE-INPUT-DATA-FIELDS)
    if not w["MIDI OF COTRN2AI"].is_numeric():
        move('Y', w["WS-ERR-FLG"])
        move('Merchant ID must be Numeric...', w["WS-MESSAGE"])
        move(-1, w["MIDL OF COTRN2AI"])
        w.perform(send_trnadd_screen)


# TRACE: COBOL L442-L466 (ADD-TRANSACTION)
def add_transaction(w):
    # TRACE: COBOL L444-L466 (ADD-TRANSACTION)
    move(HIGH_VALUES, w["TRAN-ID"])
    w.perform(startbr_transact_file)
    w.perform(readprev_transact_file)
    w.perform(endbr_transact_file)
    move(w["TRAN-ID"], w["WS-TRAN-ID-N"])
    add(1, w["WS-TRAN-ID-N"])
    initialize(w["TRAN-RECORD"])
    move(w["WS-TRAN-ID-N"], w["TRAN-ID"])
    move(w["TTYPCDI OF COTRN2AI"], w["TRAN-TYPE-CD"])
    move(w["TCATCDI OF COTRN2AI"], w["TRAN-CAT-CD"])
    move(w["TRNSRCI OF COTRN2AI"], w["TRAN-SOURCE"])
    move(w["TDESCI OF COTRN2AI"], w["TRAN-DESC"])
    store(numval_c(w["TRNAMTI OF COTRN2AI"]), w["WS-TRAN-AMT-N"])
    move(w["WS-TRAN-AMT-N"], w["TRAN-AMT"])
    move(w["CARDNINI OF COTRN2AI"], w["TRAN-CARD-NUM"])
    move(w["MIDI OF COTRN2AI"], w["TRAN-MERCHANT-ID"])
    move(w["MNAMEI OF COTRN2AI"], w["TRAN-MERCHANT-NAME"])
    move(w["MCITYI OF COTRN2AI"], w["TRAN-MERCHANT-CITY"])
    move(w["MZIPI OF COTRN2AI"], w["TRAN-MERCHANT-ZIP"])
    move(w["TORIGDTI OF COTRN2AI"], w["TRAN-ORIG-TS"])
    move(w["TPROCDTI OF COTRN2AI"], w["TRAN-PROC-TS"])
    w.perform(write_transact_file)


# TRACE: COBOL L471-L495 (COPY-LAST-TRAN-DATA)
def copy_last_tran_data(w):
    # TRACE: COBOL L473-L478 (COPY-LAST-TRAN-DATA)
    w.perform(validate_input_key_fields)
    move(HIGH_VALUES, w["TRAN-ID"])
    w.perform(startbr_transact_file)
    w.perform(readprev_transact_file)
    w.perform(endbr_transact_file)
    # TRACE: COBOL L480-L493 (COPY-LAST-TRAN-DATA)
    if not w.on("ERR-FLG-ON"):
        move(w["TRAN-AMT"], w["WS-TRAN-AMT-E"])
        move(w["TRAN-TYPE-CD"], w["TTYPCDI OF COTRN2AI"])
        move(w["TRAN-CAT-CD"], w["TCATCDI OF COTRN2AI"])
        move(w["TRAN-SOURCE"], w["TRNSRCI OF COTRN2AI"])
        move(w["WS-TRAN-AMT-E"], w["TRNAMTI OF COTRN2AI"])
        move(w["TRAN-DESC"], w["TDESCI OF COTRN2AI"])
        move(w["TRAN-ORIG-TS"], w["TORIGDTI OF COTRN2AI"])
        move(w["TRAN-PROC-TS"], w["TPROCDTI OF COTRN2AI"])
        move(w["TRAN-MERCHANT-ID"], w["MIDI OF COTRN2AI"])
        move(w["TRAN-MERCHANT-NAME"], w["MNAMEI OF COTRN2AI"])
        move(w["TRAN-MERCHANT-CITY"], w["MCITYI OF COTRN2AI"])
        move(w["TRAN-MERCHANT-ZIP"], w["MZIPI OF COTRN2AI"])
    # TRACE: COBOL L495-L495 (COPY-LAST-TRAN-DATA)
    w.perform(process_enter_key)


# TRACE: COBOL L500-L511 (RETURN-TO-PREV-SCREEN)
def return_to_prev_screen(w):
    # TRACE: COBOL L502-L507 (RETURN-TO-PREV-SCREEN)
    if w["CDEMO-TO-PROGRAM"] == LOW_VALUES or w["CDEMO-TO-PROGRAM"] == SPACES:
        move('COSGN00C', w["CDEMO-TO-PROGRAM"])
    move(w["WS-TRANID"], w["CDEMO-FROM-TRANID"])
    move(w["WS-PGMNAME"], w["CDEMO-FROM-PROGRAM"])
    move(ZEROS, w["CDEMO-PGM-CONTEXT"])
    # TRACE: COBOL L508-L511 (RETURN-TO-PREV-SCREEN)
    # EXEC CICS XCTL
    w.exec('COTRN02C:508', w["EIBRESP"], w["EIBRESP2"], w["CDEMO-TO-PROGRAM"], w["CARDDEMO-COMMAREA"])
    if w["LG-ACT"] == 1:
        raise GoBack


# TRACE: COBOL L516-L534 (SEND-TRNADD-SCREEN)
def send_trnadd_screen(w):
    # TRACE: COBOL L518-L520 (SEND-TRNADD-SCREEN)
    w.perform(populate_header_info)
    move(w["WS-MESSAGE"], w["ERRMSGO OF COTRN2AO"])
    # TRACE: COBOL L522-L528 (SEND-TRNADD-SCREEN)
    # EXEC CICS SEND
    w.exec('COTRN02C:522', w["EIBRESP"], w["EIBRESP2"], 'COTRN2A', 'COTRN02', w["COTRN2AO"])
    if w["LG-ACT"] == 1:
        raise GoBack
    # TRACE: COBOL L530-L534 (SEND-TRNADD-SCREEN)
    # EXEC CICS RETURN
    w.exec('COTRN02C:530', w["EIBRESP"], w["EIBRESP2"], w["WS-TRANID"], w["CARDDEMO-COMMAREA"])
    if w["LG-ACT"] == 1:
        raise GoBack


# TRACE: COBOL L539-L547 (RECEIVE-TRNADD-SCREEN)
def receive_trnadd_screen(w):
    # EXEC CICS RECEIVE
    w.exec('COTRN02C:541', w["EIBRESP"], w["EIBRESP2"], 'COTRN2A', 'COTRN02', w["COTRN2AI"], w["WS-RESP-CD"], w["WS-REAS-CD"])


# TRACE: COBOL L552-L571 (POPULATE-HEADER-INFO)
def populate_header_info(w):
    # TRACE: COBOL L554-L571 (POPULATE-HEADER-INFO)
    move(current_date(), w["WS-CURDATE-DATA"])
    move(w["CCDA-TITLE01"], w["TITLE01O OF COTRN2AO"])
    move(w["CCDA-TITLE02"], w["TITLE02O OF COTRN2AO"])
    move(w["WS-TRANID"], w["TRNNAMEO OF COTRN2AO"])
    move(w["WS-PGMNAME"], w["PGMNAMEO OF COTRN2AO"])
    move(w["WS-CURDATE-MONTH"], w["WS-CURDATE-MM"])
    move(w["WS-CURDATE-DAY"], w["WS-CURDATE-DD"])
    move(w["WS-CURDATE-YEAR"].part(3, 2), w["WS-CURDATE-YY"])
    move(w["WS-CURDATE-MM-DD-YY"], w["CURDATEO OF COTRN2AO"])
    move(w["WS-CURTIME-HOURS"], w["WS-CURTIME-HH"])
    move(w["WS-CURTIME-MINUTE"], w["WS-CURTIME-MM"])
    move(w["WS-CURTIME-SECOND"], w["WS-CURTIME-SS"])
    move(w["WS-CURTIME-HH-MM-SS"], w["CURTIMEO OF COTRN2AO"])


# TRACE: COBOL L576-L604 (READ-CXACAIX-FILE)
def read_cxacaix_file(w):
    # TRACE: COBOL L578-L586 (READ-CXACAIX-FILE)
    # EXEC CICS READ
    w.exec('COTRN02C:578', w["EIBRESP"], w["EIBRESP2"], w["WS-CXACAIX-FILE"], w["CARD-XREF-RECORD"], w["XREF-ACCT-ID"],
        w["WS-RESP-CD"], w["WS-REAS-CD"])
    # TRACE: COBOL L588-L604 (READ-CXACAIX-FILE)
    if w["WS-RESP-CD"] == 0:
        pass
    elif w["WS-RESP-CD"] == 13:
        move('Y', w["WS-ERR-FLG"])
        move('Account ID NOT found...', w["WS-MESSAGE"])
        move(-1, w["ACTIDINL OF COTRN2AI"])
        w.perform(send_trnadd_screen)
    else:
        w.display('RESP:', w["WS-RESP-CD"], 'REAS:', w["WS-REAS-CD"])
        move('Y', w["WS-ERR-FLG"])
        move('Unable to lookup Acct in XREF AIX file...', w["WS-MESSAGE"])
        move(-1, w["ACTIDINL OF COTRN2AI"])
        w.perform(send_trnadd_screen)


# TRACE: COBOL L609-L637 (READ-CCXREF-FILE)
def read_ccxref_file(w):
    # TRACE: COBOL L611-L619 (READ-CCXREF-FILE)
    # EXEC CICS READ
    w.exec('COTRN02C:611', w["EIBRESP"], w["EIBRESP2"], w["WS-CCXREF-FILE"], w["CARD-XREF-RECORD"], w["XREF-CARD-NUM"],
        w["WS-RESP-CD"], w["WS-REAS-CD"])
    # TRACE: COBOL L621-L637 (READ-CCXREF-FILE)
    if w["WS-RESP-CD"] == 0:
        pass
    elif w["WS-RESP-CD"] == 13:
        move('Y', w["WS-ERR-FLG"])
        move('Card Number NOT found...', w["WS-MESSAGE"])
        move(-1, w["CARDNINL OF COTRN2AI"])
        w.perform(send_trnadd_screen)
    else:
        w.display('RESP:', w["WS-RESP-CD"], 'REAS:', w["WS-REAS-CD"])
        move('Y', w["WS-ERR-FLG"])
        move('Unable to lookup Card # in XREF file...', w["WS-MESSAGE"])
        move(-1, w["CARDNINL OF COTRN2AI"])
        w.perform(send_trnadd_screen)


# TRACE: COBOL L642-L668 (STARTBR-TRANSACT-FILE)
def startbr_transact_file(w):
    # TRACE: COBOL L644-L650 (STARTBR-TRANSACT-FILE)
    # EXEC CICS STARTBR
    w.exec('COTRN02C:644', w["EIBRESP"], w["EIBRESP2"], w["WS-TRANSACT-FILE"], w["TRAN-ID"], w["WS-RESP-CD"], w["WS-REAS-CD"])
    # TRACE: COBOL L652-L668 (STARTBR-TRANSACT-FILE)
    if w["WS-RESP-CD"] == 0:
        pass
    elif w["WS-RESP-CD"] == 13:
        move('Y', w["WS-ERR-FLG"])
        move('Transaction ID NOT found...', w["WS-MESSAGE"])
        move(-1, w["ACTIDINL OF COTRN2AI"])
        w.perform(send_trnadd_screen)
    else:
        w.display('RESP:', w["WS-RESP-CD"], 'REAS:', w["WS-REAS-CD"])
        move('Y', w["WS-ERR-FLG"])
        move('Unable to lookup Transaction...', w["WS-MESSAGE"])
        move(-1, w["ACTIDINL OF COTRN2AI"])
        w.perform(send_trnadd_screen)


# TRACE: COBOL L673-L697 (READPREV-TRANSACT-FILE)
def readprev_transact_file(w):
    # TRACE: COBOL L675-L683 (READPREV-TRANSACT-FILE)
    # EXEC CICS READPREV
    w.exec('COTRN02C:675', w["EIBRESP"], w["EIBRESP2"], w["WS-TRANSACT-FILE"], w["TRAN-RECORD"], w["TRAN-ID"], w["WS-RESP-CD"],
        w["WS-REAS-CD"])
    # TRACE: COBOL L685-L697 (READPREV-TRANSACT-FILE)
    if w["WS-RESP-CD"] == 0:
        pass
    elif w["WS-RESP-CD"] == 20:
        move(ZEROS, w["TRAN-ID"])
    else:
        w.display('RESP:', w["WS-RESP-CD"], 'REAS:', w["WS-REAS-CD"])
        move('Y', w["WS-ERR-FLG"])
        move('Unable to lookup Transaction...', w["WS-MESSAGE"])
        move(-1, w["ACTIDINL OF COTRN2AI"])
        w.perform(send_trnadd_screen)


# TRACE: COBOL L702-L706 (ENDBR-TRANSACT-FILE)
def endbr_transact_file(w):
    # TRACE: COBOL L704-L706 (ENDBR-TRANSACT-FILE)
    # EXEC CICS ENDBR
    w.exec('COTRN02C:704', w["EIBRESP"], w["EIBRESP2"], w["WS-TRANSACT-FILE"])
    if w["LG-ACT"] == 1:
        raise GoBack


# TRACE: COBOL L711-L749 (WRITE-TRANSACT-FILE)
def write_transact_file(w):
    # TRACE: COBOL L713-L721 (WRITE-TRANSACT-FILE)
    # EXEC CICS WRITE
    w.exec('COTRN02C:713', w["EIBRESP"], w["EIBRESP2"], w["WS-TRANSACT-FILE"], w["TRAN-RECORD"], w["TRAN-ID"], w["WS-RESP-CD"],
        w["WS-REAS-CD"])
    # TRACE: COBOL L723-L749 (WRITE-TRANSACT-FILE)
    if w["WS-RESP-CD"] == 0:
        w.perform(initialize_all_fields)
        move(SPACES, w["WS-MESSAGE"])
        move(w["DFHGREEN"], w["ERRMSGC OF COTRN2AO"])
        string_into(w["WS-MESSAGE"], 'Transaction added successfully. ', ' Your Tran ID is ', (w["TRAN-ID"], SPACES), '.')
        w.perform(send_trnadd_screen)
    elif w["WS-RESP-CD"] == 15 or w["WS-RESP-CD"] == 14:
        move('Y', w["WS-ERR-FLG"])
        move('Tran ID already exist...', w["WS-MESSAGE"])
        move(-1, w["ACTIDINL OF COTRN2AI"])
        w.perform(send_trnadd_screen)
    else:
        w.display('RESP:', w["WS-RESP-CD"], 'REAS:', w["WS-REAS-CD"])
        move('Y', w["WS-ERR-FLG"])
        move('Unable to Add Transaction...', w["WS-MESSAGE"])
        move(-1, w["ACTIDINL OF COTRN2AI"])
        w.perform(send_trnadd_screen)


# TRACE: COBOL L754-L757 (CLEAR-CURRENT-SCREEN)
def clear_current_screen(w):
    # TRACE: COBOL L756-L757 (CLEAR-CURRENT-SCREEN)
    w.perform(initialize_all_fields)
    w.perform(send_trnadd_screen)


# TRACE: COBOL L762-L779 (INITIALIZE-ALL-FIELDS)
def initialize_all_fields(w):
    # TRACE: COBOL L764-L779 (INITIALIZE-ALL-FIELDS)
    move(-1, w["ACTIDINL OF COTRN2AI"])
    move(SPACES, w["ACTIDINI OF COTRN2AI"], w["CARDNINI OF COTRN2AI"], w["TTYPCDI OF COTRN2AI"], w["TCATCDI OF COTRN2AI"],
        w["TRNSRCI OF COTRN2AI"], w["TRNAMTI OF COTRN2AI"], w["TDESCI OF COTRN2AI"], w["TORIGDTI OF COTRN2AI"],
        w["TPROCDTI OF COTRN2AI"], w["MIDI OF COTRN2AI"], w["MNAMEI OF COTRN2AI"], w["MCITYI OF COTRN2AI"],
        w["MZIPI OF COTRN2AI"], w["CONFIRMI OF COTRN2AI"], w["WS-MESSAGE"])


PROGRAM = Program("COTRN02C", DATA, [
    main_para, process_enter_key, validate_input_key_fields, validate_input_data_fields, add_transaction, copy_last_tran_data,
    return_to_prev_screen, send_trnadd_screen, receive_trnadd_screen, populate_header_info, read_cxacaix_file, read_ccxref_file,
    startbr_transact_file, readprev_transact_file, endbr_transact_file, write_transact_file, clear_current_screen,
    initialize_all_fields], using=('DFHCOMMAREA',))


def run(files: dict) -> dict:
    return play(PROGRAM, files)
