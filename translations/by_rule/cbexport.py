"""Python translation of CBEXPORT: Export Customer Data for Branch Migration.

Written by rule by runner/cobol2py.py, not by hand and not by an AI: one function per paragraph, one statement per
statement. translations/_machine.py holds what the statements do, and the files. The translations in other
languages are made from this one (runner/polyglot.py)."""
from translations._machine import add, GoBack, initialize, move, play, Program, string_into

DATA = r"""
FILE:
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
01 EXPORT-OUTPUT-RECORD
    05 FILLER PIC X(27)
    05 EXP-OUT-SEQ PIC 9(9) COMP
    05 FILLER PIC X(469)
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
    05 WS-CUSTOMER-STATUS PIC X(02)
        88 WS-CUSTOMER-EOF VALUE '10'
        88 WS-CUSTOMER-OK VALUE '00'
    05 WS-ACCOUNT-STATUS PIC X(02)
        88 WS-ACCOUNT-EOF VALUE '10'
        88 WS-ACCOUNT-OK VALUE '00'
    05 WS-XREF-STATUS PIC X(02)
        88 WS-XREF-EOF VALUE '10'
        88 WS-XREF-OK VALUE '00'
    05 WS-TRANSACTION-STATUS PIC X(02)
        88 WS-TRANSACTION-EOF VALUE '10'
        88 WS-TRANSACTION-OK VALUE '00'
    05 WS-CARD-STATUS PIC X(02)
        88 WS-CARD-EOF VALUE '10'
        88 WS-CARD-OK VALUE '00'
    05 WS-EXPORT-STATUS PIC X(02)
        88 WS-EXPORT-OK VALUE '00'
01 WS-EXPORT-CONTROL
    05 WS-EXPORT-DATE PIC X(10)
    05 WS-EXPORT-TIME PIC X(08)
    05 WS-FORMATTED-TIMESTAMP PIC X(26)
    05 WS-SEQUENCE-COUNTER PIC 9(09) VALUE 0
01 WS-TIMESTAMP-FIELDS
    05 WS-CURRENT-DATE
    10 WS-CURR-YEAR PIC 9(04)
    10 WS-CURR-MONTH PIC 9(02)
    10 WS-CURR-DAY PIC 9(02)
    05 WS-CURRENT-TIME
    10 WS-CURR-HOUR PIC 9(02)
    10 WS-CURR-MINUTE PIC 9(02)
    10 WS-CURR-SECOND PIC 9(02)
    10 WS-CURR-HUNDREDTH PIC 9(02)
01 WS-EXPORT-STATISTICS
    05 WS-CUSTOMER-RECORDS-EXPORTED PIC 9(09) VALUE 0
    05 WS-ACCOUNT-RECORDS-EXPORTED PIC 9(09) VALUE 0
    05 WS-XREF-RECORDS-EXPORTED PIC 9(09) VALUE 0
    05 WS-TRAN-RECORDS-EXPORTED PIC 9(09) VALUE 0
    05 WS-CARD-RECORDS-EXPORTED PIC 9(09) VALUE 0
    05 WS-TOTAL-RECORDS-EXPORTED PIC 9(09) VALUE 0
"""


# TRACE: COBOL L149-L158 (0000-MAIN-PROCESSING)
def p_0000_main_processing(w):
    # TRACE: COBOL L151-L158 (0000-MAIN-PROCESSING)
    w.perform(p_1000_initialize)
    w.perform(p_2000_export_customers)
    w.perform(p_3000_export_accounts)
    w.perform(p_4000_export_xrefs)
    w.perform(p_5000_export_transactions)
    w.perform(p_5500_export_cards)
    w.perform(p_6000_finalize)
    raise GoBack


# TRACE: COBOL L161-L169 (1000-INITIALIZE)
def p_1000_initialize(w):
    # TRACE: COBOL L163-L169 (1000-INITIALIZE)
    w.display('CBEXPORT: Starting Customer Data Export')
    w.perform(p_1050_generate_timestamp)
    w.perform(p_1100_open_files)
    w.display('CBEXPORT: Export Date: ', w["WS-EXPORT-DATE"])
    w.display('CBEXPORT: Export Time: ', w["WS-EXPORT-TIME"])


# TRACE: COBOL L172-L195 (1050-GENERATE-TIMESTAMP)
def p_1050_generate_timestamp(w):
    # TRACE: COBOL L175-L194 (1050-GENERATE-TIMESTAMP)
    w.accept(w["WS-CURRENT-DATE"], "DATE YYYYMMDD")
    w.accept(w["WS-CURRENT-TIME"], "TIME")
    string_into(w["WS-EXPORT-DATE"], w["WS-CURR-YEAR"], '-', w["WS-CURR-MONTH"], '-', w["WS-CURR-DAY"])
    string_into(w["WS-EXPORT-TIME"], w["WS-CURR-HOUR"], ':', w["WS-CURR-MINUTE"], ':', w["WS-CURR-SECOND"])
    string_into(w["WS-FORMATTED-TIMESTAMP"], w["WS-EXPORT-DATE"], ' ', w["WS-EXPORT-TIME"], '.00')


# TRACE: COBOL L198-L240 (1100-OPEN-FILES)
def p_1100_open_files(w):
    # TRACE: COBOL L200-L200 (1100-OPEN-FILES)
    w.open("CUSTOMER-INPUT", "INPUT")
    # TRACE: COBOL L201-L205 (1100-OPEN-FILES)
    if not w.on("WS-CUSTOMER-OK"):
        w.display('ERROR: Cannot open CUSTOMER-INPUT, Status: ', w["WS-CUSTOMER-STATUS"])
        w.perform(p_9999_abend_program)
    # TRACE: COBOL L207-L207 (1100-OPEN-FILES)
    w.open("ACCOUNT-INPUT", "INPUT")
    # TRACE: COBOL L208-L212 (1100-OPEN-FILES)
    if not w.on("WS-ACCOUNT-OK"):
        w.display('ERROR: Cannot open ACCOUNT-INPUT, Status: ', w["WS-ACCOUNT-STATUS"])
        w.perform(p_9999_abend_program)
    # TRACE: COBOL L214-L214 (1100-OPEN-FILES)
    w.open("XREF-INPUT", "INPUT")
    # TRACE: COBOL L215-L219 (1100-OPEN-FILES)
    if not w.on("WS-XREF-OK"):
        w.display('ERROR: Cannot open XREF-INPUT, Status: ', w["WS-XREF-STATUS"])
        w.perform(p_9999_abend_program)
    # TRACE: COBOL L221-L221 (1100-OPEN-FILES)
    w.open("TRANSACTION-INPUT", "INPUT")
    # TRACE: COBOL L222-L226 (1100-OPEN-FILES)
    if not w.on("WS-TRANSACTION-OK"):
        w.display('ERROR: Cannot open TRANSACTION-INPUT, Status: ', w["WS-TRANSACTION-STATUS"])
        w.perform(p_9999_abend_program)
    # TRACE: COBOL L228-L228 (1100-OPEN-FILES)
    w.open("CARD-INPUT", "INPUT")
    # TRACE: COBOL L229-L233 (1100-OPEN-FILES)
    if not w.on("WS-CARD-OK"):
        w.display('ERROR: Cannot open CARD-INPUT, Status: ', w["WS-CARD-STATUS"])
        w.perform(p_9999_abend_program)
    # TRACE: COBOL L235-L235 (1100-OPEN-FILES)
    w.open("EXPORT-OUTPUT", "OUTPUT")
    # TRACE: COBOL L236-L240 (1100-OPEN-FILES)
    if not w.on("WS-EXPORT-OK"):
        w.display('ERROR: Cannot open EXPORT-OUTPUT, Status: ', w["WS-EXPORT-STATUS"])
        w.perform(p_9999_abend_program)


# TRACE: COBOL L243-L255 (2000-EXPORT-CUSTOMERS)
def p_2000_export_customers(w):
    # TRACE: COBOL L245-L247 (2000-EXPORT-CUSTOMERS)
    w.display('CBEXPORT: Processing customer records')
    w.perform(p_2100_read_customer_record)
    # TRACE: COBOL L249-L252 (2000-EXPORT-CUSTOMERS)
    while not (w.on("WS-CUSTOMER-EOF")):
        w.perform(p_2200_create_customer_exp_rec)
        w.perform(p_2100_read_customer_record)
    # TRACE: COBOL L254-L255 (2000-EXPORT-CUSTOMERS)
    w.display('CBEXPORT: Customers exported: ', w["WS-CUSTOMER-RECORDS-EXPORTED"])


# TRACE: COBOL L258-L266 (2100-READ-CUSTOMER-RECORD)
def p_2100_read_customer_record(w):
    # TRACE: COBOL L260-L260 (2100-READ-CUSTOMER-RECORD)
    w.read("CUSTOMER-INPUT")
    # TRACE: COBOL L262-L266 (2100-READ-CUSTOMER-RECORD)
    if not w.on("WS-CUSTOMER-OK") and not w.on("WS-CUSTOMER-EOF"):
        w.display('ERROR: Reading CUSTOMER-INPUT, Status: ', w["WS-CUSTOMER-STATUS"])
        w.perform(p_9999_abend_program)


# TRACE: COBOL L269-L310 (2200-CREATE-CUSTOMER-EXP-REC)
def p_2200_create_customer_exp_rec(w):
    # TRACE: COBOL L271-L301 (2200-CREATE-CUSTOMER-EXP-REC)
    initialize(w["EXPORT-RECORD"])
    move('C', w["EXPORT-REC-TYPE"])
    move(w["WS-FORMATTED-TIMESTAMP"], w["EXPORT-TIMESTAMP"])
    add(1, w["WS-SEQUENCE-COUNTER"])
    move(w["WS-SEQUENCE-COUNTER"], w["EXPORT-SEQUENCE-NUM"])
    move('0001', w["EXPORT-BRANCH-ID"])
    move('NORTH', w["EXPORT-REGION-CODE"])
    move(w["CUST-ID"], w["EXP-CUST-ID"])
    move(w["CUST-FIRST-NAME"], w["EXP-CUST-FIRST-NAME"])
    move(w["CUST-MIDDLE-NAME"], w["EXP-CUST-MIDDLE-NAME"])
    move(w["CUST-LAST-NAME"], w["EXP-CUST-LAST-NAME"])
    move(w["CUST-ADDR-LINE-1"], w["EXP-CUST-ADDR-LINE", 1])
    move(w["CUST-ADDR-LINE-2"], w["EXP-CUST-ADDR-LINE", 2])
    move(w["CUST-ADDR-LINE-3"], w["EXP-CUST-ADDR-LINE", 3])
    move(w["CUST-ADDR-STATE-CD"], w["EXP-CUST-ADDR-STATE-CD"])
    move(w["CUST-ADDR-COUNTRY-CD"], w["EXP-CUST-ADDR-COUNTRY-CD"])
    move(w["CUST-ADDR-ZIP"], w["EXP-CUST-ADDR-ZIP"])
    move(w["CUST-PHONE-NUM-1"], w["EXP-CUST-PHONE-NUM", 1])
    move(w["CUST-PHONE-NUM-2"], w["EXP-CUST-PHONE-NUM", 2])
    move(w["CUST-SSN"], w["EXP-CUST-SSN"])
    move(w["CUST-GOVT-ISSUED-ID"], w["EXP-CUST-GOVT-ISSUED-ID"])
    move(w["CUST-DOB-YYYY-MM-DD"], w["EXP-CUST-DOB-YYYY-MM-DD"])
    move(w["CUST-EFT-ACCOUNT-ID"], w["EXP-CUST-EFT-ACCOUNT-ID"])
    move(w["CUST-PRI-CARD-HOLDER-IND"], w["EXP-CUST-PRI-CARD-HOLDER-IND"])
    move(w["CUST-FICO-CREDIT-SCORE"], w["EXP-CUST-FICO-CREDIT-SCORE"])
    move(w["EXPORT-RECORD"], w["EXPORT-OUTPUT-RECORD"])
    w.write("EXPORT-OUTPUT")
    # TRACE: COBOL L303-L307 (2200-CREATE-CUSTOMER-EXP-REC)
    if not w.on("WS-EXPORT-OK"):
        w.display('ERROR: Writing export record, Status: ', w["WS-EXPORT-STATUS"])
        w.perform(p_9999_abend_program)
    # TRACE: COBOL L309-L310 (2200-CREATE-CUSTOMER-EXP-REC)
    add(1, w["WS-CUSTOMER-RECORDS-EXPORTED"])
    add(1, w["WS-TOTAL-RECORDS-EXPORTED"])


# TRACE: COBOL L312-L324 (3000-EXPORT-ACCOUNTS)
def p_3000_export_accounts(w):
    # TRACE: COBOL L314-L316 (3000-EXPORT-ACCOUNTS)
    w.display('CBEXPORT: Processing account records')
    w.perform(p_3100_read_account_record)
    # TRACE: COBOL L318-L321 (3000-EXPORT-ACCOUNTS)
    while not (w.on("WS-ACCOUNT-EOF")):
        w.perform(p_3200_create_account_exp_rec)
        w.perform(p_3100_read_account_record)
    # TRACE: COBOL L323-L324 (3000-EXPORT-ACCOUNTS)
    w.display('CBEXPORT: Accounts exported: ', w["WS-ACCOUNT-RECORDS-EXPORTED"])


# TRACE: COBOL L327-L335 (3100-READ-ACCOUNT-RECORD)
def p_3100_read_account_record(w):
    # TRACE: COBOL L329-L329 (3100-READ-ACCOUNT-RECORD)
    w.read("ACCOUNT-INPUT")
    # TRACE: COBOL L331-L335 (3100-READ-ACCOUNT-RECORD)
    if not w.on("WS-ACCOUNT-OK") and not w.on("WS-ACCOUNT-EOF"):
        w.display('ERROR: Reading ACCOUNT-INPUT, Status: ', w["WS-ACCOUNT-STATUS"])
        w.perform(p_9999_abend_program)


# TRACE: COBOL L338-L373 (3200-CREATE-ACCOUNT-EXP-REC)
def p_3200_create_account_exp_rec(w):
    # TRACE: COBOL L340-L364 (3200-CREATE-ACCOUNT-EXP-REC)
    initialize(w["EXPORT-RECORD"])
    move('A', w["EXPORT-REC-TYPE"])
    move(w["WS-FORMATTED-TIMESTAMP"], w["EXPORT-TIMESTAMP"])
    add(1, w["WS-SEQUENCE-COUNTER"])
    move(w["WS-SEQUENCE-COUNTER"], w["EXPORT-SEQUENCE-NUM"])
    move('0001', w["EXPORT-BRANCH-ID"])
    move('NORTH', w["EXPORT-REGION-CODE"])
    move(w["ACCT-ID"], w["EXP-ACCT-ID"])
    move(w["ACCT-ACTIVE-STATUS"], w["EXP-ACCT-ACTIVE-STATUS"])
    move(w["ACCT-CURR-BAL"], w["EXP-ACCT-CURR-BAL"])
    move(w["ACCT-CREDIT-LIMIT"], w["EXP-ACCT-CREDIT-LIMIT"])
    move(w["ACCT-CASH-CREDIT-LIMIT"], w["EXP-ACCT-CASH-CREDIT-LIMIT"])
    move(w["ACCT-OPEN-DATE"], w["EXP-ACCT-OPEN-DATE"])
    move(w["ACCT-EXPIRAION-DATE"], w["EXP-ACCT-EXPIRAION-DATE"])
    move(w["ACCT-REISSUE-DATE"], w["EXP-ACCT-REISSUE-DATE"])
    move(w["ACCT-CURR-CYC-CREDIT"], w["EXP-ACCT-CURR-CYC-CREDIT"])
    move(w["ACCT-CURR-CYC-DEBIT"], w["EXP-ACCT-CURR-CYC-DEBIT"])
    move(w["ACCT-ADDR-ZIP"], w["EXP-ACCT-ADDR-ZIP"])
    move(w["ACCT-GROUP-ID"], w["EXP-ACCT-GROUP-ID"])
    move(w["EXPORT-RECORD"], w["EXPORT-OUTPUT-RECORD"])
    w.write("EXPORT-OUTPUT")
    # TRACE: COBOL L366-L370 (3200-CREATE-ACCOUNT-EXP-REC)
    if not w.on("WS-EXPORT-OK"):
        w.display('ERROR: Writing export record, Status: ', w["WS-EXPORT-STATUS"])
        w.perform(p_9999_abend_program)
    # TRACE: COBOL L372-L373 (3200-CREATE-ACCOUNT-EXP-REC)
    add(1, w["WS-ACCOUNT-RECORDS-EXPORTED"])
    add(1, w["WS-TOTAL-RECORDS-EXPORTED"])


# TRACE: COBOL L376-L388 (4000-EXPORT-XREFS)
def p_4000_export_xrefs(w):
    # TRACE: COBOL L378-L380 (4000-EXPORT-XREFS)
    w.display('CBEXPORT: Processing cross-reference records')
    w.perform(p_4100_read_xref_record)
    # TRACE: COBOL L382-L385 (4000-EXPORT-XREFS)
    while not (w.on("WS-XREF-EOF")):
        w.perform(p_4200_create_xref_export_record)
        w.perform(p_4100_read_xref_record)
    # TRACE: COBOL L387-L388 (4000-EXPORT-XREFS)
    w.display('CBEXPORT: Cross-references exported: ', w["WS-XREF-RECORDS-EXPORTED"])


# TRACE: COBOL L391-L399 (4100-READ-XREF-RECORD)
def p_4100_read_xref_record(w):
    # TRACE: COBOL L393-L393 (4100-READ-XREF-RECORD)
    w.read("XREF-INPUT")
    # TRACE: COBOL L395-L399 (4100-READ-XREF-RECORD)
    if not w.on("WS-XREF-OK") and not w.on("WS-XREF-EOF"):
        w.display('ERROR: Reading XREF-INPUT, Status: ', w["WS-XREF-STATUS"])
        w.perform(p_9999_abend_program)


# TRACE: COBOL L402-L428 (4200-CREATE-XREF-EXPORT-RECORD)
def p_4200_create_xref_export_record(w):
    # TRACE: COBOL L404-L419 (4200-CREATE-XREF-EXPORT-RECORD)
    initialize(w["EXPORT-RECORD"])
    move('X', w["EXPORT-REC-TYPE"])
    move(w["WS-FORMATTED-TIMESTAMP"], w["EXPORT-TIMESTAMP"])
    add(1, w["WS-SEQUENCE-COUNTER"])
    move(w["WS-SEQUENCE-COUNTER"], w["EXPORT-SEQUENCE-NUM"])
    move('0001', w["EXPORT-BRANCH-ID"])
    move('NORTH', w["EXPORT-REGION-CODE"])
    move(w["XREF-CARD-NUM"], w["EXP-XREF-CARD-NUM"])
    move(w["XREF-CUST-ID"], w["EXP-XREF-CUST-ID"])
    move(w["XREF-ACCT-ID"], w["EXP-XREF-ACCT-ID"])
    move(w["EXPORT-RECORD"], w["EXPORT-OUTPUT-RECORD"])
    w.write("EXPORT-OUTPUT")
    # TRACE: COBOL L421-L425 (4200-CREATE-XREF-EXPORT-RECORD)
    if not w.on("WS-EXPORT-OK"):
        w.display('ERROR: Writing export record, Status: ', w["WS-EXPORT-STATUS"])
        w.perform(p_9999_abend_program)
    # TRACE: COBOL L427-L428 (4200-CREATE-XREF-EXPORT-RECORD)
    add(1, w["WS-XREF-RECORDS-EXPORTED"])
    add(1, w["WS-TOTAL-RECORDS-EXPORTED"])


# TRACE: COBOL L431-L443 (5000-EXPORT-TRANSACTIONS)
def p_5000_export_transactions(w):
    # TRACE: COBOL L433-L435 (5000-EXPORT-TRANSACTIONS)
    w.display('CBEXPORT: Processing transaction records')
    w.perform(p_5100_read_transaction_record)
    # TRACE: COBOL L437-L440 (5000-EXPORT-TRANSACTIONS)
    while not (w.on("WS-TRANSACTION-EOF")):
        w.perform(p_5200_create_tran_exp_rec)
        w.perform(p_5100_read_transaction_record)
    # TRACE: COBOL L442-L443 (5000-EXPORT-TRANSACTIONS)
    w.display('CBEXPORT: Transactions exported: ', w["WS-TRAN-RECORDS-EXPORTED"])


# TRACE: COBOL L446-L454 (5100-READ-TRANSACTION-RECORD)
def p_5100_read_transaction_record(w):
    # TRACE: COBOL L448-L448 (5100-READ-TRANSACTION-RECORD)
    w.read("TRANSACTION-INPUT")
    # TRACE: COBOL L450-L454 (5100-READ-TRANSACTION-RECORD)
    if not w.on("WS-TRANSACTION-OK") and not w.on("WS-TRANSACTION-EOF"):
        w.display('ERROR: Reading TRANSACTION-INPUT, Status: ', w["WS-TRANSACTION-STATUS"])
        w.perform(p_9999_abend_program)


# TRACE: COBOL L457-L493 (5200-CREATE-TRAN-EXP-REC)
def p_5200_create_tran_exp_rec(w):
    # TRACE: COBOL L459-L484 (5200-CREATE-TRAN-EXP-REC)
    initialize(w["EXPORT-RECORD"])
    move('T', w["EXPORT-REC-TYPE"])
    move(w["WS-FORMATTED-TIMESTAMP"], w["EXPORT-TIMESTAMP"])
    add(1, w["WS-SEQUENCE-COUNTER"])
    move(w["WS-SEQUENCE-COUNTER"], w["EXPORT-SEQUENCE-NUM"])
    move('0001', w["EXPORT-BRANCH-ID"])
    move('NORTH', w["EXPORT-REGION-CODE"])
    move(w["TRAN-ID"], w["EXP-TRAN-ID"])
    move(w["TRAN-TYPE-CD"], w["EXP-TRAN-TYPE-CD"])
    move(w["TRAN-CAT-CD"], w["EXP-TRAN-CAT-CD"])
    move(w["TRAN-SOURCE"], w["EXP-TRAN-SOURCE"])
    move(w["TRAN-DESC"], w["EXP-TRAN-DESC"])
    move(w["TRAN-AMT"], w["EXP-TRAN-AMT"])
    move(w["TRAN-MERCHANT-ID"], w["EXP-TRAN-MERCHANT-ID"])
    move(w["TRAN-MERCHANT-NAME"], w["EXP-TRAN-MERCHANT-NAME"])
    move(w["TRAN-MERCHANT-CITY"], w["EXP-TRAN-MERCHANT-CITY"])
    move(w["TRAN-MERCHANT-ZIP"], w["EXP-TRAN-MERCHANT-ZIP"])
    move(w["TRAN-CARD-NUM"], w["EXP-TRAN-CARD-NUM"])
    move(w["TRAN-ORIG-TS"], w["EXP-TRAN-ORIG-TS"])
    move(w["TRAN-PROC-TS"], w["EXP-TRAN-PROC-TS"])
    move(w["EXPORT-RECORD"], w["EXPORT-OUTPUT-RECORD"])
    w.write("EXPORT-OUTPUT")
    # TRACE: COBOL L486-L490 (5200-CREATE-TRAN-EXP-REC)
    if not w.on("WS-EXPORT-OK"):
        w.display('ERROR: Writing export record, Status: ', w["WS-EXPORT-STATUS"])
        w.perform(p_9999_abend_program)
    # TRACE: COBOL L492-L493 (5200-CREATE-TRAN-EXP-REC)
    add(1, w["WS-TRAN-RECORDS-EXPORTED"])
    add(1, w["WS-TOTAL-RECORDS-EXPORTED"])


# TRACE: COBOL L496-L508 (5500-EXPORT-CARDS)
def p_5500_export_cards(w):
    # TRACE: COBOL L498-L500 (5500-EXPORT-CARDS)
    w.display('CBEXPORT: Processing card records')
    w.perform(p_5600_read_card_record)
    # TRACE: COBOL L502-L505 (5500-EXPORT-CARDS)
    while not (w.on("WS-CARD-EOF")):
        w.perform(p_5700_create_card_export_record)
        w.perform(p_5600_read_card_record)
    # TRACE: COBOL L507-L508 (5500-EXPORT-CARDS)
    w.display('CBEXPORT: Cards exported: ', w["WS-CARD-RECORDS-EXPORTED"])


# TRACE: COBOL L511-L519 (5600-READ-CARD-RECORD)
def p_5600_read_card_record(w):
    # TRACE: COBOL L513-L513 (5600-READ-CARD-RECORD)
    w.read("CARD-INPUT")
    # TRACE: COBOL L515-L519 (5600-READ-CARD-RECORD)
    if not w.on("WS-CARD-OK") and not w.on("WS-CARD-EOF"):
        w.display('ERROR: Reading CARD-INPUT, Status: ', w["WS-CARD-STATUS"])
        w.perform(p_9999_abend_program)


# TRACE: COBOL L522-L551 (5700-CREATE-CARD-EXPORT-RECORD)
def p_5700_create_card_export_record(w):
    # TRACE: COBOL L524-L542 (5700-CREATE-CARD-EXPORT-RECORD)
    initialize(w["EXPORT-RECORD"])
    move('D', w["EXPORT-REC-TYPE"])
    move(w["WS-FORMATTED-TIMESTAMP"], w["EXPORT-TIMESTAMP"])
    add(1, w["WS-SEQUENCE-COUNTER"])
    move(w["WS-SEQUENCE-COUNTER"], w["EXPORT-SEQUENCE-NUM"])
    move('0001', w["EXPORT-BRANCH-ID"])
    move('NORTH', w["EXPORT-REGION-CODE"])
    move(w["CARD-NUM"], w["EXP-CARD-NUM"])
    move(w["CARD-ACCT-ID"], w["EXP-CARD-ACCT-ID"])
    move(w["CARD-CVV-CD"], w["EXP-CARD-CVV-CD"])
    move(w["CARD-EMBOSSED-NAME"], w["EXP-CARD-EMBOSSED-NAME"])
    move(w["CARD-EXPIRAION-DATE"], w["EXP-CARD-EXPIRAION-DATE"])
    move(w["CARD-ACTIVE-STATUS"], w["EXP-CARD-ACTIVE-STATUS"])
    move(w["EXPORT-RECORD"], w["EXPORT-OUTPUT-RECORD"])
    w.write("EXPORT-OUTPUT")
    # TRACE: COBOL L544-L548 (5700-CREATE-CARD-EXPORT-RECORD)
    if not w.on("WS-EXPORT-OK"):
        w.display('ERROR: Writing export record, Status: ', w["WS-EXPORT-STATUS"])
        w.perform(p_9999_abend_program)
    # TRACE: COBOL L550-L551 (5700-CREATE-CARD-EXPORT-RECORD)
    add(1, w["WS-CARD-RECORDS-EXPORTED"])
    add(1, w["WS-TOTAL-RECORDS-EXPORTED"])


# TRACE: COBOL L554-L573 (6000-FINALIZE)
def p_6000_finalize(w):
    # TRACE: COBOL L556-L573 (6000-FINALIZE)
    w.close("CUSTOMER-INPUT")
    w.close("ACCOUNT-INPUT")
    w.close("XREF-INPUT")
    w.close("TRANSACTION-INPUT")
    w.close("CARD-INPUT")
    w.close("EXPORT-OUTPUT")
    w.display('CBEXPORT: Export completed')
    w.display('CBEXPORT: Customers Exported: ', w["WS-CUSTOMER-RECORDS-EXPORTED"])
    w.display('CBEXPORT: Accounts Exported: ', w["WS-ACCOUNT-RECORDS-EXPORTED"])
    w.display('CBEXPORT: XRefs Exported: ', w["WS-XREF-RECORDS-EXPORTED"])
    w.display('CBEXPORT: Transactions Exported: ', w["WS-TRAN-RECORDS-EXPORTED"])
    w.display('CBEXPORT: Cards Exported: ', w["WS-CARD-RECORDS-EXPORTED"])
    w.display('CBEXPORT: Total Records Exported: ', w["WS-TOTAL-RECORDS-EXPORTED"])


# TRACE: COBOL L576-L579 (9999-ABEND-PROGRAM)
def p_9999_abend_program(w):
    # TRACE: COBOL L578-L579 (9999-ABEND-PROGRAM)
    w.display('CBEXPORT: ABENDING PROGRAM')
    w.abend()


PROGRAM = Program("CBEXPORT", DATA, [
    p_0000_main_processing, p_1000_initialize, p_1050_generate_timestamp, p_1100_open_files, p_2000_export_customers,
    p_2100_read_customer_record, p_2200_create_customer_exp_rec, p_3000_export_accounts, p_3100_read_account_record,
    p_3200_create_account_exp_rec, p_4000_export_xrefs, p_4100_read_xref_record, p_4200_create_xref_export_record,
    p_5000_export_transactions, p_5100_read_transaction_record, p_5200_create_tran_exp_rec, p_5500_export_cards,
    p_5600_read_card_record, p_5700_create_card_export_record, p_6000_finalize, p_9999_abend_program], using=(), files={'CUSTOMER-INPUT': ('CUSTFILE', 'CUSTOMER-RECORD', 'WS-CUSTOMER-STATUS'), 'ACCOUNT-INPUT': ('ACCTFILE', 'ACCOUNT-RECORD', 'WS-ACCOUNT-STATUS'), 'XREF-INPUT': ('XREFFILE', 'CARD-XREF-RECORD', 'WS-XREF-STATUS'), 'TRANSACTION-INPUT': ('TRANSACT', 'TRAN-RECORD', 'WS-TRANSACTION-STATUS'), 'CARD-INPUT': ('CARDFILE', 'CARD-RECORD', 'WS-CARD-STATUS'), 'EXPORT-OUTPUT': ('EXPFILE', 'EXPORT-OUTPUT-RECORD', 'WS-EXPORT-STATUS')})


def run(files: dict) -> dict:
    return play(PROGRAM, files)
