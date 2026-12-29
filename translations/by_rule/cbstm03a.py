"""Python translation of CBSTM03A: Print Account Statements from Transaction data.

Written by rule by runner/cobol2py.py, not by hand and not by an AI: one function per paragraph, one statement per
statement. translations/_machine.py holds what the statements do, and the files. The translations in other
languages are made from this one (runner/polyglot.py)."""
from translations._machine import (
    add, GoBack, GoTo, initialize, length, move, play, Program, SPACES, store, string_into, ZEROS)

DATA = r"""
FILE:
01 FD-STMTFILE-REC PIC X(80)
01 FD-HTMLFILE-REC PIC X(100)
WORKING:
01 TRNX-RECORD
    05 TRNX-KEY
    10 TRNX-CARD-NUM PIC X(16)
    10 TRNX-ID PIC X(16)
    05 TRNX-REST
    10 TRNX-TYPE-CD PIC X(02)
    10 TRNX-CAT-CD PIC 9(04)
    10 TRNX-SOURCE PIC X(10)
    10 TRNX-DESC PIC X(100)
    10 TRNX-AMT PIC S9(09)V99
    10 TRNX-MERCHANT-ID PIC 9(09)
    10 TRNX-MERCHANT-NAME PIC X(50)
    10 TRNX-MERCHANT-CITY PIC X(50)
    10 TRNX-MERCHANT-ZIP PIC X(10)
    10 TRNX-ORIG-TS PIC X(26)
    10 TRNX-PROC-TS PIC X(26)
    10 FILLER PIC X(20)
01 CARD-XREF-RECORD
    05 XREF-CARD-NUM PIC X(16)
    05 XREF-CUST-ID PIC 9(09)
    05 XREF-ACCT-ID PIC 9(11)
    05 FILLER PIC X(14)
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
    05 CUST-DOB-YYYYMMDD PIC X(10)
    05 CUST-EFT-ACCOUNT-ID PIC X(10)
    05 CUST-PRI-CARD-HOLDER-IND PIC X(01)
    05 CUST-FICO-CREDIT-SCORE PIC 9(03)
    05 FILLER PIC X(168)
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
01 COMP-VARIABLES COMP
    05 CR-CNT PIC S9(4) VALUE 0
    05 TR-CNT PIC S9(4) VALUE 0
    05 CR-JMP PIC S9(4) VALUE 0
    05 TR-JMP PIC S9(4) VALUE 0
01 COMP3-VARIABLES COMP-3
    05 WS-TOTAL-AMT PIC S9(9)V99 VALUE 0
01 MISC-VARIABLES
    05 WS-FL-DD PIC X(8) VALUE 'TRNXFILE'
    05 WS-TRN-AMT PIC S9(9)V99 VALUE 0
    05 WS-SAVE-CARD VALUE SPACES PIC X(16)
    05 END-OF-FILE PIC X(01) VALUE 'N'
01 WS-M03B-AREA
    05 WS-M03B-DD PIC X(08)
    05 WS-M03B-OPER PIC X(01)
        88 M03B-OPEN VALUE 'O'
        88 M03B-CLOSE VALUE 'C'
        88 M03B-READ VALUE 'R'
        88 M03B-READ-K VALUE 'K'
        88 M03B-WRITE VALUE 'W'
        88 M03B-REWRITE VALUE 'Z'
    05 WS-M03B-RC PIC X(02)
    05 WS-M03B-KEY PIC X(25)
    05 WS-M03B-KEY-LN PIC S9(4)
    05 WS-M03B-FLDT PIC X(1000)
01 STATEMENT-LINES
    05 ST-LINE0
    10 FILLER VALUE ALL '*' PIC X(31)
    10 FILLER VALUE ALL 'START OF STATEMENT' PIC X(18)
    10 FILLER VALUE ALL '*' PIC X(31)
    05 ST-LINE1
    10 ST-NAME PIC X(75)
    10 FILLER VALUE SPACES PIC X(05)
    05 ST-LINE2
    10 ST-ADD1 PIC X(50)
    10 FILLER VALUE SPACES PIC X(30)
    05 ST-LINE3
    10 ST-ADD2 PIC X(50)
    10 FILLER VALUE SPACES PIC X(30)
    05 ST-LINE4
    10 ST-ADD3 PIC X(80)
    05 ST-LINE5
    10 FILLER VALUE ALL '-' PIC X(80)
    05 ST-LINE6
    10 FILLER VALUE SPACES PIC X(33)
    10 FILLER VALUE 'Basic Details' PIC X(14)
    10 FILLER VALUE SPACES PIC X(33)
    05 ST-LINE7
    10 FILLER VALUE 'Account ID         :' PIC X(20)
    10 ST-ACCT-ID PIC X(20)
    10 FILLER VALUE SPACES PIC X(40)
    05 ST-LINE8
    10 FILLER VALUE 'Current Balance    :' PIC X(20)
    10 ST-CURR-BAL PIC 9(9).99-
    10 FILLER VALUE SPACES PIC X(07)
    10 FILLER VALUE SPACES PIC X(40)
    05 ST-LINE9
    10 FILLER VALUE 'FICO Score         :' PIC X(20)
    10 ST-FICO-SCORE PIC X(20)
    10 FILLER VALUE SPACES PIC X(40)
    05 ST-LINE10
    10 FILLER VALUE ALL '-' PIC X(80)
    05 ST-LINE11
    10 FILLER VALUE SPACES PIC X(30)
    10 FILLER VALUE 'TRANSACTION SUMMARY ' PIC X(20)
    10 FILLER VALUE SPACES PIC X(30)
    05 ST-LINE12
    10 FILLER VALUE ALL '-' PIC X(80)
    05 ST-LINE13
    10 FILLER VALUE 'Tran ID         ' PIC X(16)
    10 FILLER VALUE 'Tran Details    ' PIC X(51)
    10 FILLER VALUE '  Tran Amount' PIC X(13)
    05 ST-LINE14
    10 ST-TRANID PIC X(16)
    10 FILLER VALUE ' ' PIC X(01)
    10 ST-TRANDT PIC X(49)
    10 FILLER VALUE '$' PIC X(01)
    10 ST-TRANAMT PIC Z(9).99-
    05 ST-LINE14A
    10 FILLER VALUE 'Total EXP:' PIC X(10)
    10 FILLER VALUE SPACES PIC X(56)
    10 FILLER VALUE '$' PIC X(01)
    10 ST-TOTAL-TRAMT PIC Z(9).99-
    05 ST-LINE15
    10 FILLER VALUE ALL '*' PIC X(32)
    10 FILLER VALUE ALL 'END OF STATEMENT' PIC X(16)
    10 FILLER VALUE ALL '*' PIC X(32)
01 HTML-LINES
    05 HTML-FIXED-LN PIC X(100)
        88 HTML-L01 VALUE '<!DOCTYPE html>'
        88 HTML-L02 VALUE '<html lang="en">'
        88 HTML-L03 VALUE '<head>'
        88 HTML-L04 VALUE '<meta charset="utf-8">'
        88 HTML-L05 VALUE '<title>HTML Table Layout</title>'
        88 HTML-L06 VALUE '</head>'
        88 HTML-L07 VALUE '<body style="margin:0px;">'
        88 HTML-L08 VALUE '<table  align="center" frame="box" style="width:70%; font:12px Segoe UI,sans-serif;">'
        88 HTML-LTRS VALUE '<tr>'
        88 HTML-LTRE VALUE '</tr>'
        88 HTML-LTDS VALUE '<td>'
        88 HTML-LTDE VALUE '</td>'
        88 HTML-L10 VALUE '<td colspan="3" style="padding:0px 5px;background-color:#1d1d96b3;">'
        88 HTML-L15 VALUE '<td colspan="3" style="padding:0px 5px;background-color:#FFAF33;">'
        88 HTML-L16 VALUE '<p style="font-size:16px">Bank of XYZ</p>'
        88 HTML-L17 VALUE '<p>410 Terry Ave N</p>'
        88 HTML-L18 VALUE '<p>Seattle WA 99999</p>'
        88 HTML-L22-35 VALUE '<td colspan="3" style="padding:0px 5px;background-color:#f2f2f2;">'
        88 HTML-L30-42 VALUE '<td colspan="3" style="padding:0px 5px;background-color:#33FFD1; text-align:center;">'
        88 HTML-L31 VALUE '<p style="font-size:16px">Basic Details</p>'
        88 HTML-L43 VALUE '<p style="font-size:16px">Transaction Summary</p>'
        88 HTML-L47 VALUE '<td style="width:25%; padding:0px 5px; background-color:#33FF5E; text-align:left;">'
        88 HTML-L48 VALUE '<p style="font-size:16px">Tran ID</p>'
        88 HTML-L50 VALUE '<td style="width:55%; padding:0px 5px; background-color:#33FF5E; text-align:left;">'
        88 HTML-L51 VALUE '<p style="font-size:16px">Tran Details</p>'
        88 HTML-L53 VALUE '<td style="width:20%; padding:0px 5px; background-color:#33FF5E; text-align:right;">'
        88 HTML-L54 VALUE '<p style="font-size:16px">Amount</p>'
        88 HTML-L58 VALUE '<td style="width:25%; padding:0px 5px; background-color:#f2f2f2; text-align:left;">'
        88 HTML-L61 VALUE '<td style="width:55%; padding:0px 5px; background-color:#f2f2f2; text-align:left;">'
        88 HTML-L64 VALUE '<td style="width:20%; padding:0px 5px; background-color:#f2f2f2; text-align:right;">'
        88 HTML-L75 VALUE '<h3>End of Statement</h3>'
        88 HTML-L78 VALUE '</table>'
        88 HTML-L79 VALUE '</body>'
        88 HTML-L80 VALUE '</html>'
    05 HTML-L11
    10 FILLER PIC X(34) VALUE '<h3>Statement for Account Number: '
    10 L11-ACCT PIC X(20)
    10 FILLER PIC X(05) VALUE '</h3>'
    05 HTML-L23
    10 FILLER PIC X(26) VALUE '<p style="font-size:16px">'
    10 L23-NAME PIC X(50)
    05 HTML-ADDR-LN PIC X(100)
    05 HTML-BSIC-LN PIC X(100)
    05 HTML-TRAN-LN PIC X(100)
01 WS-TRNX-TABLE
    05 WS-CARD-TBL OCCURS 51
    10 WS-CARD-NUM PIC X(16)
    10 WS-TRAN-TBL OCCURS 10
    15 WS-TRAN-NUM PIC X(16)
    15 WS-TRAN-REST PIC X(318)
01 WS-TRN-TBL-CNTR
    05 WS-TRN-TBL-CTR OCCURS 51
    10 WS-TRCT PIC S9(4) COMP
01 PSAPTR POINTER
01 BUMP-TIOT PIC S9(08) BINARY VALUE ZERO
01 TIOT-INDEX REDEFINES BUMP-TIOT POINTER
LINKAGE:
01 ALIGN-PSA PIC 9(16) BINARY
01 PSA-BLOCK
    05 FILLER PIC X(536)
    05 TCB-POINT POINTER
01 TCB-BLOCK
    05 FILLER PIC X(12)
    05 TIOT-POINT POINTER
01 TIOT-BLOCK
    05 TIOTNJOB PIC X(08)
    05 TIOTJSTP PIC X(08)
    05 TIOTPSTP PIC X(08)
01 TIOT-ENTRY
    05 TIOT-SEG
    10 TIO-LEN PIC X(01)
    10 FILLER PIC X(03)
    10 TIOCDDNM PIC X(08)
    10 FILLER PIC X(05)
    10 UCB-ADDR PIC X(03)
        88 NULL-UCB VALUES LOW-VALUES
    05 FILLER PIC X(04)
        88 END-OF-TIOT VALUE LOW-VALUES
WORKING:
01 LG-ALTER-1 PIC S9(4) COMP VALUE 0
"""


# TRACE: COBOL L262-L294 (PROCEDURE DIVISION)
def procedure_division(w):
    # TRACE: COBOL L293-L294 (PROCEDURE DIVISION)
    w.open("STMT-FILE", "OUTPUT")
    w.open("HTML-FILE", "OUTPUT")
    initialize(w["WS-TRNX-TABLE"], w["WS-TRN-TBL-CNTR"])


# TRACE: COBOL L296-L314 (0000-START)
def p_0000_start(w):
    if w["WS-FL-DD"] == 'TRNXFILE':
        move(1, w["LG-ALTER-1"])
        raise GoTo(p_8100_file_open)
    elif w["WS-FL-DD"] == 'XREFFILE':
        move(2, w["LG-ALTER-1"])
        raise GoTo(p_8100_file_open)
    elif w["WS-FL-DD"] == 'CUSTFILE':
        move(3, w["LG-ALTER-1"])
        raise GoTo(p_8100_file_open)
    elif w["WS-FL-DD"] == 'ACCTFILE':
        move(4, w["LG-ALTER-1"])
        raise GoTo(p_8100_file_open)
    elif w["WS-FL-DD"] == 'READTRNX':
        raise GoTo(p_8500_readtrnx_read)
    else:
        raise GoTo(p_9999_goback)


# TRACE: COBOL L316-L339 (1000-MAINLINE)
def p_1000_mainline(w):
    # TRACE: COBOL L317-L329 (1000-MAINLINE)
    while not (w["END-OF-FILE"] == 'Y'):
        if w["END-OF-FILE"] == 'N':
            w.perform(p_1000_xreffile_get_next)
            if w["END-OF-FILE"] == 'N':
                w.perform(p_2000_custfile_get)
                w.perform(p_3000_acctfile_get)
                w.perform(p_5000_create_statement)
                move(1, w["CR-JMP"])
                move(ZEROS, w["WS-TOTAL-AMT"])
                w.perform(p_4000_trnxfile_get)
    # TRACE: COBOL L331-L339 (1000-MAINLINE)
    w.perform(p_9100_trnxfile_close)
    w.perform(p_9200_xreffile_close)
    w.perform(p_9300_custfile_close)
    w.perform(p_9400_acctfile_close)
    w.close("STMT-FILE")
    w.close("HTML-FILE")


# TRACE: COBOL L341-L342 (9999-GOBACK)
def p_9999_goback(w):
    raise GoBack


# TRACE: COBOL L345-L366 (1000-XREFFILE-GET-NEXT)
def p_1000_xreffile_get_next(w):
    # TRACE: COBOL L347-L351 (1000-XREFFILE-GET-NEXT)
    move('XREFFILE', w["WS-M03B-DD"])
    w.set("M03B-READ")
    move(ZEROS, w["WS-M03B-RC"])
    move(SPACES, w["WS-M03B-FLDT"])
    w.call('CBSTM03B', w["WS-M03B-AREA"])
    # TRACE: COBOL L353-L362 (1000-XREFFILE-GET-NEXT)
    if w["WS-M03B-RC"] == '00':
        pass
    elif w["WS-M03B-RC"] == '10':
        move('Y', w["END-OF-FILE"])
    else:
        w.display('ERROR READING XREFFILE')
        w.display('RETURN CODE: ', w["WS-M03B-RC"])
        w.perform(p_9999_abend_program)
    # TRACE: COBOL L364-L364 (1000-XREFFILE-GET-NEXT)
    move(w["WS-M03B-FLDT"], w["CARD-XREF-RECORD"])


# TRACE: COBOL L368-L390 (2000-CUSTFILE-GET)
def p_2000_custfile_get(w):
    # TRACE: COBOL L370-L377 (2000-CUSTFILE-GET)
    move('CUSTFILE', w["WS-M03B-DD"])
    w.set("M03B-READ-K")
    move(w["XREF-CUST-ID"], w["WS-M03B-KEY"])
    move(ZEROS, w["WS-M03B-KEY-LN"])
    store(length(w["XREF-CUST-ID"]), w["WS-M03B-KEY-LN"])
    move(ZEROS, w["WS-M03B-RC"])
    move(SPACES, w["WS-M03B-FLDT"])
    w.call('CBSTM03B', w["WS-M03B-AREA"])
    # TRACE: COBOL L379-L386 (2000-CUSTFILE-GET)
    if w["WS-M03B-RC"] == '00':
        pass
    else:
        w.display('ERROR READING CUSTFILE')
        w.display('RETURN CODE: ', w["WS-M03B-RC"])
        w.perform(p_9999_abend_program)
    # TRACE: COBOL L388-L388 (2000-CUSTFILE-GET)
    move(w["WS-M03B-FLDT"], w["CUSTOMER-RECORD"])


# TRACE: COBOL L392-L414 (3000-ACCTFILE-GET)
def p_3000_acctfile_get(w):
    # TRACE: COBOL L394-L401 (3000-ACCTFILE-GET)
    move('ACCTFILE', w["WS-M03B-DD"])
    w.set("M03B-READ-K")
    move(w["XREF-ACCT-ID"], w["WS-M03B-KEY"])
    move(ZEROS, w["WS-M03B-KEY-LN"])
    store(length(w["XREF-ACCT-ID"]), w["WS-M03B-KEY-LN"])
    move(ZEROS, w["WS-M03B-RC"])
    move(SPACES, w["WS-M03B-FLDT"])
    w.call('CBSTM03B', w["WS-M03B-AREA"])
    # TRACE: COBOL L403-L410 (3000-ACCTFILE-GET)
    if w["WS-M03B-RC"] == '00':
        pass
    else:
        w.display('ERROR READING ACCTFILE')
        w.display('RETURN CODE: ', w["WS-M03B-RC"])
        w.perform(p_9999_abend_program)
    # TRACE: COBOL L412-L412 (3000-ACCTFILE-GET)
    move(w["WS-M03B-FLDT"], w["ACCOUNT-RECORD"])


# TRACE: COBOL L416-L456 (4000-TRNXFILE-GET)
def p_4000_trnxfile_get(w):
    # TRACE: COBOL L417-L432 (4000-TRNXFILE-GET)
    move(1, w["CR-JMP"])
    while not (w["CR-JMP"] > w["CR-CNT"] or (w["WS-CARD-NUM", w["CR-JMP"]] > w["XREF-CARD-NUM"])):
        if w["XREF-CARD-NUM"] == w["WS-CARD-NUM", w["CR-JMP"]]:
            move(w["WS-CARD-NUM", w["CR-JMP"]], w["TRNX-CARD-NUM"])
            move(1, w["TR-JMP"])
            while not ((w["TR-JMP"] > w["WS-TRCT", w["CR-JMP"]])):
                move(w["WS-TRAN-NUM", w["CR-JMP"], w["TR-JMP"]], w["TRNX-ID"])
                move(w["WS-TRAN-REST", w["CR-JMP"], w["TR-JMP"]], w["TRNX-REST"])
                w.perform(p_6000_write_trans)
                add(w["TRNX-AMT"], w["WS-TOTAL-AMT"])
                add(1, w["TR-JMP"])
        add(1, w["CR-JMP"])
    # TRACE: COBOL L433-L454 (4000-TRNXFILE-GET)
    move(w["WS-TOTAL-AMT"], w["WS-TRN-AMT"])
    move(w["WS-TRN-AMT"], w["ST-TOTAL-TRAMT"])
    move(w["ST-LINE12"], w["FD-STMTFILE-REC"])
    w.write("STMT-FILE")
    move(w["ST-LINE14A"], w["FD-STMTFILE-REC"])
    w.write("STMT-FILE")
    move(w["ST-LINE15"], w["FD-STMTFILE-REC"])
    w.write("STMT-FILE")
    w.set("HTML-LTRS")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-L10")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-L75")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-LTDE")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-LTRE")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-L78")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-L79")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-L80")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")


# TRACE: COBOL L458-L504 (5000-CREATE-STATEMENT)
def p_5000_create_statement(w):
    # TRACE: COBOL L459-L502 (5000-CREATE-STATEMENT)
    initialize(w["STATEMENT-LINES"])
    move(w["ST-LINE0"], w["FD-STMTFILE-REC"])
    w.write("STMT-FILE")
    w.perform(p_5100_write_html_header, p_5100_exit)
    string_into(w["ST-NAME"], (w["CUST-FIRST-NAME"], ' '), ' ', (w["CUST-MIDDLE-NAME"], ' '), ' ', (w["CUST-LAST-NAME"], ' '),
        ' ')
    move(w["CUST-ADDR-LINE-1"], w["ST-ADD1"])
    move(w["CUST-ADDR-LINE-2"], w["ST-ADD2"])
    string_into(w["ST-ADD3"], (w["CUST-ADDR-LINE-3"], ' '), ' ', (w["CUST-ADDR-STATE-CD"], ' '), ' ',
        (w["CUST-ADDR-COUNTRY-CD"], ' '), ' ', (w["CUST-ADDR-ZIP"], ' '), ' ')
    move(w["ACCT-ID"], w["ST-ACCT-ID"])
    move(w["ACCT-CURR-BAL"], w["ST-CURR-BAL"])
    move(w["CUST-FICO-CREDIT-SCORE"], w["ST-FICO-SCORE"])
    w.perform(p_5200_write_html_nmadbs, p_5200_exit)
    move(w["ST-LINE1"], w["FD-STMTFILE-REC"])
    w.write("STMT-FILE")
    move(w["ST-LINE2"], w["FD-STMTFILE-REC"])
    w.write("STMT-FILE")
    move(w["ST-LINE3"], w["FD-STMTFILE-REC"])
    w.write("STMT-FILE")
    move(w["ST-LINE4"], w["FD-STMTFILE-REC"])
    w.write("STMT-FILE")
    move(w["ST-LINE5"], w["FD-STMTFILE-REC"])
    w.write("STMT-FILE")
    move(w["ST-LINE6"], w["FD-STMTFILE-REC"])
    w.write("STMT-FILE")
    move(w["ST-LINE5"], w["FD-STMTFILE-REC"])
    w.write("STMT-FILE")
    move(w["ST-LINE7"], w["FD-STMTFILE-REC"])
    w.write("STMT-FILE")
    move(w["ST-LINE8"], w["FD-STMTFILE-REC"])
    w.write("STMT-FILE")
    move(w["ST-LINE9"], w["FD-STMTFILE-REC"])
    w.write("STMT-FILE")
    move(w["ST-LINE10"], w["FD-STMTFILE-REC"])
    w.write("STMT-FILE")
    move(w["ST-LINE11"], w["FD-STMTFILE-REC"])
    w.write("STMT-FILE")
    move(w["ST-LINE12"], w["FD-STMTFILE-REC"])
    w.write("STMT-FILE")
    move(w["ST-LINE13"], w["FD-STMTFILE-REC"])
    w.write("STMT-FILE")
    move(w["ST-LINE12"], w["FD-STMTFILE-REC"])
    w.write("STMT-FILE")


# TRACE: COBOL L506-L552 (5100-WRITE-HTML-HEADER)
def p_5100_write_html_header(w):
    # TRACE: COBOL L508-L552 (5100-WRITE-HTML-HEADER)
    w.set("HTML-L01")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-L02")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-L03")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-L04")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-L05")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-L06")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-L07")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-L08")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-LTRS")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-L10")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    move(w["ACCT-ID"], w["L11-ACCT"])
    move(w["HTML-L11"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-LTDE")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-LTRE")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-LTRS")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-L15")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-L16")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-L17")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-L18")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-LTDE")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-LTRE")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-LTRS")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-L22-35")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")


# TRACE: COBOL L554-L555 (5100-EXIT)
def p_5100_exit(w):
    pass


# TRACE: COBOL L558-L669 (5200-WRITE-HTML-NMADBS)
def p_5200_write_html_nmadbs(w):
    # TRACE: COBOL L560-L669 (5200-WRITE-HTML-NMADBS)
    move(w["ST-NAME"], w["L23-NAME"])
    move(SPACES, w["FD-HTMLFILE-REC"])
    string_into(w["FD-HTMLFILE-REC"], ('<p style="font-size:16px">', '*'), (w["L23-NAME"], '  '), '  ', ('</p>', '*'))
    w.write("HTML-FILE")
    move(SPACES, w["HTML-ADDR-LN"])
    string_into(w["HTML-ADDR-LN"], ('<p>', '*'), (w["ST-ADD1"], '  '), '  ', ('</p>', '*'))
    move(w["HTML-ADDR-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    move(SPACES, w["HTML-ADDR-LN"])
    string_into(w["HTML-ADDR-LN"], ('<p>', '*'), (w["ST-ADD2"], '  '), '  ', ('</p>', '*'))
    move(w["HTML-ADDR-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    move(SPACES, w["HTML-ADDR-LN"])
    string_into(w["HTML-ADDR-LN"], ('<p>', '*'), (w["ST-ADD3"], '  '), '  ', ('</p>', '*'))
    move(w["HTML-ADDR-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-LTDE")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-LTRE")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-LTRS")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-L30-42")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-L31")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-LTDE")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-LTRE")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-LTRS")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-L22-35")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    move(SPACES, w["HTML-BSIC-LN"])
    string_into(w["HTML-BSIC-LN"], ('<p>Account ID         : ', '*'), (w["ST-ACCT-ID"], '*'), ('</p>', '*'))
    move(w["HTML-BSIC-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    move(SPACES, w["HTML-BSIC-LN"])
    string_into(w["HTML-BSIC-LN"], ('<p>Current Balance    : ', '*'), (w["ST-CURR-BAL"], '*'), ('</p>', '*'))
    move(w["HTML-BSIC-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    move(SPACES, w["HTML-BSIC-LN"])
    string_into(w["HTML-BSIC-LN"], ('<p>FICO Score         : ', '*'), (w["ST-FICO-SCORE"], '*'), ('</p>', '*'))
    move(w["HTML-BSIC-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-LTDE")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-LTRE")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-LTRS")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-L30-42")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-L43")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-LTDE")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-LTRE")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-LTRS")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-L47")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-L48")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-LTDE")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-L50")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-L51")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-LTDE")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-L53")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-L54")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-LTDE")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-LTRE")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")


# TRACE: COBOL L671-L672 (5200-EXIT)
def p_5200_exit(w):
    pass


# TRACE: COBOL L675-L723 (6000-WRITE-TRANS)
def p_6000_write_trans(w):
    # TRACE: COBOL L676-L721 (6000-WRITE-TRANS)
    move(w["TRNX-ID"], w["ST-TRANID"])
    move(w["TRNX-DESC"], w["ST-TRANDT"])
    move(w["TRNX-AMT"], w["ST-TRANAMT"])
    move(w["ST-LINE14"], w["FD-STMTFILE-REC"])
    w.write("STMT-FILE")
    w.set("HTML-LTRS")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-L58")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    move(SPACES, w["HTML-TRAN-LN"])
    string_into(w["HTML-TRAN-LN"], ('<p>', '*'), (w["ST-TRANID"], '*'), ('</p>', '*'))
    move(w["HTML-TRAN-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-LTDE")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-L61")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    move(SPACES, w["HTML-TRAN-LN"])
    string_into(w["HTML-TRAN-LN"], ('<p>', '*'), (w["ST-TRANDT"], '*'), ('</p>', '*'))
    move(w["HTML-TRAN-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-LTDE")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-L64")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    move(SPACES, w["HTML-TRAN-LN"])
    string_into(w["HTML-TRAN-LN"], ('<p>', '*'), (w["ST-TRANAMT"], '*'), ('</p>', '*'))
    move(w["HTML-TRAN-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-LTDE")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")
    w.set("HTML-LTRE")
    move(w["HTML-FIXED-LN"], w["FD-HTMLFILE-REC"])
    w.write("HTML-FILE")


# TRACE: COBOL L726-L728 (8100-FILE-OPEN)
def p_8100_file_open(w):
    if w["LG-ALTER-1"] == 1:
        raise GoTo(p_8100_trnxfile_open)
    if w["LG-ALTER-1"] == 2:
        raise GoTo(p_8200_xreffile_open)
    if w["LG-ALTER-1"] == 3:
        raise GoTo(p_8300_custfile_open)
    if w["LG-ALTER-1"] == 4:
        raise GoTo(p_8400_acctfile_open)
    raise GoTo(p_8100_trnxfile_open)


# TRACE: COBOL L730-L762 (8100-TRNXFILE-OPEN)
def p_8100_trnxfile_open(w):
    # TRACE: COBOL L731-L734 (8100-TRNXFILE-OPEN)
    move('TRNXFILE', w["WS-M03B-DD"])
    w.set("M03B-OPEN")
    move(ZEROS, w["WS-M03B-RC"])
    w.call('CBSTM03B', w["WS-M03B-AREA"])
    # TRACE: COBOL L736-L742 (8100-TRNXFILE-OPEN)
    if w["WS-M03B-RC"] == '00' or w["WS-M03B-RC"] == '04':
        pass
    else:
        w.display('ERROR OPENING TRNXFILE')
        w.display('RETURN CODE: ', w["WS-M03B-RC"])
        w.perform(p_9999_abend_program)
    # TRACE: COBOL L744-L746 (8100-TRNXFILE-OPEN)
    w.set("M03B-READ")
    move(SPACES, w["WS-M03B-FLDT"])
    w.call('CBSTM03B', w["WS-M03B-AREA"])
    # TRACE: COBOL L748-L754 (8100-TRNXFILE-OPEN)
    if w["WS-M03B-RC"] == '00' or w["WS-M03B-RC"] == '04':
        pass
    else:
        w.display('ERROR READING TRNXFILE')
        w.display('RETURN CODE: ', w["WS-M03B-RC"])
        w.perform(p_9999_abend_program)
    # TRACE: COBOL L756-L761 (8100-TRNXFILE-OPEN)
    move(w["WS-M03B-FLDT"], w["TRNX-RECORD"])
    move(w["TRNX-CARD-NUM"], w["WS-SAVE-CARD"])
    move(1, w["CR-CNT"])
    move(0, w["TR-CNT"])
    move('READTRNX', w["WS-FL-DD"])
    raise GoTo(p_0000_start)


# TRACE: COBOL L765-L781 (8200-XREFFILE-OPEN)
def p_8200_xreffile_open(w):
    # TRACE: COBOL L766-L769 (8200-XREFFILE-OPEN)
    move('XREFFILE', w["WS-M03B-DD"])
    w.set("M03B-OPEN")
    move(ZEROS, w["WS-M03B-RC"])
    w.call('CBSTM03B', w["WS-M03B-AREA"])
    # TRACE: COBOL L771-L777 (8200-XREFFILE-OPEN)
    if w["WS-M03B-RC"] == '00' or w["WS-M03B-RC"] == '04':
        pass
    else:
        w.display('ERROR OPENING XREFFILE')
        w.display('RETURN CODE: ', w["WS-M03B-RC"])
        w.perform(p_9999_abend_program)
    # TRACE: COBOL L779-L780 (8200-XREFFILE-OPEN)
    move('CUSTFILE', w["WS-FL-DD"])
    raise GoTo(p_0000_start)


# TRACE: COBOL L783-L799 (8300-CUSTFILE-OPEN)
def p_8300_custfile_open(w):
    # TRACE: COBOL L784-L787 (8300-CUSTFILE-OPEN)
    move('CUSTFILE', w["WS-M03B-DD"])
    w.set("M03B-OPEN")
    move(ZEROS, w["WS-M03B-RC"])
    w.call('CBSTM03B', w["WS-M03B-AREA"])
    # TRACE: COBOL L789-L795 (8300-CUSTFILE-OPEN)
    if w["WS-M03B-RC"] == '00' or w["WS-M03B-RC"] == '04':
        pass
    else:
        w.display('ERROR OPENING CUSTFILE')
        w.display('RETURN CODE: ', w["WS-M03B-RC"])
        w.perform(p_9999_abend_program)
    # TRACE: COBOL L797-L798 (8300-CUSTFILE-OPEN)
    move('ACCTFILE', w["WS-FL-DD"])
    raise GoTo(p_0000_start)


# TRACE: COBOL L801-L816 (8400-ACCTFILE-OPEN)
def p_8400_acctfile_open(w):
    # TRACE: COBOL L802-L805 (8400-ACCTFILE-OPEN)
    move('ACCTFILE', w["WS-M03B-DD"])
    w.set("M03B-OPEN")
    move(ZEROS, w["WS-M03B-RC"])
    w.call('CBSTM03B', w["WS-M03B-AREA"])
    # TRACE: COBOL L807-L813 (8400-ACCTFILE-OPEN)
    if w["WS-M03B-RC"] == '00' or w["WS-M03B-RC"] == '04':
        pass
    else:
        w.display('ERROR OPENING ACCTFILE')
        w.display('RETURN CODE: ', w["WS-M03B-RC"])
        w.perform(p_9999_abend_program)
    # TRACE: COBOL L815-L815 (8400-ACCTFILE-OPEN)
    raise GoTo(p_1000_mainline)


# TRACE: COBOL L818-L847 (8500-READTRNX-READ)
def p_8500_readtrnx_read(w):
    # TRACE: COBOL L819-L825 (8500-READTRNX-READ)
    if w["WS-SAVE-CARD"] == w["TRNX-CARD-NUM"]:
        add(1, w["TR-CNT"])
    else:
        move(w["TR-CNT"], w["WS-TRCT", w["CR-CNT"]])
        add(1, w["CR-CNT"])
        move(1, w["TR-CNT"])
    # TRACE: COBOL L827-L835 (8500-READTRNX-READ)
    move(w["TRNX-CARD-NUM"], w["WS-CARD-NUM", w["CR-CNT"]])
    move(w["TRNX-ID"], w["WS-TRAN-NUM", w["CR-CNT"], w["TR-CNT"]])
    move(w["TRNX-REST"], w["WS-TRAN-REST", w["CR-CNT"], w["TR-CNT"]])
    move(w["TRNX-CARD-NUM"], w["WS-SAVE-CARD"])
    move('TRNXFILE', w["WS-M03B-DD"])
    w.set("M03B-READ")
    move(SPACES, w["WS-M03B-FLDT"])
    w.call('CBSTM03B', w["WS-M03B-AREA"])
    # TRACE: COBOL L837-L847 (8500-READTRNX-READ)
    if w["WS-M03B-RC"] == '00':
        move(w["WS-M03B-FLDT"], w["TRNX-RECORD"])
        raise GoTo(p_8500_readtrnx_read)
    elif w["WS-M03B-RC"] == '10':
        raise GoTo(p_8599_exit)
    else:
        w.display('ERROR READING TRNXFILE')
        w.display('RETURN CODE: ', w["WS-M03B-RC"])
        w.perform(p_9999_abend_program)


# TRACE: COBOL L849-L853 (8599-EXIT)
def p_8599_exit(w):
    # TRACE: COBOL L850-L852 (8599-EXIT)
    move(w["TR-CNT"], w["WS-TRCT", w["CR-CNT"]])
    move('XREFFILE', w["WS-FL-DD"])
    raise GoTo(p_0000_start)


# TRACE: COBOL L856-L870 (9100-TRNXFILE-CLOSE)
def p_9100_trnxfile_close(w):
    # TRACE: COBOL L857-L860 (9100-TRNXFILE-CLOSE)
    move('TRNXFILE', w["WS-M03B-DD"])
    w.set("M03B-CLOSE")
    move(ZEROS, w["WS-M03B-RC"])
    w.call('CBSTM03B', w["WS-M03B-AREA"])
    # TRACE: COBOL L862-L868 (9100-TRNXFILE-CLOSE)
    if w["WS-M03B-RC"] == '00' or w["WS-M03B-RC"] == '04':
        pass
    else:
        w.display('ERROR CLOSING TRNXFILE')
        w.display('RETURN CODE: ', w["WS-M03B-RC"])
        w.perform(p_9999_abend_program)


# TRACE: COBOL L873-L887 (9200-XREFFILE-CLOSE)
def p_9200_xreffile_close(w):
    # TRACE: COBOL L874-L877 (9200-XREFFILE-CLOSE)
    move('XREFFILE', w["WS-M03B-DD"])
    w.set("M03B-CLOSE")
    move(ZEROS, w["WS-M03B-RC"])
    w.call('CBSTM03B', w["WS-M03B-AREA"])
    # TRACE: COBOL L879-L885 (9200-XREFFILE-CLOSE)
    if w["WS-M03B-RC"] == '00' or w["WS-M03B-RC"] == '04':
        pass
    else:
        w.display('ERROR CLOSING XREFFILE')
        w.display('RETURN CODE: ', w["WS-M03B-RC"])
        w.perform(p_9999_abend_program)


# TRACE: COBOL L889-L903 (9300-CUSTFILE-CLOSE)
def p_9300_custfile_close(w):
    # TRACE: COBOL L890-L893 (9300-CUSTFILE-CLOSE)
    move('CUSTFILE', w["WS-M03B-DD"])
    w.set("M03B-CLOSE")
    move(ZEROS, w["WS-M03B-RC"])
    w.call('CBSTM03B', w["WS-M03B-AREA"])
    # TRACE: COBOL L895-L901 (9300-CUSTFILE-CLOSE)
    if w["WS-M03B-RC"] == '00' or w["WS-M03B-RC"] == '04':
        pass
    else:
        w.display('ERROR CLOSING CUSTFILE')
        w.display('RETURN CODE: ', w["WS-M03B-RC"])
        w.perform(p_9999_abend_program)


# TRACE: COBOL L905-L919 (9400-ACCTFILE-CLOSE)
def p_9400_acctfile_close(w):
    # TRACE: COBOL L906-L909 (9400-ACCTFILE-CLOSE)
    move('ACCTFILE', w["WS-M03B-DD"])
    w.set("M03B-CLOSE")
    move(ZEROS, w["WS-M03B-RC"])
    w.call('CBSTM03B', w["WS-M03B-AREA"])
    # TRACE: COBOL L911-L917 (9400-ACCTFILE-CLOSE)
    if w["WS-M03B-RC"] == '00' or w["WS-M03B-RC"] == '04':
        pass
    else:
        w.display('ERROR CLOSING ACCTFILE')
        w.display('RETURN CODE: ', w["WS-M03B-RC"])
        w.perform(p_9999_abend_program)


# TRACE: COBOL L921-L923 (9999-ABEND-PROGRAM)
def p_9999_abend_program(w):
    # TRACE: COBOL L922-L923 (9999-ABEND-PROGRAM)
    w.display('ABENDING PROGRAM')
    w.abend()


PROGRAM = Program("CBSTM03A", DATA, [
    procedure_division, p_0000_start, p_1000_mainline, p_9999_goback, p_1000_xreffile_get_next, p_2000_custfile_get,
    p_3000_acctfile_get, p_4000_trnxfile_get, p_5000_create_statement, p_5100_write_html_header, p_5100_exit,
    p_5200_write_html_nmadbs, p_5200_exit, p_6000_write_trans, p_8100_file_open, p_8100_trnxfile_open, p_8200_xreffile_open,
    p_8300_custfile_open, p_8400_acctfile_open, p_8500_readtrnx_read, p_8599_exit, p_9100_trnxfile_close, p_9200_xreffile_close,
    p_9300_custfile_close, p_9400_acctfile_close, p_9999_abend_program], using=(), files={'STMT-FILE': ('STMTFILE', 'FD-STMTFILE-REC', ''), 'HTML-FILE': ('HTMLFILE', 'FD-HTMLFILE-REC', '')})


def run(files: dict) -> dict:
    return play(PROGRAM, files)
