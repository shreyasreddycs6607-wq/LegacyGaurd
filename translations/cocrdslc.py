"""Python translation of COCRDSLC: Accept and process credit card detail request.

Written by rule by runner/cobol2py.py, not by hand and not by an AI: one function per paragraph, one statement per
statement. translations/_machine.py holds what the statements do. The commands to CICS, DB2, IMS and MQ go to
LegacyGuard's stand-in for them (runner/region.py), the same one the original runs on."""
from translations._machine import (
    current_date, GoBack, GoTo, initialize, length, LOW_VALUES, move, play, Program, SPACES, ZEROS)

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
01 WS-MISC-STORAGE
    05 WS-CICS-PROCESSNG-VARS
    07 WS-RESP-CD PIC S9(09) COMP VALUE ZEROS
    07 WS-REAS-CD PIC S9(09) COMP VALUE ZEROS
    07 WS-TRANID PIC X(4) VALUE SPACES
    05 WS-INPUT-FLAG PIC X(1)
        88 INPUT-OK VALUE '0'
        88 INPUT-ERROR VALUE '1'
        88 INPUT-PENDING VALUE LOW-VALUES
    05 WS-EDIT-ACCT-FLAG PIC X(1)
        88 FLG-ACCTFILTER-NOT-OK VALUE '0'
        88 FLG-ACCTFILTER-ISVALID VALUE '1'
        88 FLG-ACCTFILTER-BLANK VALUE ' '
    05 WS-EDIT-CARD-FLAG PIC X(1)
        88 FLG-CARDFILTER-NOT-OK VALUE '0'
        88 FLG-CARDFILTER-ISVALID VALUE '1'
        88 FLG-CARDFILTER-BLANK VALUE ' '
    05 WS-RETURN-FLAG PIC X(1)
        88 WS-RETURN-FLAG-OFF VALUE LOW-VALUES
        88 WS-RETURN-FLAG-ON VALUE '1'
    05 WS-PFK-FLAG PIC X(1)
        88 PFK-VALID VALUE '0'
        88 PFK-INVALID VALUE '1'
    05 CICS-OUTPUT-EDIT-VARS
    10 CARD-ACCT-ID-X PIC X(11)
    10 CARD-ACCT-ID-N REDEFINES CARD-ACCT-ID-X PIC 9(11)
    10 CARD-CVV-CD-X PIC X(03)
    10 CARD-CVV-CD-N REDEFINES CARD-CVV-CD-X PIC 9(03)
    10 CARD-CARD-NUM-X PIC X(16)
    10 CARD-CARD-NUM-N REDEFINES CARD-CARD-NUM-X PIC 9(16)
    10 CARD-NAME-EMBOSSED-X PIC X(50)
    10 CARD-STATUS-X PIC X
    10 CARD-EXPIRAION-DATE-X PIC X(10)
    10 FILLER REDEFINES CARD-EXPIRAION-DATE-X
    20 CARD-EXPIRY-YEAR PIC X(4)
    20 FILLER PIC X(1)
    20 CARD-EXPIRY-MONTH PIC X(2)
    20 FILLER PIC X(1)
    20 CARD-EXPIRY-DAY PIC X(2)
    10 CARD-EXPIRAION-DATE-N REDEFINES CARD-EXPIRAION-DATE-X PIC 9(10)
    05 WS-CARD-RID
    10 WS-CARD-RID-CARDNUM PIC X(16)
    10 WS-CARD-RID-ACCT-ID PIC 9(11)
    10 WS-CARD-RID-ACCT-ID-X REDEFINES WS-CARD-RID-ACCT-ID PIC X(11)
    05 WS-FILE-ERROR-MESSAGE
    10 FILLER PIC X(12) VALUE 'File Error: '
    10 ERROR-OPNAME PIC X(8) VALUE SPACES
    10 FILLER PIC X(4) VALUE ' on '
    10 ERROR-FILE PIC X(9) VALUE SPACES
    10 FILLER PIC X(15) VALUE ' returned RESP '
    10 ERROR-RESP PIC X(10) VALUE SPACES
    10 FILLER PIC X(7) VALUE ',RESP2 '
    10 ERROR-RESP2 PIC X(10) VALUE SPACES
    10 FILLER PIC X(5) VALUE SPACES
    05 WS-LONG-MSG PIC X(500)
    05 WS-INFO-MSG PIC X(40)
        88 WS-NO-INFO-MESSAGE VALUES SPACES LOW-VALUES
        88 FOUND-CARDS-FOR-ACCOUNT VALUE '   Displaying requested details'
        88 WS-PROMPT-FOR-INPUT VALUE 'Please enter Account and Card Number'
    05 WS-RETURN-MSG PIC X(75)
        88 WS-RETURN-MSG-OFF VALUE SPACES
        88 WS-EXIT-MESSAGE VALUE 'PF03 pressed.Exiting              '
        88 WS-PROMPT-FOR-ACCT VALUE 'Account number not provided'
        88 WS-PROMPT-FOR-CARD VALUE 'Card number not provided'
        88 NO-SEARCH-CRITERIA-RECEIVED VALUE 'No input received'
        88 SEARCHED-ACCT-ZEROES VALUE 'Account number must be a non zero 11 digit number'
        88 SEARCHED-ACCT-NOT-NUMERIC VALUE 'Account number must be a non zero 11 digit number'
        88 SEARCHED-CARD-NOT-NUMERIC VALUE 'Card number if supplied must be a 16 digit number'
        88 DID-NOT-FIND-ACCT-IN-CARDXREF VALUE 'Did not find this account in cards database'
        88 DID-NOT-FIND-ACCTCARD-COMBO VALUE 'Did not find cards for this search condition'
        88 XREF-READ-ERROR VALUE 'Error reading Card Data File'
        88 CODING-TO-BE-DONE VALUE 'Looks Good.... so far'
01 WS-LITERALS
    05 LIT-THISPGM PIC X(8) VALUE 'COCRDSLC'
    05 LIT-THISTRANID PIC X(4) VALUE 'CCDL'
    05 LIT-THISMAPSET PIC X(8) VALUE 'COCRDSL '
    05 LIT-THISMAP PIC X(7) VALUE 'CCRDSLA'
    05 LIT-CCLISTPGM PIC X(8) VALUE 'COCRDLIC'
    05 LIT-CCLISTTRANID PIC X(4) VALUE 'CCLI'
    05 LIT-CCLISTMAPSET PIC X(7) VALUE 'COCRDLI'
    05 LIT-CCLISTMAP PIC X(7) VALUE 'CCRDSLA'
    05 LIT-MENUPGM PIC X(8) VALUE 'COMEN01C'
    05 LIT-MENUTRANID PIC X(4) VALUE 'CM00'
    05 LIT-MENUMAPSET PIC X(7) VALUE 'COMEN01'
    05 LIT-MENUMAP PIC X(7) VALUE 'COMEN1A'
    05 LIT-CARDFILENAME PIC X(8) VALUE 'CARDDAT '
    05 LIT-CARDFILENAME-ACCT-PATH PIC X(8) VALUE 'CARDAIX '
01 CC-WORK-AREAS
    05 CC-WORK-AREA
    10 CCARD-AID PIC X(5)
        88 CCARD-AID-ENTER VALUE 'ENTER'
        88 CCARD-AID-CLEAR VALUE 'CLEAR'
        88 CCARD-AID-PA1 VALUE 'PA1  '
        88 CCARD-AID-PA2 VALUE 'PA2  '
        88 CCARD-AID-PFK01 VALUE 'PFK01'
        88 CCARD-AID-PFK02 VALUE 'PFK02'
        88 CCARD-AID-PFK03 VALUE 'PFK03'
        88 CCARD-AID-PFK04 VALUE 'PFK04'
        88 CCARD-AID-PFK05 VALUE 'PFK05'
        88 CCARD-AID-PFK06 VALUE 'PFK06'
        88 CCARD-AID-PFK07 VALUE 'PFK07'
        88 CCARD-AID-PFK08 VALUE 'PFK08'
        88 CCARD-AID-PFK09 VALUE 'PFK09'
        88 CCARD-AID-PFK10 VALUE 'PFK10'
        88 CCARD-AID-PFK11 VALUE 'PFK11'
        88 CCARD-AID-PFK12 VALUE 'PFK12'
    10 CCARD-NEXT-PROG PIC X(8)
    10 CCARD-NEXT-MAPSET PIC X(7)
    10 CCARD-NEXT-MAP PIC X(7)
    10 CCARD-ERROR-MSG PIC X(75)
    10 CCARD-RETURN-MSG PIC X(75)
        88 CCARD-RETURN-MSG-OFF VALUE LOW-VALUES
    10 CC-ACCT-ID PIC X(11) VALUE SPACES
    10 CC-ACCT-ID-N REDEFINES CC-ACCT-ID PIC 9(11)
    10 CC-CARD-NUM PIC X(16) VALUE SPACES
    10 CC-CARD-NUM-N REDEFINES CC-CARD-NUM PIC 9(16)
    10 CC-CUST-ID PIC X(09) VALUE SPACES
    10 CC-CUST-ID-N REDEFINES CC-CUST-ID PIC 9(9)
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
01 WS-THIS-PROGCOMMAREA
    05 CA-CALL-CONTEXT
    10 CA-FROM-PROGRAM PIC X(08)
    10 CA-FROM-TRANID PIC X(04)
01 WS-COMMAREA PIC X(2000)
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
01 CCDA-SCREEN-TITLE
    05 CCDA-TITLE01 PIC X(40) VALUE '      AWS Mainframe Modernization       '
    05 CCDA-TITLE02 PIC X(40) VALUE '              CardDemo                  '
    05 CCDA-THANK-YOU PIC X(40) VALUE 'Thank you for using CCDA application... '
01 CCRDSLAI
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
    02 ACCTSIDL COMP PIC S9(4)
    02 ACCTSIDF PIC X
    02 FILLER REDEFINES ACCTSIDF
    03 ACCTSIDA PIC X
    02 FILLER PIC X(4)
    02 ACCTSIDI PIC X(11)
    02 CARDSIDL COMP PIC S9(4)
    02 CARDSIDF PIC X
    02 FILLER REDEFINES CARDSIDF
    03 CARDSIDA PIC X
    02 FILLER PIC X(4)
    02 CARDSIDI PIC X(16)
    02 CRDNAMEL COMP PIC S9(4)
    02 CRDNAMEF PIC X
    02 FILLER REDEFINES CRDNAMEF
    03 CRDNAMEA PIC X
    02 FILLER PIC X(4)
    02 CRDNAMEI PIC X(50)
    02 CRDSTCDL COMP PIC S9(4)
    02 CRDSTCDF PIC X
    02 FILLER REDEFINES CRDSTCDF
    03 CRDSTCDA PIC X
    02 FILLER PIC X(4)
    02 CRDSTCDI PIC X(1)
    02 EXPMONL COMP PIC S9(4)
    02 EXPMONF PIC X
    02 FILLER REDEFINES EXPMONF
    03 EXPMONA PIC X
    02 FILLER PIC X(4)
    02 EXPMONI PIC X(2)
    02 EXPYEARL COMP PIC S9(4)
    02 EXPYEARF PIC X
    02 FILLER REDEFINES EXPYEARF
    03 EXPYEARA PIC X
    02 FILLER PIC X(4)
    02 EXPYEARI PIC X(4)
    02 INFOMSGL COMP PIC S9(4)
    02 INFOMSGF PIC X
    02 FILLER REDEFINES INFOMSGF
    03 INFOMSGA PIC X
    02 FILLER PIC X(4)
    02 INFOMSGI PIC X(40)
    02 ERRMSGL COMP PIC S9(4)
    02 ERRMSGF PIC X
    02 FILLER REDEFINES ERRMSGF
    03 ERRMSGA PIC X
    02 FILLER PIC X(4)
    02 ERRMSGI PIC X(80)
    02 FKEYSL COMP PIC S9(4)
    02 FKEYSF PIC X
    02 FILLER REDEFINES FKEYSF
    03 FKEYSA PIC X
    02 FILLER PIC X(4)
    02 FKEYSI PIC X(75)
01 CCRDSLAO REDEFINES CCRDSLAI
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
    02 ACCTSIDC PIC X
    02 ACCTSIDP PIC X
    02 ACCTSIDH PIC X
    02 ACCTSIDV PIC X
    02 ACCTSIDO PIC X(11)
    02 FILLER PIC X(3)
    02 CARDSIDC PIC X
    02 CARDSIDP PIC X
    02 CARDSIDH PIC X
    02 CARDSIDV PIC X
    02 CARDSIDO PIC X(16)
    02 FILLER PIC X(3)
    02 CRDNAMEC PIC X
    02 CRDNAMEP PIC X
    02 CRDNAMEH PIC X
    02 CRDNAMEV PIC X
    02 CRDNAMEO PIC X(50)
    02 FILLER PIC X(3)
    02 CRDSTCDC PIC X
    02 CRDSTCDP PIC X
    02 CRDSTCDH PIC X
    02 CRDSTCDV PIC X
    02 CRDSTCDO PIC X(1)
    02 FILLER PIC X(3)
    02 EXPMONC PIC X
    02 EXPMONP PIC X
    02 EXPMONH PIC X
    02 EXPMONV PIC X
    02 EXPMONO PIC X(2)
    02 FILLER PIC X(3)
    02 EXPYEARC PIC X
    02 EXPYEARP PIC X
    02 EXPYEARH PIC X
    02 EXPYEARV PIC X
    02 EXPYEARO PIC X(4)
    02 FILLER PIC X(3)
    02 INFOMSGC PIC X
    02 INFOMSGP PIC X
    02 INFOMSGH PIC X
    02 INFOMSGV PIC X
    02 INFOMSGO PIC X(40)
    02 FILLER PIC X(3)
    02 ERRMSGC PIC X
    02 ERRMSGP PIC X
    02 ERRMSGH PIC X
    02 ERRMSGV PIC X
    02 ERRMSGO PIC X(80)
    02 FILLER PIC X(3)
    02 FKEYSC PIC X
    02 FKEYSP PIC X
    02 FKEYSH PIC X
    02 FKEYSV PIC X
    02 FKEYSO PIC X(75)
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
01 ABEND-DATA
    05 ABEND-CODE PIC X(4) VALUE SPACES
    05 ABEND-CULPRIT PIC X(8) VALUE SPACES
    05 ABEND-REASON PIC X(50) VALUE SPACES
    05 ABEND-MSG PIC X(72) VALUE SPACES
01 SEC-USER-DATA
    05 SEC-USR-ID PIC X(08)
    05 SEC-USR-FNAME PIC X(20)
    05 SEC-USR-LNAME PIC X(20)
    05 SEC-USR-PWD PIC X(08)
    05 SEC-USR-TYPE PIC X(01)
    05 SEC-USR-FILLER PIC X(23)
01 CARD-RECORD
    05 CARD-NUM PIC X(16)
    05 CARD-ACCT-ID PIC 9(11)
    05 CARD-CVV-CD PIC 9(03)
    05 CARD-EMBOSSED-NAME PIC X(50)
    05 CARD-EXPIRAION-DATE PIC X(10)
    05 CARD-ACTIVE-STATUS PIC X(01)
    05 FILLER PIC X(59)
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
LINKAGE:
01 DFHCOMMAREA
    05 FILLER PIC X(1) OCCURS 1 TO 32767 DEPENDING ON EIBCALEN
"""


# TRACE: COBOL L248-L392 (0000-MAIN)
def p_0000_main(w):
    # TRACE: COBOL L254-L264 (0000-MAIN)
    initialize(w["CC-WORK-AREA"], w["WS-MISC-STORAGE"], w["WS-COMMAREA"])
    move(w["LIT-THISTRANID"], w["WS-TRANID"])
    w.set("WS-RETURN-MSG-OFF")
    # TRACE: COBOL L268-L279 (0000-MAIN)
    if w["EIBCALEN"] == 0 or (w["CDEMO-FROM-PROGRAM"] == w["LIT-MENUPGM"] and not w.on("CDEMO-PGM-REENTER")):
        initialize(w["CARDDEMO-COMMAREA"], w["WS-THIS-PROGCOMMAREA"])
    else:
        move(w["DFHCOMMAREA"].part(1, length(w["CARDDEMO-COMMAREA"])), w["CARDDEMO-COMMAREA"])
        move(w["DFHCOMMAREA"].part(length(w["CARDDEMO-COMMAREA"]) + 1, length(w["WS-THIS-PROGCOMMAREA"])),
            w["WS-THIS-PROGCOMMAREA"])
    # TRACE: COBOL L284-L299 (0000-MAIN)
    w.perform(yyyy_store_pfkey, yyyy_store_pfkey_exit)
    w.set("PFK-INVALID")
    if w.on("CCARD-AID-ENTER") or w.on("CCARD-AID-PFK03"):
        w.set("PFK-VALID")
    if w.on("PFK-INVALID"):
        w.set("CCARD-AID-ENTER")
    # TRACE: COBOL L304-L381 (0000-MAIN)
    if w.on("CCARD-AID-PFK03"):
        if w["CDEMO-FROM-TRANID"] == LOW_VALUES or w["CDEMO-FROM-TRANID"] == SPACES:
            move(w["LIT-MENUTRANID"], w["CDEMO-TO-TRANID"])
        else:
            move(w["CDEMO-FROM-TRANID"], w["CDEMO-TO-TRANID"])
        if w["CDEMO-FROM-PROGRAM"] == LOW_VALUES or w["CDEMO-FROM-PROGRAM"] == SPACES:
            move(w["LIT-MENUPGM"], w["CDEMO-TO-PROGRAM"])
        else:
            move(w["CDEMO-FROM-PROGRAM"], w["CDEMO-TO-PROGRAM"])
        move(w["LIT-THISTRANID"], w["CDEMO-FROM-TRANID"])
        move(w["LIT-THISPGM"], w["CDEMO-FROM-PROGRAM"])
        w.set("CDEMO-USRTYP-USER")
        w.set("CDEMO-PGM-ENTER")
        move(w["LIT-THISMAPSET"], w["CDEMO-LAST-MAPSET"])
        move(w["LIT-THISMAP"], w["CDEMO-LAST-MAP"])
        # EXEC CICS XCTL
        w.exec('COCRDSLC:331', w["EIBRESP"], w["EIBRESP2"], w["CDEMO-TO-PROGRAM"], w["CARDDEMO-COMMAREA"])
        if w["LG-ACT"] == 1:
            raise GoBack
        if w["LG-ACT"] == 3:
            raise GoTo(abend_routine)
    elif w.on("CDEMO-PGM-ENTER") and w["CDEMO-FROM-PROGRAM"] == w["LIT-CCLISTPGM"]:
        w.set("INPUT-OK")
        move(w["CDEMO-ACCT-ID"], w["CC-ACCT-ID-N"])
        move(w["CDEMO-CARD-NUM"], w["CC-CARD-NUM-N"])
        w.perform(p_9000_read_data, p_9000_read_data_exit)
        w.perform(p_1000_send_map, p_1000_send_map_exit)
        raise GoTo(common_return)
    elif w.on("CDEMO-PGM-ENTER"):
        w.perform(p_1000_send_map, p_1000_send_map_exit)
        raise GoTo(common_return)
    elif w.on("CDEMO-PGM-REENTER"):
        w.perform(p_2000_process_inputs, p_2000_process_inputs_exit)
        if w.on("INPUT-ERROR"):
            w.perform(p_1000_send_map, p_1000_send_map_exit)
            raise GoTo(common_return)
        else:
            w.perform(p_9000_read_data, p_9000_read_data_exit)
            w.perform(p_1000_send_map, p_1000_send_map_exit)
            raise GoTo(common_return)
    else:
        move(w["LIT-THISPGM"], w["ABEND-CULPRIT"])
        move('0001', w["ABEND-CODE"])
        move(SPACES, w["ABEND-REASON"])
        move('UNEXPECTED DATA SCENARIO', w["WS-RETURN-MSG"])
        w.perform(send_plain_text, send_plain_text_exit)
    # TRACE: COBOL L386-L391 (0000-MAIN)
    if w.on("INPUT-ERROR"):
        move(w["WS-RETURN-MSG"], w["CCARD-ERROR-MSG"])
        w.perform(p_1000_send_map, p_1000_send_map_exit)
        raise GoTo(common_return)


# TRACE: COBOL L394-L407 (COMMON-RETURN)
def common_return(w):
    # TRACE: COBOL L395-L400 (COMMON-RETURN)
    move(w["WS-RETURN-MSG"], w["CCARD-ERROR-MSG"])
    move(w["CARDDEMO-COMMAREA"], w["WS-COMMAREA"])
    move(w["WS-THIS-PROGCOMMAREA"], w["WS-COMMAREA"].part(length(w["CARDDEMO-COMMAREA"]) + 1,
        length(w["WS-THIS-PROGCOMMAREA"])))
    # TRACE: COBOL L402-L406 (COMMON-RETURN)
    # EXEC CICS RETURN
    w.exec('COCRDSLC:402', w["EIBRESP"], w["EIBRESP2"], w["LIT-THISTRANID"], w["WS-COMMAREA"])
    if w["LG-ACT"] == 1:
        raise GoBack
    if w["LG-ACT"] == 3:
        raise GoTo(abend_routine)


# TRACE: COBOL L408-L410 (0000-MAIN-EXIT)
def p_0000_main_exit(w):
    pass


# TRACE: COBOL L412-L421 (1000-SEND-MAP)
def p_1000_send_map(w):
    # TRACE: COBOL L413-L420 (1000-SEND-MAP)
    w.perform(p_1100_screen_init, p_1100_screen_init_exit)
    w.perform(p_1200_setup_screen_vars, p_1200_setup_screen_vars_exit)
    w.perform(p_1300_setup_screen_attrs, p_1300_setup_screen_attrs_exit)
    w.perform(p_1400_send_screen, p_1400_send_screen_exit)


# TRACE: COBOL L423-L425 (1000-SEND-MAP-EXIT)
def p_1000_send_map_exit(w):
    pass


# TRACE: COBOL L427-L451 (1100-SCREEN-INIT)
def p_1100_screen_init(w):
    # TRACE: COBOL L428-L449 (1100-SCREEN-INIT)
    move(LOW_VALUES, w["CCRDSLAO"])
    move(current_date(), w["WS-CURDATE-DATA"])
    move(w["CCDA-TITLE01"], w["TITLE01O OF CCRDSLAO"])
    move(w["CCDA-TITLE02"], w["TITLE02O OF CCRDSLAO"])
    move(w["LIT-THISTRANID"], w["TRNNAMEO OF CCRDSLAO"])
    move(w["LIT-THISPGM"], w["PGMNAMEO OF CCRDSLAO"])
    move(current_date(), w["WS-CURDATE-DATA"])
    move(w["WS-CURDATE-MONTH"], w["WS-CURDATE-MM"])
    move(w["WS-CURDATE-DAY"], w["WS-CURDATE-DD"])
    move(w["WS-CURDATE-YEAR"].part(3, 2), w["WS-CURDATE-YY"])
    move(w["WS-CURDATE-MM-DD-YY"], w["CURDATEO OF CCRDSLAO"])
    move(w["WS-CURTIME-HOURS"], w["WS-CURTIME-HH"])
    move(w["WS-CURTIME-MINUTE"], w["WS-CURTIME-MM"])
    move(w["WS-CURTIME-SECOND"], w["WS-CURTIME-SS"])
    move(w["WS-CURTIME-HH-MM-SS"], w["CURTIMEO OF CCRDSLAO"])


# TRACE: COBOL L453-L455 (1100-SCREEN-INIT-EXIT)
def p_1100_screen_init_exit(w):
    pass


# TRACE: COBOL L457-L497 (1200-SETUP-SCREEN-VARS)
def p_1200_setup_screen_vars(w):
    # TRACE: COBOL L459-L486 (1200-SETUP-SCREEN-VARS)
    if w["EIBCALEN"] == 0:
        w.set("WS-PROMPT-FOR-INPUT")
    else:
        if w["CDEMO-ACCT-ID"] == 0:
            move(LOW_VALUES, w["ACCTSIDO OF CCRDSLAO"])
        else:
            move(w["CC-ACCT-ID"], w["ACCTSIDO OF CCRDSLAO"])
        if w["CDEMO-CARD-NUM"] == 0:
            move(LOW_VALUES, w["CARDSIDO OF CCRDSLAO"])
        else:
            move(w["CC-CARD-NUM"], w["CARDSIDO OF CCRDSLAO"])
        if w.on("FOUND-CARDS-FOR-ACCOUNT"):
            move(w["CARD-EMBOSSED-NAME"], w["CRDNAMEO OF CCRDSLAO"])
            move(w["CARD-EXPIRAION-DATE"], w["CARD-EXPIRAION-DATE-X"])
            move(w["CARD-EXPIRY-MONTH"], w["EXPMONO OF CCRDSLAO"])
            move(w["CARD-EXPIRY-YEAR"], w["EXPYEARO OF CCRDSLAO"])
            move(w["CARD-ACTIVE-STATUS"], w["CRDSTCDO OF CCRDSLAO"])
    # TRACE: COBOL L490-L496 (1200-SETUP-SCREEN-VARS)
    if w.on("WS-NO-INFO-MESSAGE"):
        w.set("WS-PROMPT-FOR-INPUT")
    move(w["WS-RETURN-MSG"], w["ERRMSGO OF CCRDSLAO"])
    move(w["WS-INFO-MSG"], w["INFOMSGO OF CCRDSLAO"])


# TRACE: COBOL L499-L501 (1200-SETUP-SCREEN-VARS-EXIT)
def p_1200_setup_screen_vars_exit(w):
    pass


# TRACE: COBOL L502-L558 (1300-SETUP-SCREEN-ATTRS)
def p_1300_setup_screen_attrs(w):
    # TRACE: COBOL L505-L512 (1300-SETUP-SCREEN-ATTRS)
    if w["CDEMO-LAST-MAPSET"] == w["LIT-CCLISTMAPSET"] and w["CDEMO-FROM-PROGRAM"] == w["LIT-CCLISTPGM"]:
        move(w["DFHBMPRF"], w["ACCTSIDA OF CCRDSLAI"])
        move(w["DFHBMPRF"], w["CARDSIDA OF CCRDSLAI"])
    else:
        move(w["DFHBMFSE"], w["ACCTSIDA OF CCRDSLAI"])
        move(w["DFHBMFSE"], w["CARDSIDA OF CCRDSLAI"])
    # TRACE: COBOL L515-L524 (1300-SETUP-SCREEN-ATTRS)
    if w.on("FLG-ACCTFILTER-NOT-OK") or w.on("FLG-ACCTFILTER-BLANK"):
        move(-1, w["ACCTSIDL OF CCRDSLAI"])
    elif w.on("FLG-CARDFILTER-NOT-OK") or w.on("FLG-CARDFILTER-BLANK"):
        move(-1, w["CARDSIDL OF CCRDSLAI"])
    else:
        move(-1, w["ACCTSIDL OF CCRDSLAI"])
    # TRACE: COBOL L527-L531 (1300-SETUP-SCREEN-ATTRS)
    if w["CDEMO-LAST-MAPSET"] == w["LIT-CCLISTMAPSET"] and w["CDEMO-FROM-PROGRAM"] == w["LIT-CCLISTPGM"]:
        move(w["DFHDFCOL"], w["ACCTSIDC OF CCRDSLAO"])
        move(w["DFHDFCOL"], w["CARDSIDC OF CCRDSLAO"])
    # TRACE: COBOL L533-L539 (1300-SETUP-SCREEN-ATTRS)
    if w.on("FLG-ACCTFILTER-NOT-OK"):
        move(w["DFHRED"], w["ACCTSIDC OF CCRDSLAO"])
    if w.on("FLG-CARDFILTER-NOT-OK"):
        move(w["DFHRED"], w["CARDSIDC OF CCRDSLAO"])
    # TRACE: COBOL L541-L545 (1300-SETUP-SCREEN-ATTRS)
    if w.on("FLG-ACCTFILTER-BLANK") and w.on("CDEMO-PGM-REENTER"):
        move('*', w["ACCTSIDO OF CCRDSLAO"])
        move(w["DFHRED"], w["ACCTSIDC OF CCRDSLAO"])
    # TRACE: COBOL L547-L551 (1300-SETUP-SCREEN-ATTRS)
    if w.on("FLG-CARDFILTER-BLANK") and w.on("CDEMO-PGM-REENTER"):
        move('*', w["CARDSIDO OF CCRDSLAO"])
        move(w["DFHRED"], w["CARDSIDC OF CCRDSLAO"])
    # TRACE: COBOL L553-L557 (1300-SETUP-SCREEN-ATTRS)
    if w.on("WS-NO-INFO-MESSAGE"):
        move(w["DFHBMDAR"], w["INFOMSGC OF CCRDSLAO"])
    else:
        move(w["DFHNEUTR"], w["INFOMSGC OF CCRDSLAO"])


# TRACE: COBOL L559-L560 (1300-SETUP-SCREEN-ATTRS-EXIT)
def p_1300_setup_screen_attrs_exit(w):
    pass


# TRACE: COBOL L563-L577 (1400-SEND-SCREEN)
def p_1400_send_screen(w):
    # TRACE: COBOL L565-L567 (1400-SEND-SCREEN)
    move(w["LIT-THISMAPSET"], w["CCARD-NEXT-MAPSET"])
    move(w["LIT-THISMAP"], w["CCARD-NEXT-MAP"])
    w.set("CDEMO-PGM-REENTER")
    # TRACE: COBOL L569-L576 (1400-SEND-SCREEN)
    # EXEC CICS SEND
    w.exec('COCRDSLC:569', w["EIBRESP"], w["EIBRESP2"], w["CCARD-NEXT-MAP"], w["CCARD-NEXT-MAPSET"], w["CCRDSLAO"],
        w["WS-RESP-CD"])


# TRACE: COBOL L578-L580 (1400-SEND-SCREEN-EXIT)
def p_1400_send_screen_exit(w):
    pass


# TRACE: COBOL L582-L591 (2000-PROCESS-INPUTS)
def p_2000_process_inputs(w):
    # TRACE: COBOL L583-L590 (2000-PROCESS-INPUTS)
    w.perform(p_2100_receive_map, p_2100_receive_map_exit)
    w.perform(p_2200_edit_map_inputs, p_2200_edit_map_inputs_exit)
    move(w["WS-RETURN-MSG"], w["CCARD-ERROR-MSG"])
    move(w["LIT-THISPGM"], w["CCARD-NEXT-PROG"])
    move(w["LIT-THISMAPSET"], w["CCARD-NEXT-MAPSET"])
    move(w["LIT-THISMAP"], w["CCARD-NEXT-MAP"])


# TRACE: COBOL L593-L595 (2000-PROCESS-INPUTS-EXIT)
def p_2000_process_inputs_exit(w):
    pass


# TRACE: COBOL L596-L603 (2100-RECEIVE-MAP)
def p_2100_receive_map(w):
    # EXEC CICS RECEIVE
    w.exec('COCRDSLC:597', w["EIBRESP"], w["EIBRESP2"], w["LIT-THISMAP"], w["LIT-THISMAPSET"], w["CCRDSLAI"], w["WS-RESP-CD"],
        w["WS-REAS-CD"])


# TRACE: COBOL L605-L607 (2100-RECEIVE-MAP-EXIT)
def p_2100_receive_map_exit(w):
    pass


# TRACE: COBOL L608-L641 (2200-EDIT-MAP-INPUTS)
def p_2200_edit_map_inputs(w):
    # TRACE: COBOL L610-L612 (2200-EDIT-MAP-INPUTS)
    w.set("INPUT-OK")
    w.set("FLG-CARDFILTER-ISVALID")
    w.set("FLG-ACCTFILTER-ISVALID")
    # TRACE: COBOL L615-L620 (2200-EDIT-MAP-INPUTS)
    if w["ACCTSIDI OF CCRDSLAI"] == '*' or w["ACCTSIDI OF CCRDSLAI"] == SPACES:
        move(LOW_VALUES, w["CC-ACCT-ID"])
    else:
        move(w["ACCTSIDI OF CCRDSLAI"], w["CC-ACCT-ID"])
    # TRACE: COBOL L622-L627 (2200-EDIT-MAP-INPUTS)
    if w["CARDSIDI OF CCRDSLAI"] == '*' or w["CARDSIDI OF CCRDSLAI"] == SPACES:
        move(LOW_VALUES, w["CC-CARD-NUM"])
    else:
        move(w["CARDSIDI OF CCRDSLAI"], w["CC-CARD-NUM"])
    # TRACE: COBOL L630-L640 (2200-EDIT-MAP-INPUTS)
    w.perform(p_2210_edit_account, p_2210_edit_account_exit)
    w.perform(p_2220_edit_card, p_2220_edit_card_exit)
    if w.on("FLG-ACCTFILTER-BLANK") and w.on("FLG-CARDFILTER-BLANK"):
        w.set("NO-SEARCH-CRITERIA-RECEIVED")


# TRACE: COBOL L643-L645 (2200-EDIT-MAP-INPUTS-EXIT)
def p_2200_edit_map_inputs_exit(w):
    pass


# TRACE: COBOL L647-L679 (2210-EDIT-ACCOUNT)
def p_2210_edit_account(w):
    # TRACE: COBOL L648-L648 (2210-EDIT-ACCOUNT)
    w.set("FLG-ACCTFILTER-NOT-OK")
    # TRACE: COBOL L651-L661 (2210-EDIT-ACCOUNT)
    if w["CC-ACCT-ID"] == LOW_VALUES or w["CC-ACCT-ID"] == SPACES or w["CC-ACCT-ID-N"] == ZEROS:
        w.set("INPUT-ERROR")
        w.set("FLG-ACCTFILTER-BLANK")
        if w.on("WS-RETURN-MSG-OFF"):
            w.set("WS-PROMPT-FOR-ACCT")
        move(ZEROS, w["CDEMO-ACCT-ID"])
        raise GoTo(p_2210_edit_account_exit)
    # TRACE: COBOL L665-L678 (2210-EDIT-ACCOUNT)
    if not w["CC-ACCT-ID"].is_numeric():
        w.set("INPUT-ERROR")
        w.set("FLG-ACCTFILTER-NOT-OK")
        if w.on("WS-RETURN-MSG-OFF"):
            move('ACCOUNT FILTER,IF SUPPLIED MUST BE A 11 DIGIT NUMBER', w["WS-RETURN-MSG"])
        move(ZEROS, w["CDEMO-ACCT-ID"])
        raise GoTo(p_2210_edit_account_exit)
    else:
        move(w["CC-ACCT-ID"], w["CDEMO-ACCT-ID"])
        w.set("FLG-ACCTFILTER-ISVALID")


# TRACE: COBOL L681-L683 (2210-EDIT-ACCOUNT-EXIT)
def p_2210_edit_account_exit(w):
    pass


# TRACE: COBOL L685-L720 (2220-EDIT-CARD)
def p_2220_edit_card(w):
    # TRACE: COBOL L688-L688 (2220-EDIT-CARD)
    w.set("FLG-CARDFILTER-NOT-OK")
    # TRACE: COBOL L691-L702 (2220-EDIT-CARD)
    if w["CC-CARD-NUM"] == LOW_VALUES or w["CC-CARD-NUM"] == SPACES or w["CC-CARD-NUM-N"] == ZEROS:
        w.set("INPUT-ERROR")
        w.set("FLG-CARDFILTER-BLANK")
        if w.on("WS-RETURN-MSG-OFF"):
            w.set("WS-PROMPT-FOR-CARD")
        move(ZEROS, w["CDEMO-CARD-NUM"])
        raise GoTo(p_2220_edit_card_exit)
    # TRACE: COBOL L706-L719 (2220-EDIT-CARD)
    if not w["CC-CARD-NUM"].is_numeric():
        w.set("INPUT-ERROR")
        w.set("FLG-CARDFILTER-NOT-OK")
        if w.on("WS-RETURN-MSG-OFF"):
            move('CARD ID FILTER,IF SUPPLIED MUST BE A 16 DIGIT NUMBER', w["WS-RETURN-MSG"])
        move(ZEROS, w["CDEMO-CARD-NUM"])
        raise GoTo(p_2220_edit_card_exit)
    else:
        move(w["CC-CARD-NUM-N"], w["CDEMO-CARD-NUM"])
        w.set("FLG-CARDFILTER-ISVALID")


# TRACE: COBOL L722-L724 (2220-EDIT-CARD-EXIT)
def p_2220_edit_card_exit(w):
    pass


# TRACE: COBOL L726-L730 (9000-READ-DATA)
def p_9000_read_data(w):
    w.perform(p_9100_getcard_byacctcard, p_9100_getcard_byacctcard_exit)


# TRACE: COBOL L732-L734 (9000-READ-DATA-EXIT)
def p_9000_read_data_exit(w):
    pass


# TRACE: COBOL L736-L773 (9100-GETCARD-BYACCTCARD)
def p_9100_getcard_byacctcard(w):
    # TRACE: COBOL L740-L740 (9100-GETCARD-BYACCTCARD)
    move(w["CC-CARD-NUM"], w["WS-CARD-RID-CARDNUM"])
    # TRACE: COBOL L742-L750 (9100-GETCARD-BYACCTCARD)
    # EXEC CICS READ
    w.exec('COCRDSLC:742', w["EIBRESP"], w["EIBRESP2"], w["LIT-CARDFILENAME"], w["WS-CARD-RID-CARDNUM"], w["CARD-RECORD"],
        w["WS-RESP-CD"], w["WS-REAS-CD"])
    # TRACE: COBOL L752-L772 (9100-GETCARD-BYACCTCARD)
    if w["WS-RESP-CD"] == 0:
        w.set("FOUND-CARDS-FOR-ACCOUNT")
    elif w["WS-RESP-CD"] == 13:
        w.set("INPUT-ERROR")
        w.set("FLG-ACCTFILTER-NOT-OK")
        w.set("FLG-CARDFILTER-NOT-OK")
        if w.on("WS-RETURN-MSG-OFF"):
            w.set("DID-NOT-FIND-ACCTCARD-COMBO")
    else:
        w.set("INPUT-ERROR")
        if w.on("WS-RETURN-MSG-OFF"):
            w.set("FLG-ACCTFILTER-NOT-OK")
        move('READ', w["ERROR-OPNAME"])
        move(w["LIT-CARDFILENAME"], w["ERROR-FILE"])
        move(w["WS-RESP-CD"], w["ERROR-RESP"])
        move(w["WS-REAS-CD"], w["ERROR-RESP2"])
        move(w["WS-FILE-ERROR-MESSAGE"], w["WS-RETURN-MSG"])


# TRACE: COBOL L775-L777 (9100-GETCARD-BYACCTCARD-EXIT)
def p_9100_getcard_byacctcard_exit(w):
    pass


# TRACE: COBOL L779-L809 (9150-GETCARD-BYACCT)
def p_9150_getcard_byacct(w):
    # TRACE: COBOL L783-L791 (9150-GETCARD-BYACCT)
    # EXEC CICS READ
    w.exec('COCRDSLC:783', w["EIBRESP"], w["EIBRESP2"], w["LIT-CARDFILENAME-ACCT-PATH"], w["WS-CARD-RID-ACCT-ID"],
        w["CARD-RECORD"], w["WS-RESP-CD"], w["WS-REAS-CD"])
    # TRACE: COBOL L793-L808 (9150-GETCARD-BYACCT)
    if w["WS-RESP-CD"] == 0:
        w.set("FOUND-CARDS-FOR-ACCOUNT")
    elif w["WS-RESP-CD"] == 13:
        w.set("INPUT-ERROR")
        w.set("FLG-ACCTFILTER-NOT-OK")
        w.set("DID-NOT-FIND-ACCT-IN-CARDXREF")
    else:
        w.set("INPUT-ERROR")
        w.set("FLG-ACCTFILTER-NOT-OK")
        move('READ', w["ERROR-OPNAME"])
        move(w["LIT-CARDFILENAME-ACCT-PATH"], w["ERROR-FILE"])
        move(w["WS-RESP-CD"], w["ERROR-RESP"])
        move(w["WS-REAS-CD"], w["ERROR-RESP2"])
        move(w["WS-FILE-ERROR-MESSAGE"], w["WS-RETURN-MSG"])


# TRACE: COBOL L810-L812 (9150-GETCARD-BYACCT-EXIT)
def p_9150_getcard_byacct_exit(w):
    pass


# TRACE: COBOL L820-L830 (SEND-LONG-TEXT)
def send_long_text(w):
    # TRACE: COBOL L821-L826 (SEND-LONG-TEXT)
    # EXEC CICS SEND
    w.exec('COCRDSLC:821', w["EIBRESP"], w["EIBRESP2"], w["WS-LONG-MSG"])
    if w["LG-ACT"] == 1:
        raise GoBack
    if w["LG-ACT"] == 3:
        raise GoTo(abend_routine)
    # TRACE: COBOL L828-L829 (SEND-LONG-TEXT)
    # EXEC CICS RETURN
    w.exec('COCRDSLC:828', w["EIBRESP"], w["EIBRESP2"])
    if w["LG-ACT"] == 1:
        raise GoBack
    if w["LG-ACT"] == 3:
        raise GoTo(abend_routine)


# TRACE: COBOL L831-L833 (SEND-LONG-TEXT-EXIT)
def send_long_text_exit(w):
    pass


# TRACE: COBOL L838-L848 (SEND-PLAIN-TEXT)
def send_plain_text(w):
    # TRACE: COBOL L839-L844 (SEND-PLAIN-TEXT)
    # EXEC CICS SEND
    w.exec('COCRDSLC:839', w["EIBRESP"], w["EIBRESP2"], w["WS-RETURN-MSG"])
    if w["LG-ACT"] == 1:
        raise GoBack
    if w["LG-ACT"] == 3:
        raise GoTo(abend_routine)
    # TRACE: COBOL L846-L847 (SEND-PLAIN-TEXT)
    # EXEC CICS RETURN
    w.exec('COCRDSLC:846', w["EIBRESP"], w["EIBRESP2"])
    if w["LG-ACT"] == 1:
        raise GoBack
    if w["LG-ACT"] == 3:
        raise GoTo(abend_routine)


# TRACE: COBOL L849-L856 (SEND-PLAIN-TEXT-EXIT)
def send_plain_text_exit(w):
    pass


# Copybook CSSTRPFY L17 (YYYY-STORE-PFKEY)
def yyyy_store_pfkey(w):
    if w["EIBAID"] == w["DFHENTER"]:
        w.set("CCARD-AID-ENTER")
    elif w["EIBAID"] == w["DFHCLEAR"]:
        w.set("CCARD-AID-CLEAR")
    elif w["EIBAID"] == w["DFHPA1"]:
        w.set("CCARD-AID-PA1")
    elif w["EIBAID"] == w["DFHPA2"]:
        w.set("CCARD-AID-PA2")
    elif w["EIBAID"] == w["DFHPF1"]:
        w.set("CCARD-AID-PFK01")
    elif w["EIBAID"] == w["DFHPF2"]:
        w.set("CCARD-AID-PFK02")
    elif w["EIBAID"] == w["DFHPF3"]:
        w.set("CCARD-AID-PFK03")
    elif w["EIBAID"] == w["DFHPF4"]:
        w.set("CCARD-AID-PFK04")
    elif w["EIBAID"] == w["DFHPF5"]:
        w.set("CCARD-AID-PFK05")
    elif w["EIBAID"] == w["DFHPF6"]:
        w.set("CCARD-AID-PFK06")
    elif w["EIBAID"] == w["DFHPF7"]:
        w.set("CCARD-AID-PFK07")
    elif w["EIBAID"] == w["DFHPF8"]:
        w.set("CCARD-AID-PFK08")
    elif w["EIBAID"] == w["DFHPF9"]:
        w.set("CCARD-AID-PFK09")
    elif w["EIBAID"] == w["DFHPF10"]:
        w.set("CCARD-AID-PFK10")
    elif w["EIBAID"] == w["DFHPF11"]:
        w.set("CCARD-AID-PFK11")
    elif w["EIBAID"] == w["DFHPF12"]:
        w.set("CCARD-AID-PFK12")
    elif w["EIBAID"] == w["DFHPF13"]:
        w.set("CCARD-AID-PFK01")
    elif w["EIBAID"] == w["DFHPF14"]:
        w.set("CCARD-AID-PFK02")
    elif w["EIBAID"] == w["DFHPF15"]:
        w.set("CCARD-AID-PFK03")
    elif w["EIBAID"] == w["DFHPF16"]:
        w.set("CCARD-AID-PFK04")
    elif w["EIBAID"] == w["DFHPF17"]:
        w.set("CCARD-AID-PFK05")
    elif w["EIBAID"] == w["DFHPF18"]:
        w.set("CCARD-AID-PFK06")
    elif w["EIBAID"] == w["DFHPF19"]:
        w.set("CCARD-AID-PFK07")
    elif w["EIBAID"] == w["DFHPF20"]:
        w.set("CCARD-AID-PFK08")
    elif w["EIBAID"] == w["DFHPF21"]:
        w.set("CCARD-AID-PFK09")
    elif w["EIBAID"] == w["DFHPF22"]:
        w.set("CCARD-AID-PFK10")
    elif w["EIBAID"] == w["DFHPF23"]:
        w.set("CCARD-AID-PFK11")
    elif w["EIBAID"] == w["DFHPF24"]:
        w.set("CCARD-AID-PFK12")


# Copybook CSSTRPFY L80 (YYYY-STORE-PFKEY-EXIT)
def yyyy_store_pfkey_exit(w):
    pass


# TRACE: COBOL L857-L878 (ABEND-ROUTINE)
def abend_routine(w):
    # TRACE: COBOL L859-L863 (ABEND-ROUTINE)
    if w["ABEND-MSG"] == LOW_VALUES:
        move('UNEXPECTED ABEND OCCURRED.', w["ABEND-MSG"])
    move(w["LIT-THISPGM"], w["ABEND-CULPRIT"])
    # TRACE: COBOL L865-L869 (ABEND-ROUTINE)
    # EXEC CICS SEND
    w.exec('COCRDSLC:865', w["EIBRESP"], w["EIBRESP2"], w["ABEND-DATA"])
    # TRACE: COBOL L875-L877 (ABEND-ROUTINE)
    # EXEC CICS ABEND
    w.exec('COCRDSLC:875', w["EIBRESP"], w["EIBRESP2"], '9999')
    if w["LG-ACT"] == 1:
        raise GoBack
    if w["LG-ACT"] == 3:
        raise GoTo(abend_routine)


PROGRAM = Program("COCRDSLC", DATA, [
    p_0000_main, common_return, p_0000_main_exit, p_1000_send_map, p_1000_send_map_exit, p_1100_screen_init,
    p_1100_screen_init_exit, p_1200_setup_screen_vars, p_1200_setup_screen_vars_exit, p_1300_setup_screen_attrs,
    p_1300_setup_screen_attrs_exit, p_1400_send_screen, p_1400_send_screen_exit, p_2000_process_inputs,
    p_2000_process_inputs_exit, p_2100_receive_map, p_2100_receive_map_exit, p_2200_edit_map_inputs,
    p_2200_edit_map_inputs_exit, p_2210_edit_account, p_2210_edit_account_exit, p_2220_edit_card, p_2220_edit_card_exit,
    p_9000_read_data, p_9000_read_data_exit, p_9100_getcard_byacctcard, p_9100_getcard_byacctcard_exit, p_9150_getcard_byacct,
    p_9150_getcard_byacct_exit, send_long_text, send_long_text_exit, send_plain_text, send_plain_text_exit, yyyy_store_pfkey,
    yyyy_store_pfkey_exit, abend_routine], using=('DFHCOMMAREA',))


def run(files: dict) -> dict:
    return play(PROGRAM, files)
