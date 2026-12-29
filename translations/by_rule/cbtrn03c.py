"""Python translation of CBTRN03C: Print the transaction detail report.

Written by rule by runner/cobol2py.py, not by hand and not by an AI: one function per paragraph, one statement per
statement. translations/_machine.py holds what the statements do, and the files. The translations in other
languages are made from this one (runner/polyglot.py)."""
from translations._machine import add, GoBack, initialize, mod, move, play, Program, store, subtract

DATA = r"""
FILE:
01 FD-TRANFILE-REC
    05 FD-TRANS-DATA PIC X(304)
    05 FD-TRAN-PROC-TS PIC X(26)
    05 FD-FILLER PIC X(20)
01 FD-CARDXREF-REC
    05 FD-XREF-CARD-NUM PIC X(16)
    05 FD-XREF-DATA PIC X(34)
01 FD-TRANTYPE-REC
    05 FD-TRAN-TYPE PIC X(02)
    05 FD-TRAN-DATA PIC X(58)
01 FD-TRAN-CAT-RECORD
    05 FD-TRAN-CAT-KEY
    10 FD-TRAN-TYPE-CD PIC X(02)
    10 FD-TRAN-CAT-CD PIC 9(04)
    05 FD-TRAN-CAT-DATA PIC X(54)
01 FD-REPTFILE-REC PIC X(133)
01 FD-DATEPARM-REC PIC X(80)
WORKING:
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
01 CARDXREF-STATUS
    05 CARDXREF-STAT1 PIC X
    05 CARDXREF-STAT2 PIC X
01 TRAN-TYPE-RECORD
    05 TRAN-TYPE PIC X(02)
    05 TRAN-TYPE-DESC PIC X(50)
    05 FILLER PIC X(08)
01 TRANTYPE-STATUS
    05 TRANTYPE-STAT1 PIC X
    05 TRANTYPE-STAT2 PIC X
01 TRAN-CAT-RECORD
    05 TRAN-CAT-KEY
    10 TRAN-TYPE-CD PIC X(02)
    10 TRAN-CAT-CD PIC 9(04)
    05 TRAN-CAT-TYPE-DESC PIC X(50)
    05 FILLER PIC X(04)
01 TRANCATG-STATUS
    05 TRANCATG-STAT1 PIC X
    05 TRANCATG-STAT2 PIC X
01 REPORT-NAME-HEADER
    05 REPT-SHORT-NAME PIC X(38) VALUE 'DALYREPT'
    05 REPT-LONG-NAME PIC X(41) VALUE 'Daily Transaction Report'
    05 REPT-DATE-HEADER PIC X(12) VALUE 'Date Range: '
    05 REPT-START-DATE PIC X(10) VALUE SPACES
    05 FILLER PIC X(04) VALUE ' to '
    05 REPT-END-DATE PIC X(10) VALUE SPACES
01 TRANSACTION-DETAIL-REPORT
    05 TRAN-REPORT-TRANS-ID PIC X(16)
    05 FILLER PIC X(01) VALUE SPACES
    05 TRAN-REPORT-ACCOUNT-ID PIC X(11)
    05 FILLER PIC X(01) VALUE SPACES
    05 TRAN-REPORT-TYPE-CD PIC X(02)
    05 FILLER PIC X(01) VALUE '-'
    05 TRAN-REPORT-TYPE-DESC PIC X(15)
    05 FILLER PIC X(01) VALUE SPACES
    05 TRAN-REPORT-CAT-CD PIC 9(04)
    05 FILLER PIC X(01) VALUE '-'
    05 TRAN-REPORT-CAT-DESC PIC X(29)
    05 FILLER PIC X(01) VALUE SPACES
    05 TRAN-REPORT-SOURCE PIC X(10)
    05 FILLER PIC X(04) VALUE SPACES
    05 TRAN-REPORT-AMT PIC -ZZZ,ZZZ,ZZZ.ZZ
    05 FILLER PIC X(02) VALUE SPACES
01 TRANSACTION-HEADER-1
    05 FILLER PIC X(17) VALUE 'Transaction ID'
    05 FILLER PIC X(12) VALUE 'Account ID'
    05 FILLER PIC X(19) VALUE 'Transaction Type'
    05 FILLER PIC X(35) VALUE 'Tran Category'
    05 FILLER PIC X(14) VALUE 'Tran Source'
    05 FILLER PIC X VALUE SPACES
    05 FILLER PIC X(16) VALUE '        Amount'
01 TRANSACTION-HEADER-2 PIC X(133) VALUE ALL '-'
01 REPORT-PAGE-TOTALS
    05 FILLER PIC X(11) VALUE 'Page Total'
    05 FILLER PIC X(86) VALUE ALL '.'
    05 REPT-PAGE-TOTAL PIC +ZZZ,ZZZ,ZZZ.ZZ
01 REPORT-ACCOUNT-TOTALS
    05 FILLER PIC X(13) VALUE 'Account Total'
    05 FILLER PIC X(84) VALUE ALL '.'
    05 REPT-ACCOUNT-TOTAL PIC +ZZZ,ZZZ,ZZZ.ZZ
01 REPORT-GRAND-TOTALS
    05 FILLER PIC X(11) VALUE 'Grand Total'
    05 FILLER PIC X(86) VALUE ALL '.'
    05 REPT-GRAND-TOTAL PIC +ZZZ,ZZZ,ZZZ.ZZ
01 TRANREPT-STATUS
    05 REPTFILE-STAT1 PIC X
    05 REPTFILE-STAT2 PIC X
01 DATEPARM-STATUS
    05 DATEPARM-STAT1 PIC X
    05 DATEPARM-STAT2 PIC X
01 WS-DATEPARM-RECORD
    05 WS-START-DATE PIC X(10)
    05 FILLER PIC X(01)
    05 WS-END-DATE PIC X(10)
01 WS-REPORT-VARS
    05 WS-FIRST-TIME PIC X VALUE 'Y'
    05 WS-LINE-COUNTER PIC 9(09) COMP-3 VALUE 0
    05 WS-PAGE-SIZE PIC 9(03) COMP-3 VALUE 20
    05 WS-BLANK-LINE PIC X(133) VALUE SPACES
    05 WS-PAGE-TOTAL PIC S9(09)V99 VALUE 0
    05 WS-ACCOUNT-TOTAL PIC S9(09)V99 VALUE 0
    05 WS-GRAND-TOTAL PIC S9(09)V99 VALUE 0
    05 WS-CURR-CARD-NUM PIC X(16) VALUE SPACES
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
"""


# TRACE: COBOL L159-L217 (PROCEDURE DIVISION)
def procedure_division(w):
    # TRACE: COBOL L160-L168 (PROCEDURE DIVISION)
    w.display('START OF EXECUTION OF PROGRAM CBTRN03C')
    w.perform(p_0000_tranfile_open)
    w.perform(p_0100_reptfile_open)
    w.perform(p_0200_cardxref_open)
    w.perform(p_0300_trantype_open)
    w.perform(p_0400_trancatg_open)
    w.perform(p_0500_dateparm_open)
    w.perform(p_0550_dateparm_read)
    # TRACE: COBOL L170-L206 (PROCEDURE DIVISION)
    while not (w["END-OF-FILE"] == 'Y'):
        if w["END-OF-FILE"] == 'N':
            w.perform(p_1000_tranfile_get_next)
            if w["TRAN-PROC-TS"].part(1, 10) >= w["WS-START-DATE"] and w["TRAN-PROC-TS"].part(1, 10) <= w["WS-END-DATE"]:
                pass
            else:
                break
            if w["END-OF-FILE"] == 'N':
                w.display(w["TRAN-RECORD"])
                if w["WS-CURR-CARD-NUM"] != w["TRAN-CARD-NUM"]:
                    if w["WS-FIRST-TIME"] == 'N':
                        w.perform(p_1120_write_account_totals)
                    move(w["TRAN-CARD-NUM"], w["WS-CURR-CARD-NUM"])
                    move(w["TRAN-CARD-NUM"], w["FD-XREF-CARD-NUM"])
                    w.perform(p_1500_a_lookup_xref)
                move(w["TRAN-TYPE-CD OF TRAN-RECORD"], w["FD-TRAN-TYPE"])
                w.perform(p_1500_b_lookup_trantype)
                move(w["TRAN-TYPE-CD OF TRAN-RECORD"], w["FD-TRAN-TYPE-CD OF FD-TRAN-CAT-KEY"])
                move(w["TRAN-CAT-CD OF TRAN-RECORD"], w["FD-TRAN-CAT-CD OF FD-TRAN-CAT-KEY"])
                w.perform(p_1500_c_lookup_trancatg)
                w.perform(p_1100_write_transaction_report)
            else:
                w.display('TRAN-AMT ', w["TRAN-AMT"])
                w.display('WS-PAGE-TOTAL', w["WS-PAGE-TOTAL"])
                add(w["TRAN-AMT"], w["WS-PAGE-TOTAL"], w["WS-ACCOUNT-TOTAL"])
                w.perform(p_1110_write_page_totals)
                w.perform(p_1110_write_grand_totals)
    # TRACE: COBOL L208-L217 (PROCEDURE DIVISION)
    w.perform(p_9000_tranfile_close)
    w.perform(p_9100_reptfile_close)
    w.perform(p_9200_cardxref_close)
    w.perform(p_9300_trantype_close)
    w.perform(p_9400_trancatg_close)
    w.perform(p_9500_dateparm_close)
    w.display('END OF EXECUTION OF PROGRAM CBTRN03C')
    raise GoBack


# TRACE: COBOL L220-L243 (0550-DATEPARM-READ)
def p_0550_dateparm_read(w):
    # TRACE: COBOL L221-L221 (0550-DATEPARM-READ)
    w.read("DATE-PARMS-FILE", w["WS-DATEPARM-RECORD"])
    # TRACE: COBOL L222-L229 (0550-DATEPARM-READ)
    if w["DATEPARM-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    elif w["DATEPARM-STATUS"] == '10':
        move(16, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L231-L242 (0550-DATEPARM-READ)
    if w.on("APPL-AOK"):
        w.display('Reporting from ', w["WS-START-DATE"], ' to ', w["WS-END-DATE"])
    elif w.on("APPL-EOF"):
        move('Y', w["END-OF-FILE"])
    else:
        w.display('ERROR READING DATEPARM FILE')
        move(w["DATEPARM-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L248-L272 (1000-TRANFILE-GET-NEXT)
def p_1000_tranfile_get_next(w):
    # TRACE: COBOL L249-L249 (1000-TRANFILE-GET-NEXT)
    w.read("TRANSACT-FILE", w["TRAN-RECORD"])
    # TRACE: COBOL L251-L258 (1000-TRANFILE-GET-NEXT)
    if w["TRANFILE-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    elif w["TRANFILE-STATUS"] == '10':
        move(16, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L260-L271 (1000-TRANFILE-GET-NEXT)
    if w.on("APPL-AOK"):
        pass
    elif w.on("APPL-EOF"):
        move('Y', w["END-OF-FILE"])
    else:
        w.display('ERROR READING TRANSACTION FILE')
        move(w["TRANFILE-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L274-L290 (1100-WRITE-TRANSACTION-REPORT)
def p_1100_write_transaction_report(w):
    # TRACE: COBOL L275-L280 (1100-WRITE-TRANSACTION-REPORT)
    if w["WS-FIRST-TIME"] == 'Y':
        move('N', w["WS-FIRST-TIME"])
        move(w["WS-START-DATE"], w["REPT-START-DATE"])
        move(w["WS-END-DATE"], w["REPT-END-DATE"])
        w.perform(p_1120_write_headers)
    # TRACE: COBOL L282-L285 (1100-WRITE-TRANSACTION-REPORT)
    if mod(w["WS-LINE-COUNTER"], w["WS-PAGE-SIZE"]) == 0:
        w.perform(p_1110_write_page_totals)
        w.perform(p_1120_write_headers)
    # TRACE: COBOL L287-L289 (1100-WRITE-TRANSACTION-REPORT)
    add(w["TRAN-AMT"], w["WS-PAGE-TOTAL"], w["WS-ACCOUNT-TOTAL"])
    w.perform(p_1120_write_detail)


# TRACE: COBOL L293-L304 (1110-WRITE-PAGE-TOTALS)
def p_1110_write_page_totals(w):
    # TRACE: COBOL L294-L302 (1110-WRITE-PAGE-TOTALS)
    move(w["WS-PAGE-TOTAL"], w["REPT-PAGE-TOTAL"])
    move(w["REPORT-PAGE-TOTALS"], w["FD-REPTFILE-REC"])
    w.perform(p_1111_write_report_rec)
    add(w["WS-PAGE-TOTAL"], w["WS-GRAND-TOTAL"])
    move(0, w["WS-PAGE-TOTAL"])
    add(1, w["WS-LINE-COUNTER"])
    move(w["TRANSACTION-HEADER-2"], w["FD-REPTFILE-REC"])
    w.perform(p_1111_write_report_rec)
    add(1, w["WS-LINE-COUNTER"])


# TRACE: COBOL L306-L316 (1120-WRITE-ACCOUNT-TOTALS)
def p_1120_write_account_totals(w):
    # TRACE: COBOL L307-L314 (1120-WRITE-ACCOUNT-TOTALS)
    move(w["WS-ACCOUNT-TOTAL"], w["REPT-ACCOUNT-TOTAL"])
    move(w["REPORT-ACCOUNT-TOTALS"], w["FD-REPTFILE-REC"])
    w.perform(p_1111_write_report_rec)
    move(0, w["WS-ACCOUNT-TOTAL"])
    add(1, w["WS-LINE-COUNTER"])
    move(w["TRANSACTION-HEADER-2"], w["FD-REPTFILE-REC"])
    w.perform(p_1111_write_report_rec)
    add(1, w["WS-LINE-COUNTER"])


# TRACE: COBOL L318-L322 (1110-WRITE-GRAND-TOTALS)
def p_1110_write_grand_totals(w):
    # TRACE: COBOL L319-L321 (1110-WRITE-GRAND-TOTALS)
    move(w["WS-GRAND-TOTAL"], w["REPT-GRAND-TOTAL"])
    move(w["REPORT-GRAND-TOTALS"], w["FD-REPTFILE-REC"])
    w.perform(p_1111_write_report_rec)


# TRACE: COBOL L324-L341 (1120-WRITE-HEADERS)
def p_1120_write_headers(w):
    # TRACE: COBOL L325-L339 (1120-WRITE-HEADERS)
    move(w["REPORT-NAME-HEADER"], w["FD-REPTFILE-REC"])
    w.perform(p_1111_write_report_rec)
    add(1, w["WS-LINE-COUNTER"])
    move(w["WS-BLANK-LINE"], w["FD-REPTFILE-REC"])
    w.perform(p_1111_write_report_rec)
    add(1, w["WS-LINE-COUNTER"])
    move(w["TRANSACTION-HEADER-1"], w["FD-REPTFILE-REC"])
    w.perform(p_1111_write_report_rec)
    add(1, w["WS-LINE-COUNTER"])
    move(w["TRANSACTION-HEADER-2"], w["FD-REPTFILE-REC"])
    w.perform(p_1111_write_report_rec)
    add(1, w["WS-LINE-COUNTER"])


# TRACE: COBOL L343-L359 (1111-WRITE-REPORT-REC)
def p_1111_write_report_rec(w):
    # TRACE: COBOL L345-L345 (1111-WRITE-REPORT-REC)
    w.write("REPORT-FILE")
    # TRACE: COBOL L346-L350 (1111-WRITE-REPORT-REC)
    if w["TRANREPT-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L351-L358 (1111-WRITE-REPORT-REC)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR WRITING REPTFILE')
        move(w["TRANREPT-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L361-L374 (1120-WRITE-DETAIL)
def p_1120_write_detail(w):
    # TRACE: COBOL L362-L373 (1120-WRITE-DETAIL)
    initialize(w["TRANSACTION-DETAIL-REPORT"])
    move(w["TRAN-ID"], w["TRAN-REPORT-TRANS-ID"])
    move(w["XREF-ACCT-ID"], w["TRAN-REPORT-ACCOUNT-ID"])
    move(w["TRAN-TYPE-CD OF TRAN-RECORD"], w["TRAN-REPORT-TYPE-CD"])
    move(w["TRAN-TYPE-DESC"], w["TRAN-REPORT-TYPE-DESC"])
    move(w["TRAN-CAT-CD OF TRAN-RECORD"], w["TRAN-REPORT-CAT-CD"])
    move(w["TRAN-CAT-TYPE-DESC"], w["TRAN-REPORT-CAT-DESC"])
    move(w["TRAN-SOURCE"], w["TRAN-REPORT-SOURCE"])
    move(w["TRAN-AMT"], w["TRAN-REPORT-AMT"])
    move(w["TRANSACTION-DETAIL-REPORT"], w["FD-REPTFILE-REC"])
    w.perform(p_1111_write_report_rec)
    add(1, w["WS-LINE-COUNTER"])


# TRACE: COBOL L376-L392 (0000-TRANFILE-OPEN)
def p_0000_tranfile_open(w):
    # TRACE: COBOL L377-L378 (0000-TRANFILE-OPEN)
    move(8, w["APPL-RESULT"])
    w.open("TRANSACT-FILE", "INPUT")
    # TRACE: COBOL L379-L383 (0000-TRANFILE-OPEN)
    if w["TRANFILE-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L384-L391 (0000-TRANFILE-OPEN)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR OPENING TRANFILE')
        move(w["TRANFILE-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L394-L410 (0100-REPTFILE-OPEN)
def p_0100_reptfile_open(w):
    # TRACE: COBOL L395-L396 (0100-REPTFILE-OPEN)
    move(8, w["APPL-RESULT"])
    w.open("REPORT-FILE", "OUTPUT")
    # TRACE: COBOL L397-L401 (0100-REPTFILE-OPEN)
    if w["TRANREPT-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L402-L409 (0100-REPTFILE-OPEN)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR OPENING REPTFILE')
        move(w["TRANREPT-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L412-L428 (0200-CARDXREF-OPEN)
def p_0200_cardxref_open(w):
    # TRACE: COBOL L413-L414 (0200-CARDXREF-OPEN)
    move(8, w["APPL-RESULT"])
    w.open("XREF-FILE", "INPUT")
    # TRACE: COBOL L415-L419 (0200-CARDXREF-OPEN)
    if w["CARDXREF-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L420-L427 (0200-CARDXREF-OPEN)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR OPENING CROSS REF FILE')
        move(w["CARDXREF-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L430-L446 (0300-TRANTYPE-OPEN)
def p_0300_trantype_open(w):
    # TRACE: COBOL L431-L432 (0300-TRANTYPE-OPEN)
    move(8, w["APPL-RESULT"])
    w.open("TRANTYPE-FILE", "INPUT")
    # TRACE: COBOL L433-L437 (0300-TRANTYPE-OPEN)
    if w["TRANTYPE-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L438-L445 (0300-TRANTYPE-OPEN)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR OPENING TRANSACTION TYPE FILE')
        move(w["TRANTYPE-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L448-L464 (0400-TRANCATG-OPEN)
def p_0400_trancatg_open(w):
    # TRACE: COBOL L449-L450 (0400-TRANCATG-OPEN)
    move(8, w["APPL-RESULT"])
    w.open("TRANCATG-FILE", "INPUT")
    # TRACE: COBOL L451-L455 (0400-TRANCATG-OPEN)
    if w["TRANCATG-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L456-L463 (0400-TRANCATG-OPEN)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR OPENING TRANSACTION CATG FILE')
        move(w["TRANCATG-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L466-L482 (0500-DATEPARM-OPEN)
def p_0500_dateparm_open(w):
    # TRACE: COBOL L467-L468 (0500-DATEPARM-OPEN)
    move(8, w["APPL-RESULT"])
    w.open("DATE-PARMS-FILE", "INPUT")
    # TRACE: COBOL L469-L473 (0500-DATEPARM-OPEN)
    if w["DATEPARM-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L474-L481 (0500-DATEPARM-OPEN)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR OPENING DATE PARM FILE')
        move(w["DATEPARM-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L484-L492 (1500-A-LOOKUP-XREF)
def p_1500_a_lookup_xref(w):
    if not w.find("XREF-FILE", w["CARD-XREF-RECORD"]):
        w.display('INVALID CARD NUMBER : ', w["FD-XREF-CARD-NUM"])
        move(23, w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L494-L502 (1500-B-LOOKUP-TRANTYPE)
def p_1500_b_lookup_trantype(w):
    if not w.find("TRANTYPE-FILE", w["TRAN-TYPE-RECORD"]):
        w.display('INVALID TRANSACTION TYPE : ', w["FD-TRAN-TYPE"])
        move(23, w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L504-L512 (1500-C-LOOKUP-TRANCATG)
def p_1500_c_lookup_trancatg(w):
    if not w.find("TRANCATG-FILE", w["TRAN-CAT-RECORD"]):
        w.display('INVALID TRAN CATG KEY : ', w["FD-TRAN-CAT-KEY"])
        move(23, w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L514-L530 (9000-TRANFILE-CLOSE)
def p_9000_tranfile_close(w):
    # TRACE: COBOL L515-L516 (9000-TRANFILE-CLOSE)
    store(0 + 8, w["APPL-RESULT"])
    w.close("TRANSACT-FILE")
    # TRACE: COBOL L517-L521 (9000-TRANFILE-CLOSE)
    if w["TRANFILE-STATUS"] == '00':
        subtract(w["APPL-RESULT"], w["APPL-RESULT"])
    else:
        store(0 + 12, w["APPL-RESULT"])
    # TRACE: COBOL L522-L529 (9000-TRANFILE-CLOSE)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR CLOSING POSTED TRANSACTION FILE')
        move(w["TRANFILE-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L532-L548 (9100-REPTFILE-CLOSE)
def p_9100_reptfile_close(w):
    # TRACE: COBOL L533-L534 (9100-REPTFILE-CLOSE)
    store(0 + 8, w["APPL-RESULT"])
    w.close("REPORT-FILE")
    # TRACE: COBOL L535-L539 (9100-REPTFILE-CLOSE)
    if w["TRANREPT-STATUS"] == '00':
        subtract(w["APPL-RESULT"], w["APPL-RESULT"])
    else:
        store(0 + 12, w["APPL-RESULT"])
    # TRACE: COBOL L540-L547 (9100-REPTFILE-CLOSE)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR CLOSING REPORT FILE')
        move(w["TRANREPT-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L551-L567 (9200-CARDXREF-CLOSE)
def p_9200_cardxref_close(w):
    # TRACE: COBOL L552-L553 (9200-CARDXREF-CLOSE)
    move(8, w["APPL-RESULT"])
    w.close("XREF-FILE")
    # TRACE: COBOL L554-L558 (9200-CARDXREF-CLOSE)
    if w["CARDXREF-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L559-L566 (9200-CARDXREF-CLOSE)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR CLOSING CROSS REF FILE')
        move(w["CARDXREF-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L569-L585 (9300-TRANTYPE-CLOSE)
def p_9300_trantype_close(w):
    # TRACE: COBOL L570-L571 (9300-TRANTYPE-CLOSE)
    move(8, w["APPL-RESULT"])
    w.close("TRANTYPE-FILE")
    # TRACE: COBOL L572-L576 (9300-TRANTYPE-CLOSE)
    if w["TRANTYPE-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L577-L584 (9300-TRANTYPE-CLOSE)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR CLOSING TRANSACTION TYPE FILE')
        move(w["TRANTYPE-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L587-L603 (9400-TRANCATG-CLOSE)
def p_9400_trancatg_close(w):
    # TRACE: COBOL L588-L589 (9400-TRANCATG-CLOSE)
    move(8, w["APPL-RESULT"])
    w.close("TRANCATG-FILE")
    # TRACE: COBOL L590-L594 (9400-TRANCATG-CLOSE)
    if w["TRANCATG-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L595-L602 (9400-TRANCATG-CLOSE)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR CLOSING TRANSACTION CATG FILE')
        move(w["TRANCATG-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L605-L621 (9500-DATEPARM-CLOSE)
def p_9500_dateparm_close(w):
    # TRACE: COBOL L606-L607 (9500-DATEPARM-CLOSE)
    move(8, w["APPL-RESULT"])
    w.close("DATE-PARMS-FILE")
    # TRACE: COBOL L608-L612 (9500-DATEPARM-CLOSE)
    if w["DATEPARM-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L613-L620 (9500-DATEPARM-CLOSE)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR CLOSING DATE PARM FILE')
        move(w["DATEPARM-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L626-L630 (9999-ABEND-PROGRAM)
def p_9999_abend_program(w):
    # TRACE: COBOL L627-L630 (9999-ABEND-PROGRAM)
    w.display('ABENDING PROGRAM')
    move(0, w["TIMING"])
    move(999, w["ABCODE"])
    w.abend(w["ABCODE"])


# TRACE: COBOL L633-L646 (9910-DISPLAY-IO-STATUS)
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


PROGRAM = Program("CBTRN03C", DATA, [
    procedure_division, p_0550_dateparm_read, p_1000_tranfile_get_next, p_1100_write_transaction_report,
    p_1110_write_page_totals, p_1120_write_account_totals, p_1110_write_grand_totals, p_1120_write_headers,
    p_1111_write_report_rec, p_1120_write_detail, p_0000_tranfile_open, p_0100_reptfile_open, p_0200_cardxref_open,
    p_0300_trantype_open, p_0400_trancatg_open, p_0500_dateparm_open, p_1500_a_lookup_xref, p_1500_b_lookup_trantype,
    p_1500_c_lookup_trancatg, p_9000_tranfile_close, p_9100_reptfile_close, p_9200_cardxref_close, p_9300_trantype_close,
    p_9400_trancatg_close, p_9500_dateparm_close, p_9999_abend_program, p_9910_display_io_status], using=(), files={'TRANSACT-FILE': ('TRANFILE', 'FD-TRANFILE-REC', 'TRANFILE-STATUS'), 'XREF-FILE': ('CARDXREF', 'FD-CARDXREF-REC', 'CARDXREF-STATUS', 'FD-XREF-CARD-NUM', ''), 'TRANTYPE-FILE': ('TRANTYPE', 'FD-TRANTYPE-REC', 'TRANTYPE-STATUS', 'FD-TRAN-TYPE', ''), 'TRANCATG-FILE': ('TRANCATG', 'FD-TRAN-CAT-RECORD', 'TRANCATG-STATUS', 'FD-TRAN-CAT-KEY', ''), 'REPORT-FILE': ('TRANREPT', 'FD-REPTFILE-REC', 'TRANREPT-STATUS'), 'DATE-PARMS-FILE': ('DATEPARM', 'FD-DATEPARM-REC', 'DATEPARM-STATUS')})


def run(files: dict) -> dict:
    return play(PROGRAM, files)
