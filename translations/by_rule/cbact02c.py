"""Python translation of CBACT02C: Read and print card data file.

Written by rule by runner/cobol2py.py, not by hand and not by an AI: one function per paragraph, one statement per
statement. translations/_machine.py holds what the statements do, and the files. The translations in other
languages are made from this one (runner/polyglot.py)."""
from translations._machine import GoBack, move, play, Program, store, subtract

DATA = r"""
FILE:
01 FD-CARDFILE-REC
    05 FD-CARD-NUM PIC X(16)
    05 FD-CARD-DATA PIC X(134)
WORKING:
01 CARD-RECORD
    05 CARD-NUM PIC X(16)
    05 CARD-ACCT-ID PIC 9(11)
    05 CARD-CVV-CD PIC 9(03)
    05 CARD-EMBOSSED-NAME PIC X(50)
    05 CARD-EXPIRAION-DATE PIC X(10)
    05 CARD-ACTIVE-STATUS PIC X(01)
    05 FILLER PIC X(59)
01 CARDFILE-STATUS
    05 CARDFILE-STAT1 PIC X
    05 CARDFILE-STAT2 PIC X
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


# TRACE: COBOL L70-L87 (PROCEDURE DIVISION)
def procedure_division(w):
    # TRACE: COBOL L71-L72 (PROCEDURE DIVISION)
    w.display('START OF EXECUTION OF PROGRAM CBACT02C')
    w.perform(p_0000_cardfile_open)
    # TRACE: COBOL L74-L81 (PROCEDURE DIVISION)
    while not (w["END-OF-FILE"] == 'Y'):
        if w["END-OF-FILE"] == 'N':
            w.perform(p_1000_cardfile_get_next)
            if w["END-OF-FILE"] == 'N':
                w.display(w["CARD-RECORD"])
    # TRACE: COBOL L83-L87 (PROCEDURE DIVISION)
    w.perform(p_9000_cardfile_close)
    w.display('END OF EXECUTION OF PROGRAM CBACT02C')
    raise GoBack


# TRACE: COBOL L92-L116 (1000-CARDFILE-GET-NEXT)
def p_1000_cardfile_get_next(w):
    # TRACE: COBOL L93-L93 (1000-CARDFILE-GET-NEXT)
    w.read("CARDFILE-FILE", w["CARD-RECORD"])
    # TRACE: COBOL L94-L103 (1000-CARDFILE-GET-NEXT)
    if w["CARDFILE-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    elif w["CARDFILE-STATUS"] == '10':
        move(16, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L104-L115 (1000-CARDFILE-GET-NEXT)
    if w.on("APPL-AOK"):
        pass
    elif w.on("APPL-EOF"):
        move('Y', w["END-OF-FILE"])
    else:
        w.display('ERROR READING CARDFILE')
        move(w["CARDFILE-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L118-L134 (0000-CARDFILE-OPEN)
def p_0000_cardfile_open(w):
    # TRACE: COBOL L119-L120 (0000-CARDFILE-OPEN)
    move(8, w["APPL-RESULT"])
    w.open("CARDFILE-FILE", "INPUT")
    # TRACE: COBOL L121-L125 (0000-CARDFILE-OPEN)
    if w["CARDFILE-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L126-L133 (0000-CARDFILE-OPEN)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR OPENING CARDFILE')
        move(w["CARDFILE-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L136-L152 (9000-CARDFILE-CLOSE)
def p_9000_cardfile_close(w):
    # TRACE: COBOL L137-L138 (9000-CARDFILE-CLOSE)
    store(0 + 8, w["APPL-RESULT"])
    w.close("CARDFILE-FILE")
    # TRACE: COBOL L139-L143 (9000-CARDFILE-CLOSE)
    if w["CARDFILE-STATUS"] == '00':
        subtract(w["APPL-RESULT"], w["APPL-RESULT"])
    else:
        store(0 + 12, w["APPL-RESULT"])
    # TRACE: COBOL L144-L151 (9000-CARDFILE-CLOSE)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR CLOSING CARDFILE')
        move(w["CARDFILE-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L154-L158 (9999-ABEND-PROGRAM)
def p_9999_abend_program(w):
    # TRACE: COBOL L155-L158 (9999-ABEND-PROGRAM)
    w.display('ABENDING PROGRAM')
    move(0, w["TIMING"])
    move(999, w["ABCODE"])
    w.abend(w["ABCODE"])


# TRACE: COBOL L161-L174 (9910-DISPLAY-IO-STATUS)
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


PROGRAM = Program("CBACT02C", DATA, [
    procedure_division, p_1000_cardfile_get_next, p_0000_cardfile_open, p_9000_cardfile_close, p_9999_abend_program,
    p_9910_display_io_status], using=(), files={'CARDFILE-FILE': ('CARDFILE', 'FD-CARDFILE-REC', 'CARDFILE-STATUS')})


def run(files: dict) -> dict:
    return play(PROGRAM, files)
