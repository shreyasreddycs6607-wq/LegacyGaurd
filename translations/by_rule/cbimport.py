"""Python translation of CBIMPORT: Import Customer Data from Branch Migration Export.

Written by rule by runner/cobol2py.py, not by hand and not by an AI: one function per paragraph, one statement per
statement. translations/_machine.py holds what the statements do, and the files. The translations in other
languages are made from this one (runner/polyglot.py)."""
from translations._machine import add, current_date, GoBack, initialize, move, part, play, Program

DATA = r"""
FILE:
01 EXPORT-INPUT-RECORD
    05 FILLER PIC X(27)
    05 EXP-IN-SEQ PIC 9(9) COMP
    05 FILLER PIC X(469)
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
01 CARD-RECORD
    05 CARD-NUM PIC X(16)
    05 CARD-ACCT-ID PIC 9(11)
    05 CARD-CVV-CD PIC 9(03)
    05 CARD-EMBOSSED-NAME PIC X(50)
    05 CARD-EXPIRAION-DATE PIC X(10)
    05 CARD-ACTIVE-STATUS PIC X(01)
    05 FILLER PIC X(59)
01 ERROR-OUTPUT-RECORD PIC X(132)
WORKING:
01 EXPORT-RECORD
    05 EXPORT-REC-TYPE PIC X(1)
    05 EXPORT-TIMESTAMP PIC X(26)
    05 EXPORT-TIMESTAMP-R REDEFINES EXPORT-TIMESTAMP
    10 EXPORT-DATE PIC X(10)
    10 EXPORT-DATE-TIME-SEP PIC X(1)
    10 EXPORT-TIME PIC X(15)
    05 EXPORT-SEQUENCE-NUM PIC 9(9) COMP
    05 EXPORT-BRANCH-ID PIC X(4)
    05 EXPORT-REGION-CODE PIC X(5)
    05 EXPORT-RECORD-DATA PIC X(460)
    05 EXPORT-CUSTOMER-DATA REDEFINES EXPORT-RECORD-DATA
    10 EXP-CUST-ID PIC 9(09) COMP
    10 EXP-CUST-FIRST-NAME PIC X(25)
    10 EXP-CUST-MIDDLE-NAME PIC X(25)
    10 EXP-CUST-LAST-NAME PIC X(25)
    10 EXP-CUST-ADDR-LINES OCCURS 3
    15 EXP-CUST-ADDR-LINE PIC X(50)
    10 EXP-CUST-ADDR-STATE-CD PIC X(02)
    10 EXP-CUST-ADDR-COUNTRY-CD PIC X(03)
    10 EXP-CUST-ADDR-ZIP PIC X(10)
    10 EXP-CUST-PHONE-NUMS OCCURS 2
    15 EXP-CUST-PHONE-NUM PIC X(15)
    10 EXP-CUST-SSN PIC 9(09)
    10 EXP-CUST-GOVT-ISSUED-ID PIC X(20)
    10 EXP-CUST-DOB-YYYY-MM-DD PIC X(10)
    10 EXP-CUST-EFT-ACCOUNT-ID PIC X(10)
    10 EXP-CUST-PRI-CARD-HOLDER-IND PIC X(01)
    10 EXP-CUST-FICO-CREDIT-SCORE PIC 9(03) COMP-3
    10 FILLER PIC X(134)
    05 EXPORT-ACCOUNT-DATA REDEFINES EXPORT-RECORD-DATA
    10 EXP-ACCT-ID PIC 9(11)
    10 EXP-ACCT-ACTIVE-STATUS PIC X(01)
    10 EXP-ACCT-CURR-BAL PIC S9(10)V99 COMP-3
    10 EXP-ACCT-CREDIT-LIMIT PIC S9(10)V99
    10 EXP-ACCT-CASH-CREDIT-LIMIT PIC S9(10)V99 COMP-3
    10 EXP-ACCT-OPEN-DATE PIC X(10)
    10 EXP-ACCT-EXPIRAION-DATE PIC X(10)
    10 EXP-ACCT-REISSUE-DATE PIC X(10)
    10 EXP-ACCT-CURR-CYC-CREDIT PIC S9(10)V99
    10 EXP-ACCT-CURR-CYC-DEBIT PIC S9(10)V99 COMP
    10 EXP-ACCT-ADDR-ZIP PIC X(10)
    10 EXP-ACCT-GROUP-ID PIC X(10)
    10 FILLER PIC X(352)
    05 EXPORT-TRANSACTION-DATA REDEFINES EXPORT-RECORD-DATA
    10 EXP-TRAN-ID PIC X(16)
    10 EXP-TRAN-TYPE-CD PIC X(02)
    10 EXP-TRAN-CAT-CD PIC 9(04)
    10 EXP-TRAN-SOURCE PIC X(10)
    10 EXP-TRAN-DESC PIC X(100)
    10 EXP-TRAN-AMT PIC S9(09)V99 COMP-3
    10 EXP-TRAN-MERCHANT-ID PIC 9(09) COMP
    10 EXP-TRAN-MERCHANT-NAME PIC X(50)
    10 EXP-TRAN-MERCHANT-CITY PIC X(50)
    10 EXP-TRAN-MERCHANT-ZIP PIC X(10)
    10 EXP-TRAN-CARD-NUM PIC X(16)
    10 EXP-TRAN-ORIG-TS PIC X(26)
    10 EXP-TRAN-PROC-TS PIC X(26)
    10 FILLER PIC X(140)
    05 EXPORT-CARD-XREF-DATA REDEFINES EXPORT-RECORD-DATA
    10 EXP-XREF-CARD-NUM PIC X(16)
    10 EXP-XREF-CUST-ID PIC 9(09)
    10 EXP-XREF-ACCT-ID PIC 9(11) COMP
    10 FILLER PIC X(427)
    05 EXPORT-CARD-DATA REDEFINES EXPORT-RECORD-DATA
    10 EXP-CARD-NUM PIC X(16)
    10 EXP-CARD-ACCT-ID PIC 9(11) COMP
    10 EXP-CARD-CVV-CD PIC 9(03) COMP
    10 EXP-CARD-EMBOSSED-NAME PIC X(50)
    10 EXP-CARD-EXPIRAION-DATE PIC X(10)
    10 EXP-CARD-ACTIVE-STATUS PIC X(01)
    10 FILLER PIC X(373)
01 WS-FILE-STATUS-AREA
    05 WS-EXPORT-STATUS PIC X(02)
        88 WS-EXPORT-EOF VALUE '10'
        88 WS-EXPORT-OK VALUE '00'
    05 WS-CUSTOMER-STATUS PIC X(02)
        88 WS-CUSTOMER-OK VALUE '00'
    05 WS-ACCOUNT-STATUS PIC X(02)
        88 WS-ACCOUNT-OK VALUE '00'
    05 WS-XREF-STATUS PIC X(02)
        88 WS-XREF-OK VALUE '00'
    05 WS-TRANSACTION-STATUS PIC X(02)
        88 WS-TRANSACTION-OK VALUE '00'
    05 WS-CARD-STATUS PIC X(02)
        88 WS-CARD-OK VALUE '00'
    05 WS-ERROR-STATUS PIC X(02)
        88 WS-ERROR-OK VALUE '00'
01 WS-IMPORT-CONTROL
    05 WS-IMPORT-DATE PIC X(10)
    05 WS-IMPORT-TIME PIC X(08)
01 WS-IMPORT-STATISTICS
    05 WS-TOTAL-RECORDS-READ PIC 9(09) VALUE 0
    05 WS-CUSTOMER-RECORDS-IMPORTED PIC 9(09) VALUE 0
    05 WS-ACCOUNT-RECORDS-IMPORTED PIC 9(09) VALUE 0
    05 WS-XREF-RECORDS-IMPORTED PIC 9(09) VALUE 0
    05 WS-TRAN-RECORDS-IMPORTED PIC 9(09) VALUE 0
    05 WS-CARD-RECORDS-IMPORTED PIC 9(09) VALUE 0
    05 WS-ERROR-RECORDS-WRITTEN PIC 9(09) VALUE 0
    05 WS-UNKNOWN-RECORD-TYPE-COUNT PIC 9(09) VALUE 0
01 WS-ERROR-RECORD
    05 ERR-TIMESTAMP PIC X(26)
    05 FILLER PIC X(01) VALUE '|'
    05 ERR-RECORD-TYPE PIC X(01)
    05 FILLER PIC X(01) VALUE '|'
    05 ERR-SEQUENCE PIC 9(07)
    05 FILLER PIC X(01) VALUE '|'
    05 ERR-MESSAGE PIC X(50)
    05 FILLER PIC X(43) VALUE SPACES
"""


# TRACE: COBOL L165-L171 (0000-MAIN-PROCESSING)
def p_0000_main_processing(w):
    # TRACE: COBOL L167-L171 (0000-MAIN-PROCESSING)
    w.perform(p_1000_initialize)
    w.perform(p_2000_process_export_file)
    w.perform(p_3000_validate_import)
    w.perform(p_4000_finalize)
    raise GoBack


# TRACE: COBOL L174-L193 (1000-INITIALIZE)
def p_1000_initialize(w):
    # TRACE: COBOL L176-L193 (1000-INITIALIZE)
    w.display('CBIMPORT: Starting Customer Data Import')
    move(part(current_date(), 1, 4), w["WS-IMPORT-DATE"].part(1, 4))
    move('-', w["WS-IMPORT-DATE"].part(5, 1))
    move(part(current_date(), 5, 2), w["WS-IMPORT-DATE"].part(6, 2))
    move('-', w["WS-IMPORT-DATE"].part(8, 1))
    move(part(current_date(), 7, 2), w["WS-IMPORT-DATE"].part(9, 2))
    move(part(current_date(), 9, 2), w["WS-IMPORT-TIME"].part(1, 2))
    move(':', w["WS-IMPORT-TIME"].part(3, 1))
    move(part(current_date(), 11, 2), w["WS-IMPORT-TIME"].part(4, 2))
    move(':', w["WS-IMPORT-TIME"].part(6, 1))
    move(part(current_date(), 13, 2), w["WS-IMPORT-TIME"].part(7, 2))
    w.perform(p_1100_open_files)
    w.display('CBIMPORT: Import Date: ', w["WS-IMPORT-DATE"])
    w.display('CBIMPORT: Import Time: ', w["WS-IMPORT-TIME"])


# TRACE: COBOL L196-L245 (1100-OPEN-FILES)
def p_1100_open_files(w):
    # TRACE: COBOL L198-L198 (1100-OPEN-FILES)
    w.open("EXPORT-INPUT", "INPUT")
    # TRACE: COBOL L199-L203 (1100-OPEN-FILES)
    if not w.on("WS-EXPORT-OK"):
        w.display('ERROR: Cannot open EXPORT-INPUT, Status: ', w["WS-EXPORT-STATUS"])
        w.perform(p_9999_abend_program)
    # TRACE: COBOL L205-L205 (1100-OPEN-FILES)
    w.open("CUSTOMER-OUTPUT", "OUTPUT")
    # TRACE: COBOL L206-L210 (1100-OPEN-FILES)
    if not w.on("WS-CUSTOMER-OK"):
        w.display('ERROR: Cannot open CUSTOMER-OUTPUT, Status: ', w["WS-CUSTOMER-STATUS"])
        w.perform(p_9999_abend_program)
    # TRACE: COBOL L212-L212 (1100-OPEN-FILES)
    w.open("ACCOUNT-OUTPUT", "OUTPUT")
    # TRACE: COBOL L213-L217 (1100-OPEN-FILES)
    if not w.on("WS-ACCOUNT-OK"):
        w.display('ERROR: Cannot open ACCOUNT-OUTPUT, Status: ', w["WS-ACCOUNT-STATUS"])
        w.perform(p_9999_abend_program)
    # TRACE: COBOL L219-L219 (1100-OPEN-FILES)
    w.open("XREF-OUTPUT", "OUTPUT")
    # TRACE: COBOL L220-L224 (1100-OPEN-FILES)
    if not w.on("WS-XREF-OK"):
        w.display('ERROR: Cannot open XREF-OUTPUT, Status: ', w["WS-XREF-STATUS"])
        w.perform(p_9999_abend_program)
    # TRACE: COBOL L226-L226 (1100-OPEN-FILES)
    w.open("TRANSACTION-OUTPUT", "OUTPUT")
    # TRACE: COBOL L227-L231 (1100-OPEN-FILES)
    if not w.on("WS-TRANSACTION-OK"):
        w.display('ERROR: Cannot open TRANSACTION-OUTPUT, Status: ', w["WS-TRANSACTION-STATUS"])
        w.perform(p_9999_abend_program)
    # TRACE: COBOL L233-L233 (1100-OPEN-FILES)
    w.open("CARD-OUTPUT", "OUTPUT")
    # TRACE: COBOL L234-L238 (1100-OPEN-FILES)
    if not w.on("WS-CARD-OK"):
        w.display('ERROR: Cannot open CARD-OUTPUT, Status: ', w["WS-CARD-STATUS"])
        w.perform(p_9999_abend_program)
    # TRACE: COBOL L240-L240 (1100-OPEN-FILES)
    w.open("ERROR-OUTPUT", "OUTPUT")
    # TRACE: COBOL L241-L245 (1100-OPEN-FILES)
    if not w.on("WS-ERROR-OK"):
        w.display('ERROR: Cannot open ERROR-OUTPUT, Status: ', w["WS-ERROR-STATUS"])
        w.perform(p_9999_abend_program)


# TRACE: COBOL L248-L256 (2000-PROCESS-EXPORT-FILE)
def p_2000_process_export_file(w):
    # TRACE: COBOL L250-L250 (2000-PROCESS-EXPORT-FILE)
    w.perform(p_2100_read_export_record)
    # TRACE: COBOL L252-L256 (2000-PROCESS-EXPORT-FILE)
    while not (w.on("WS-EXPORT-EOF")):
        add(1, w["WS-TOTAL-RECORDS-READ"])
        w.perform(p_2200_process_record_by_type)
        w.perform(p_2100_read_export_record)


# TRACE: COBOL L259-L267 (2100-READ-EXPORT-RECORD)
def p_2100_read_export_record(w):
    # TRACE: COBOL L261-L261 (2100-READ-EXPORT-RECORD)
    w.read("EXPORT-INPUT", w["EXPORT-RECORD"])
    # TRACE: COBOL L263-L267 (2100-READ-EXPORT-RECORD)
    if not w.on("WS-EXPORT-OK") and not w.on("WS-EXPORT-EOF"):
        w.display('ERROR: Reading EXPORT-INPUT, Status: ', w["WS-EXPORT-STATUS"])
        w.perform(p_9999_abend_program)


# TRACE: COBOL L270-L285 (2200-PROCESS-RECORD-BY-TYPE)
def p_2200_process_record_by_type(w):
    if w["EXPORT-REC-TYPE"] == 'C':
        w.perform(p_2300_process_customer_record)
    elif w["EXPORT-REC-TYPE"] == 'A':
        w.perform(p_2400_process_account_record)
    elif w["EXPORT-REC-TYPE"] == 'X':
        w.perform(p_2500_process_xref_record)
    elif w["EXPORT-REC-TYPE"] == 'T':
        w.perform(p_2600_process_tran_record)
    elif w["EXPORT-REC-TYPE"] == 'D':
        w.perform(p_2650_process_card_record)
    else:
        w.perform(p_2700_process_unknown_record)


# TRACE: COBOL L288-L320 (2300-PROCESS-CUSTOMER-RECORD)
def p_2300_process_customer_record(w):
    # TRACE: COBOL L290-L312 (2300-PROCESS-CUSTOMER-RECORD)
    initialize(w["CUSTOMER-RECORD"])
    move(w["EXP-CUST-ID"], w["CUST-ID"])
    move(w["EXP-CUST-FIRST-NAME"], w["CUST-FIRST-NAME"])
    move(w["EXP-CUST-MIDDLE-NAME"], w["CUST-MIDDLE-NAME"])
    move(w["EXP-CUST-LAST-NAME"], w["CUST-LAST-NAME"])
    move(w["EXP-CUST-ADDR-LINE", 1], w["CUST-ADDR-LINE-1"])
    move(w["EXP-CUST-ADDR-LINE", 2], w["CUST-ADDR-LINE-2"])
    move(w["EXP-CUST-ADDR-LINE", 3], w["CUST-ADDR-LINE-3"])
    move(w["EXP-CUST-ADDR-STATE-CD"], w["CUST-ADDR-STATE-CD"])
    move(w["EXP-CUST-ADDR-COUNTRY-CD"], w["CUST-ADDR-COUNTRY-CD"])
    move(w["EXP-CUST-ADDR-ZIP"], w["CUST-ADDR-ZIP"])
    move(w["EXP-CUST-PHONE-NUM", 1], w["CUST-PHONE-NUM-1"])
    move(w["EXP-CUST-PHONE-NUM", 2], w["CUST-PHONE-NUM-2"])
    move(w["EXP-CUST-SSN"], w["CUST-SSN"])
    move(w["EXP-CUST-GOVT-ISSUED-ID"], w["CUST-GOVT-ISSUED-ID"])
    move(w["EXP-CUST-DOB-YYYY-MM-DD"], w["CUST-DOB-YYYY-MM-DD"])
    move(w["EXP-CUST-EFT-ACCOUNT-ID"], w["CUST-EFT-ACCOUNT-ID"])
    move(w["EXP-CUST-PRI-CARD-HOLDER-IND"], w["CUST-PRI-CARD-HOLDER-IND"])
    move(w["EXP-CUST-FICO-CREDIT-SCORE"], w["CUST-FICO-CREDIT-SCORE"])
    w.write("CUSTOMER-OUTPUT")
    # TRACE: COBOL L314-L318 (2300-PROCESS-CUSTOMER-RECORD)
    if not w.on("WS-CUSTOMER-OK"):
        w.display('ERROR: Writing customer record, Status: ', w["WS-CUSTOMER-STATUS"])
        w.perform(p_9999_abend_program)
    # TRACE: COBOL L320-L320 (2300-PROCESS-CUSTOMER-RECORD)
    add(1, w["WS-CUSTOMER-RECORDS-IMPORTED"])


# TRACE: COBOL L323-L349 (2400-PROCESS-ACCOUNT-RECORD)
def p_2400_process_account_record(w):
    # TRACE: COBOL L325-L341 (2400-PROCESS-ACCOUNT-RECORD)
    initialize(w["ACCOUNT-RECORD"])
    move(w["EXP-ACCT-ID"], w["ACCT-ID"])
    move(w["EXP-ACCT-ACTIVE-STATUS"], w["ACCT-ACTIVE-STATUS"])
    move(w["EXP-ACCT-CURR-BAL"], w["ACCT-CURR-BAL"])
    move(w["EXP-ACCT-CREDIT-LIMIT"], w["ACCT-CREDIT-LIMIT"])
    move(w["EXP-ACCT-CASH-CREDIT-LIMIT"], w["ACCT-CASH-CREDIT-LIMIT"])
    move(w["EXP-ACCT-OPEN-DATE"], w["ACCT-OPEN-DATE"])
    move(w["EXP-ACCT-EXPIRAION-DATE"], w["ACCT-EXPIRAION-DATE"])
    move(w["EXP-ACCT-REISSUE-DATE"], w["ACCT-REISSUE-DATE"])
    move(w["EXP-ACCT-CURR-CYC-CREDIT"], w["ACCT-CURR-CYC-CREDIT"])
    move(w["EXP-ACCT-CURR-CYC-DEBIT"], w["ACCT-CURR-CYC-DEBIT"])
    move(w["EXP-ACCT-ADDR-ZIP"], w["ACCT-ADDR-ZIP"])
    move(w["EXP-ACCT-GROUP-ID"], w["ACCT-GROUP-ID"])
    w.write("ACCOUNT-OUTPUT")
    # TRACE: COBOL L343-L347 (2400-PROCESS-ACCOUNT-RECORD)
    if not w.on("WS-ACCOUNT-OK"):
        w.display('ERROR: Writing account record, Status: ', w["WS-ACCOUNT-STATUS"])
        w.perform(p_9999_abend_program)
    # TRACE: COBOL L349-L349 (2400-PROCESS-ACCOUNT-RECORD)
    add(1, w["WS-ACCOUNT-RECORDS-IMPORTED"])


# TRACE: COBOL L352-L369 (2500-PROCESS-XREF-RECORD)
def p_2500_process_xref_record(w):
    # TRACE: COBOL L354-L361 (2500-PROCESS-XREF-RECORD)
    initialize(w["CARD-XREF-RECORD"])
    move(w["EXP-XREF-CARD-NUM"], w["XREF-CARD-NUM"])
    move(w["EXP-XREF-CUST-ID"], w["XREF-CUST-ID"])
    move(w["EXP-XREF-ACCT-ID"], w["XREF-ACCT-ID"])
    w.write("XREF-OUTPUT")
    # TRACE: COBOL L363-L367 (2500-PROCESS-XREF-RECORD)
    if not w.on("WS-XREF-OK"):
        w.display('ERROR: Writing xref record, Status: ', w["WS-XREF-STATUS"])
        w.perform(p_9999_abend_program)
    # TRACE: COBOL L369-L369 (2500-PROCESS-XREF-RECORD)
    add(1, w["WS-XREF-RECORDS-IMPORTED"])


# TRACE: COBOL L372-L399 (2600-PROCESS-TRAN-RECORD)
def p_2600_process_tran_record(w):
    # TRACE: COBOL L374-L391 (2600-PROCESS-TRAN-RECORD)
    initialize(w["TRAN-RECORD"])
    move(w["EXP-TRAN-ID"], w["TRAN-ID"])
    move(w["EXP-TRAN-TYPE-CD"], w["TRAN-TYPE-CD"])
    move(w["EXP-TRAN-CAT-CD"], w["TRAN-CAT-CD"])
    move(w["EXP-TRAN-SOURCE"], w["TRAN-SOURCE"])
    move(w["EXP-TRAN-DESC"], w["TRAN-DESC"])
    move(w["EXP-TRAN-AMT"], w["TRAN-AMT"])
    move(w["EXP-TRAN-MERCHANT-ID"], w["TRAN-MERCHANT-ID"])
    move(w["EXP-TRAN-MERCHANT-NAME"], w["TRAN-MERCHANT-NAME"])
    move(w["EXP-TRAN-MERCHANT-CITY"], w["TRAN-MERCHANT-CITY"])
    move(w["EXP-TRAN-MERCHANT-ZIP"], w["TRAN-MERCHANT-ZIP"])
    move(w["EXP-TRAN-CARD-NUM"], w["TRAN-CARD-NUM"])
    move(w["EXP-TRAN-ORIG-TS"], w["TRAN-ORIG-TS"])
    move(w["EXP-TRAN-PROC-TS"], w["TRAN-PROC-TS"])
    w.write("TRANSACTION-OUTPUT")
    # TRACE: COBOL L393-L397 (2600-PROCESS-TRAN-RECORD)
    if not w.on("WS-TRANSACTION-OK"):
        w.display('ERROR: Writing transaction record, Status: ', w["WS-TRANSACTION-STATUS"])
        w.perform(p_9999_abend_program)
    # TRACE: COBOL L399-L399 (2600-PROCESS-TRAN-RECORD)
    add(1, w["WS-TRAN-RECORDS-IMPORTED"])


# TRACE: COBOL L402-L422 (2650-PROCESS-CARD-RECORD)
def p_2650_process_card_record(w):
    # TRACE: COBOL L404-L414 (2650-PROCESS-CARD-RECORD)
    initialize(w["CARD-RECORD"])
    move(w["EXP-CARD-NUM"], w["CARD-NUM"])
    move(w["EXP-CARD-ACCT-ID"], w["CARD-ACCT-ID"])
    move(w["EXP-CARD-CVV-CD"], w["CARD-CVV-CD"])
    move(w["EXP-CARD-EMBOSSED-NAME"], w["CARD-EMBOSSED-NAME"])
    move(w["EXP-CARD-EXPIRAION-DATE"], w["CARD-EXPIRAION-DATE"])
    move(w["EXP-CARD-ACTIVE-STATUS"], w["CARD-ACTIVE-STATUS"])
    w.write("CARD-OUTPUT")
    # TRACE: COBOL L416-L420 (2650-PROCESS-CARD-RECORD)
    if not w.on("WS-CARD-OK"):
        w.display('ERROR: Writing card record, Status: ', w["WS-CARD-STATUS"])
        w.perform(p_9999_abend_program)
    # TRACE: COBOL L422-L422 (2650-PROCESS-CARD-RECORD)
    add(1, w["WS-CARD-RECORDS-IMPORTED"])


# TRACE: COBOL L425-L434 (2700-PROCESS-UNKNOWN-RECORD)
def p_2700_process_unknown_record(w):
    # TRACE: COBOL L427-L434 (2700-PROCESS-UNKNOWN-RECORD)
    add(1, w["WS-UNKNOWN-RECORD-TYPE-COUNT"])
    move(current_date(), w["ERR-TIMESTAMP"])
    move(w["EXPORT-REC-TYPE"], w["ERR-RECORD-TYPE"])
    move(w["EXPORT-SEQUENCE-NUM"], w["ERR-SEQUENCE"])
    move('Unknown record type encountered', w["ERR-MESSAGE"])
    w.perform(p_2750_write_error)


# TRACE: COBOL L437-L446 (2750-WRITE-ERROR)
def p_2750_write_error(w):
    # TRACE: COBOL L439-L446 (2750-WRITE-ERROR)
    move(w["WS-ERROR-RECORD"], w["ERROR-OUTPUT-RECORD"])
    w.write("ERROR-OUTPUT")
    if not w.on("WS-ERROR-OK"):
        w.display('ERROR: Writing error record, Status: ', w["WS-ERROR-STATUS"])
    add(1, w["WS-ERROR-RECORDS-WRITTEN"])


# TRACE: COBOL L449-L452 (3000-VALIDATE-IMPORT)
def p_3000_validate_import(w):
    # TRACE: COBOL L451-L452 (3000-VALIDATE-IMPORT)
    w.display('CBIMPORT: Import validation completed')
    w.display('CBIMPORT: No validation errors detected')


# TRACE: COBOL L455-L478 (4000-FINALIZE)
def p_4000_finalize(w):
    # TRACE: COBOL L457-L478 (4000-FINALIZE)
    w.close("EXPORT-INPUT")
    w.close("CUSTOMER-OUTPUT")
    w.close("ACCOUNT-OUTPUT")
    w.close("XREF-OUTPUT")
    w.close("TRANSACTION-OUTPUT")
    w.close("CARD-OUTPUT")
    w.close("ERROR-OUTPUT")
    w.display('CBIMPORT: Import completed')
    w.display('CBIMPORT: Total Records Read: ', w["WS-TOTAL-RECORDS-READ"])
    w.display('CBIMPORT: Customers Imported: ', w["WS-CUSTOMER-RECORDS-IMPORTED"])
    w.display('CBIMPORT: Accounts Imported: ', w["WS-ACCOUNT-RECORDS-IMPORTED"])
    w.display('CBIMPORT: XRefs Imported: ', w["WS-XREF-RECORDS-IMPORTED"])
    w.display('CBIMPORT: Transactions Imported: ', w["WS-TRAN-RECORDS-IMPORTED"])
    w.display('CBIMPORT: Cards Imported: ', w["WS-CARD-RECORDS-IMPORTED"])
    w.display('CBIMPORT: Errors Written: ', w["WS-ERROR-RECORDS-WRITTEN"])
    w.display('CBIMPORT: Unknown Record Types: ', w["WS-UNKNOWN-RECORD-TYPE-COUNT"])


# TRACE: COBOL L481-L484 (9999-ABEND-PROGRAM)
def p_9999_abend_program(w):
    # TRACE: COBOL L483-L484 (9999-ABEND-PROGRAM)
    w.display('CBIMPORT: ABENDING PROGRAM')
    w.abend()


PROGRAM = Program("CBIMPORT", DATA, [
    p_0000_main_processing, p_1000_initialize, p_1100_open_files, p_2000_process_export_file, p_2100_read_export_record,
    p_2200_process_record_by_type, p_2300_process_customer_record, p_2400_process_account_record, p_2500_process_xref_record,
    p_2600_process_tran_record, p_2650_process_card_record, p_2700_process_unknown_record, p_2750_write_error,
    p_3000_validate_import, p_4000_finalize, p_9999_abend_program], using=(), files={'EXPORT-INPUT': ('EXPFILE', 'EXPORT-INPUT-RECORD', 'WS-EXPORT-STATUS'), 'CUSTOMER-OUTPUT': ('CUSTOUT', 'CUSTOMER-RECORD', 'WS-CUSTOMER-STATUS'), 'ACCOUNT-OUTPUT': ('ACCTOUT', 'ACCOUNT-RECORD', 'WS-ACCOUNT-STATUS'), 'XREF-OUTPUT': ('XREFOUT', 'CARD-XREF-RECORD', 'WS-XREF-STATUS'), 'TRANSACTION-OUTPUT': ('TRNXOUT', 'TRAN-RECORD', 'WS-TRANSACTION-STATUS'), 'CARD-OUTPUT': ('CARDOUT', 'CARD-RECORD', 'WS-CARD-STATUS'), 'ERROR-OUTPUT': ('ERROUT', 'ERROR-OUTPUT-RECORD', 'WS-ERROR-STATUS')})


def run(files: dict) -> dict:
    return play(PROGRAM, files)
