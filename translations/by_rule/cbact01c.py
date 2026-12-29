"""Python translation of CBACT01C: READ THE ACCOUNT FILE AND WRITE INTO FILES.

Written by rule by runner/cobol2py.py, not by hand and not by an AI: one function per paragraph, one statement per
statement. translations/_machine.py holds what the statements do, and the files. The translations in other
languages are made from this one (runner/polyglot.py)."""
from decimal import Decimal

from translations._machine import GoBack, initialize, move, play, Program, store, subtract, ZEROS

DATA = r"""
FILE:
01 FD-ACCTFILE-REC
    05 FD-ACCT-ID PIC 9(11)
    05 FD-ACCT-DATA PIC X(289)
01 OUT-ACCT-REC
    05 OUT-ACCT-ID PIC 9(11)
    05 OUT-ACCT-ACTIVE-STATUS PIC X(01)
    05 OUT-ACCT-CURR-BAL PIC S9(10)V99
    05 OUT-ACCT-CREDIT-LIMIT PIC S9(10)V99
    05 OUT-ACCT-CASH-CREDIT-LIMIT PIC S9(10)V99
    05 OUT-ACCT-OPEN-DATE PIC X(10)
    05 OUT-ACCT-EXPIRAION-DATE PIC X(10)
    05 OUT-ACCT-REISSUE-DATE PIC X(10)
    05 OUT-ACCT-CURR-CYC-CREDIT PIC S9(10)V99
    05 OUT-ACCT-CURR-CYC-DEBIT PIC S9(10)V99 COMP-3
    05 OUT-ACCT-GROUP-ID PIC X(10)
01 ARR-ARRAY-REC
    05 ARR-ACCT-ID PIC 9(11)
    05 ARR-ACCT-BAL OCCURS 5
    10 ARR-ACCT-CURR-BAL PIC S9(10)V99
    10 ARR-ACCT-CURR-CYC-DEBIT PIC S9(10)V99 COMP-3
    05 ARR-FILLER PIC X(04)
01 VBR-REC PIC X(80)
WORKING:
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
01 CODATECN-REC
    05 CODATECN-IN-REC
    10 CODATECN-TYPE PIC X
        88 YYYYMMDD-IN VALUE "1"
        88 YYYY-MM-DD-IN VALUE "2"
    10 CODATECN-INP-DATE PIC X(20)
    10 CODATECN-1INP REDEFINES CODATECN-INP-DATE
    15 CODATECN-1YYYY PIC XXXX
    15 CODATECN-1MM PIC XX
    15 CODATECN-1DD PIC XX
    15 CODATECN-1FIL PIC X(12)
    10 CODATECN-2INP REDEFINES CODATECN-INP-DATE
    15 CODATECN-1O-YYYY PIC XXXX
    15 CODATECN-1I-S1 PIC X
    15 CODATECN-1MM PIC XX
    15 CODATECN-1I-S2 PIC X
    15 CODATECN-2YY PIC XX
    15 CODATECN-2FIL PIC X(10)
    05 CODATECN-OUT-REC
    10 CODATECN-OUTTYPE PIC X
        88 YYYY-MM-DD-OP VALUE "1"
        88 YYYYMMDD-OP VALUE "2"
    10 CODATECN-0UT-DATE PIC X(20)
    10 CODATECN-1OUT REDEFINES CODATECN-0UT-DATE
    15 CODATECN-1O-YYYY PIC XXXX
    15 CODATECN-1O-S1 PIC X
    15 CODATECN-1O-MM PIC XX
    15 CODATECN-1O-S2 PIC X
    15 CODATECN-1O-DD PIC XX
    15 CODATECN-1OFIl PIC X(10)
    10 CODATECN-2OUT REDEFINES CODATECN-0UT-DATE
    15 CODATECN-2O-YYYY PIC XXXX
    15 CODATECN-2O-MM PIC XX
    15 CODATECN-2O-DD PIC XX
    15 CODATECN-2OFIl PIC X(12)
    05 CODATECN-ERROR-MSG PIC X(38)
01 ACCTFILE-STATUS
    05 ACCTFILE-STAT1 PIC X
    05 ACCTFILE-STAT2 PIC X
01 OUTFILE-STATUS
    05 OUTFILE-STAT1 PIC X
    05 OUTFILE-STAT2 PIC X
01 ARRYFILE-STATUS
    05 ARRYFILE-STAT1 PIC X
    05 ARRYFILE-STAT2 PIC X
01 VBRCFILE-STATUS
    05 VBRCFILE-STAT1 PIC X
    05 VBRCFILE-STAT2 PIC X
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
01 WS-RECD-LEN PIC 9(04)
01 VBRC-REC1
    05 VB1-ACCT-ID PIC 9(11)
    05 VB1-ACCT-ACTIVE-STATUS PIC X(01)
01 VBRC-REC2
    05 VB2-ACCT-ID PIC 9(11)
    05 VB2-ACCT-CURR-BAL PIC S9(10)V99
    05 VB2-ACCT-CREDIT-LIMIT PIC S9(10)V99
    05 VB2-ACCT-REISSUE-YYYY PIC X(04)
01 WS-ACCT-REISSUE-DATE
    05 WS-ACCT-REISSUE-YYYY PIC X(04)
    05 WS-FILLER-1 PIC X(01)
    05 WS-ACCT-REISSUE-MM PIC X(02)
    05 WS-FILLER-2 PIC X(01)
    05 WS-ACCT-REISSUE-DD PIC X(02)
01 WS-REISSUE-DATE REDEFINES WS-ACCT-REISSUE-DATE PIC X(10)
"""


# TRACE: COBOL L140-L160 (PROCEDURE DIVISION)
def procedure_division(w):
    # TRACE: COBOL L141-L145 (PROCEDURE DIVISION)
    w.display('START OF EXECUTION OF PROGRAM CBACT01C')
    w.perform(p_0000_acctfile_open)
    w.perform(p_2000_outfile_open)
    w.perform(p_3000_arrfile_open)
    w.perform(p_4000_vbrfile_open)
    # TRACE: COBOL L147-L154 (PROCEDURE DIVISION)
    while not (w["END-OF-FILE"] == 'Y'):
        if w["END-OF-FILE"] == 'N':
            w.perform(p_1000_acctfile_get_next)
            if w["END-OF-FILE"] == 'N':
                w.display(w["ACCOUNT-RECORD"])
    # TRACE: COBOL L156-L160 (PROCEDURE DIVISION)
    w.perform(p_9000_acctfile_close)
    w.display('END OF EXECUTION OF PROGRAM CBACT01C')
    raise GoBack


# TRACE: COBOL L165-L198 (1000-ACCTFILE-GET-NEXT)
def p_1000_acctfile_get_next(w):
    # TRACE: COBOL L166-L166 (1000-ACCTFILE-GET-NEXT)
    w.read("ACCTFILE-FILE", w["ACCOUNT-RECORD"])
    # TRACE: COBOL L167-L185 (1000-ACCTFILE-GET-NEXT)
    if w["ACCTFILE-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
        initialize(w["ARR-ARRAY-REC"])
        w.perform(p_1100_display_acct_record)
        w.perform(p_1300_popul_acct_record)
        w.perform(p_1350_write_acct_record)
        w.perform(p_1400_popul_array_record)
        w.perform(p_1450_write_arry_record)
        initialize(w["VBRC-REC1"])
        w.perform(p_1500_popul_vbrc_record)
        w.perform(p_1550_write_vb1_record)
        w.perform(p_1575_write_vb2_record)
    elif w["ACCTFILE-STATUS"] == '10':
        move(16, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L186-L197 (1000-ACCTFILE-GET-NEXT)
    if w.on("APPL-AOK"):
        pass
    elif w.on("APPL-EOF"):
        move('Y', w["END-OF-FILE"])
    else:
        w.display('ERROR READING ACCOUNT FILE')
        move(w["ACCTFILE-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L200-L213 (1100-DISPLAY-ACCT-RECORD)
def p_1100_display_acct_record(w):
    # TRACE: COBOL L201-L212 (1100-DISPLAY-ACCT-RECORD)
    w.display('ACCT-ID                 :', w["ACCT-ID"])
    w.display('ACCT-ACTIVE-STATUS      :', w["ACCT-ACTIVE-STATUS"])
    w.display('ACCT-CURR-BAL           :', w["ACCT-CURR-BAL"])
    w.display('ACCT-CREDIT-LIMIT       :', w["ACCT-CREDIT-LIMIT"])
    w.display('ACCT-CASH-CREDIT-LIMIT  :', w["ACCT-CASH-CREDIT-LIMIT"])
    w.display('ACCT-OPEN-DATE          :', w["ACCT-OPEN-DATE"])
    w.display('ACCT-EXPIRAION-DATE     :', w["ACCT-EXPIRAION-DATE"])
    w.display('ACCT-REISSUE-DATE       :', w["ACCT-REISSUE-DATE"])
    w.display('ACCT-CURR-CYC-CREDIT    :', w["ACCT-CURR-CYC-CREDIT"])
    w.display('ACCT-CURR-CYC-DEBIT     :', w["ACCT-CURR-CYC-DEBIT"])
    w.display('ACCT-GROUP-ID           :', w["ACCT-GROUP-ID"])
    w.display('-------------------------------------------------')


# TRACE: COBOL L215-L240 (1300-POPUL-ACCT-RECORD)
def p_1300_popul_acct_record(w):
    # TRACE: COBOL L216-L239 (1300-POPUL-ACCT-RECORD)
    move(w["ACCT-ID"], w["OUT-ACCT-ID"])
    move(w["ACCT-ACTIVE-STATUS"], w["OUT-ACCT-ACTIVE-STATUS"])
    move(w["ACCT-CURR-BAL"], w["OUT-ACCT-CURR-BAL"])
    move(w["ACCT-CREDIT-LIMIT"], w["OUT-ACCT-CREDIT-LIMIT"])
    move(w["ACCT-CASH-CREDIT-LIMIT"], w["OUT-ACCT-CASH-CREDIT-LIMIT"])
    move(w["ACCT-OPEN-DATE"], w["OUT-ACCT-OPEN-DATE"])
    move(w["ACCT-EXPIRAION-DATE"], w["OUT-ACCT-EXPIRAION-DATE"])
    move(w["ACCT-REISSUE-DATE"], w["CODATECN-INP-DATE"], w["WS-REISSUE-DATE"])
    move('2', w["CODATECN-TYPE"])
    move('2', w["CODATECN-OUTTYPE"])
    w.call('COBDATFT', w["CODATECN-REC"])
    move(w["CODATECN-0UT-DATE"], w["OUT-ACCT-REISSUE-DATE"])
    move(w["ACCT-CURR-CYC-CREDIT"], w["OUT-ACCT-CURR-CYC-CREDIT"])
    if w["ACCT-CURR-CYC-DEBIT"] == ZEROS:
        move(Decimal('2525.00'), w["OUT-ACCT-CURR-CYC-DEBIT"])
    move(w["ACCT-GROUP-ID"], w["OUT-ACCT-GROUP-ID"])


# TRACE: COBOL L242-L251 (1350-WRITE-ACCT-RECORD)
def p_1350_write_acct_record(w):
    # TRACE: COBOL L243-L243 (1350-WRITE-ACCT-RECORD)
    w.write("OUT-FILE")
    # TRACE: COBOL L245-L250 (1350-WRITE-ACCT-RECORD)
    if w["OUTFILE-STATUS"] != '00' and w["OUTFILE-STATUS"] != '10':
        w.display('ACCOUNT FILE WRITE STATUS IS:', w["OUTFILE-STATUS"])
        move(w["OUTFILE-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L253-L261 (1400-POPUL-ARRAY-RECORD)
def p_1400_popul_array_record(w):
    # TRACE: COBOL L254-L260 (1400-POPUL-ARRAY-RECORD)
    move(w["ACCT-ID"], w["ARR-ACCT-ID"])
    move(w["ACCT-CURR-BAL"], w["ARR-ACCT-CURR-BAL", 1])
    move(Decimal('1005.00'), w["ARR-ACCT-CURR-CYC-DEBIT", 1])
    move(w["ACCT-CURR-BAL"], w["ARR-ACCT-CURR-BAL", 2])
    move(Decimal('1525.00'), w["ARR-ACCT-CURR-CYC-DEBIT", 2])
    move(-Decimal('1025.00'), w["ARR-ACCT-CURR-BAL", 3])
    move(-Decimal('2500.00'), w["ARR-ACCT-CURR-CYC-DEBIT", 3])


# TRACE: COBOL L263-L274 (1450-WRITE-ARRY-RECORD)
def p_1450_write_arry_record(w):
    # TRACE: COBOL L264-L264 (1450-WRITE-ARRY-RECORD)
    w.write("ARRY-FILE")
    # TRACE: COBOL L266-L273 (1450-WRITE-ARRY-RECORD)
    if w["ARRYFILE-STATUS"] != '00' and w["ARRYFILE-STATUS"] != '10':
        w.display('ACCOUNT FILE WRITE STATUS IS:', w["ARRYFILE-STATUS"])
        move(w["ARRYFILE-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L276-L285 (1500-POPUL-VBRC-RECORD)
def p_1500_popul_vbrc_record(w):
    # TRACE: COBOL L277-L284 (1500-POPUL-VBRC-RECORD)
    move(w["ACCT-ID"], w["VB1-ACCT-ID"], w["VB2-ACCT-ID"])
    move(w["ACCT-ACTIVE-STATUS"], w["VB1-ACCT-ACTIVE-STATUS"])
    move(w["ACCT-CURR-BAL"], w["VB2-ACCT-CURR-BAL"])
    move(w["ACCT-CREDIT-LIMIT"], w["VB2-ACCT-CREDIT-LIMIT"])
    move(w["WS-ACCT-REISSUE-YYYY"], w["VB2-ACCT-REISSUE-YYYY"])
    w.display('VBRC-REC1:', w["VBRC-REC1"])
    w.display('VBRC-REC2:', w["VBRC-REC2"])


# TRACE: COBOL L287-L300 (1550-WRITE-VB1-RECORD)
def p_1550_write_vb1_record(w):
    # TRACE: COBOL L288-L290 (1550-WRITE-VB1-RECORD)
    move(12, w["WS-RECD-LEN"])
    move(w["VBRC-REC1"], w["VBR-REC"].part(1, w["WS-RECD-LEN"]))
    w.write("VBRC-FILE")
    # TRACE: COBOL L292-L299 (1550-WRITE-VB1-RECORD)
    if w["VBRCFILE-STATUS"] != '00' and w["VBRCFILE-STATUS"] != '10':
        w.display('ACCOUNT FILE WRITE STATUS IS:', w["VBRCFILE-STATUS"])
        move(w["VBRCFILE-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L302-L315 (1575-WRITE-VB2-RECORD)
def p_1575_write_vb2_record(w):
    # TRACE: COBOL L303-L305 (1575-WRITE-VB2-RECORD)
    move(39, w["WS-RECD-LEN"])
    move(w["VBRC-REC2"], w["VBR-REC"].part(1, w["WS-RECD-LEN"]))
    w.write("VBRC-FILE")
    # TRACE: COBOL L307-L314 (1575-WRITE-VB2-RECORD)
    if w["VBRCFILE-STATUS"] != '00' and w["VBRCFILE-STATUS"] != '10':
        w.display('ACCOUNT FILE WRITE STATUS IS:', w["VBRCFILE-STATUS"])
        move(w["VBRCFILE-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L317-L333 (0000-ACCTFILE-OPEN)
def p_0000_acctfile_open(w):
    # TRACE: COBOL L318-L319 (0000-ACCTFILE-OPEN)
    move(8, w["APPL-RESULT"])
    w.open("ACCTFILE-FILE", "INPUT")
    # TRACE: COBOL L320-L324 (0000-ACCTFILE-OPEN)
    if w["ACCTFILE-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L325-L332 (0000-ACCTFILE-OPEN)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR OPENING ACCTFILE')
        move(w["ACCTFILE-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L334-L350 (2000-OUTFILE-OPEN)
def p_2000_outfile_open(w):
    # TRACE: COBOL L335-L336 (2000-OUTFILE-OPEN)
    move(8, w["APPL-RESULT"])
    w.open("OUT-FILE", "OUTPUT")
    # TRACE: COBOL L337-L341 (2000-OUTFILE-OPEN)
    if w["OUTFILE-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L342-L349 (2000-OUTFILE-OPEN)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR OPENING OUTFILE', w["OUTFILE-STATUS"])
        move(w["OUTFILE-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L352-L368 (3000-ARRFILE-OPEN)
def p_3000_arrfile_open(w):
    # TRACE: COBOL L353-L354 (3000-ARRFILE-OPEN)
    move(8, w["APPL-RESULT"])
    w.open("ARRY-FILE", "OUTPUT")
    # TRACE: COBOL L355-L359 (3000-ARRFILE-OPEN)
    if w["ARRYFILE-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L360-L367 (3000-ARRFILE-OPEN)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR OPENING ARRAYFILE', w["ARRYFILE-STATUS"])
        move(w["ARRYFILE-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L370-L386 (4000-VBRFILE-OPEN)
def p_4000_vbrfile_open(w):
    # TRACE: COBOL L371-L372 (4000-VBRFILE-OPEN)
    move(8, w["APPL-RESULT"])
    w.open("VBRC-FILE", "OUTPUT")
    # TRACE: COBOL L373-L377 (4000-VBRFILE-OPEN)
    if w["VBRCFILE-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L378-L385 (4000-VBRFILE-OPEN)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR OPENING VBRC FILE', w["VBRCFILE-STATUS"])
        move(w["VBRCFILE-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L388-L404 (9000-ACCTFILE-CLOSE)
def p_9000_acctfile_close(w):
    # TRACE: COBOL L389-L390 (9000-ACCTFILE-CLOSE)
    store(0 + 8, w["APPL-RESULT"])
    w.close("ACCTFILE-FILE")
    # TRACE: COBOL L391-L395 (9000-ACCTFILE-CLOSE)
    if w["ACCTFILE-STATUS"] == '00':
        subtract(w["APPL-RESULT"], w["APPL-RESULT"])
    else:
        store(0 + 12, w["APPL-RESULT"])
    # TRACE: COBOL L396-L403 (9000-ACCTFILE-CLOSE)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR CLOSING ACCOUNT FILE')
        move(w["ACCTFILE-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L406-L410 (9999-ABEND-PROGRAM)
def p_9999_abend_program(w):
    # TRACE: COBOL L407-L410 (9999-ABEND-PROGRAM)
    w.display('ABENDING PROGRAM')
    move(0, w["TIMING"])
    move(999, w["ABCODE"])
    w.abend(w["ABCODE"])


# TRACE: COBOL L413-L426 (9910-DISPLAY-IO-STATUS)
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


PROGRAM = Program("CBACT01C", DATA, [
    procedure_division, p_1000_acctfile_get_next, p_1100_display_acct_record, p_1300_popul_acct_record,
    p_1350_write_acct_record, p_1400_popul_array_record, p_1450_write_arry_record, p_1500_popul_vbrc_record,
    p_1550_write_vb1_record, p_1575_write_vb2_record, p_0000_acctfile_open, p_2000_outfile_open, p_3000_arrfile_open,
    p_4000_vbrfile_open, p_9000_acctfile_close, p_9999_abend_program, p_9910_display_io_status], using=(), files={'ACCTFILE-FILE': ('ACCTFILE', 'FD-ACCTFILE-REC', 'ACCTFILE-STATUS'), 'OUT-FILE': ('OUTFILE', 'OUT-ACCT-REC', 'OUTFILE-STATUS'), 'ARRY-FILE': ('ARRYFILE', 'ARR-ARRAY-REC', 'ARRYFILE-STATUS'), 'VBRC-FILE': ('VBRCFILE', 'VBR-REC', 'VBRCFILE-STATUS', '', 'WS-RECD-LEN')})


def run(files: dict) -> dict:
    return play(PROGRAM, files)
