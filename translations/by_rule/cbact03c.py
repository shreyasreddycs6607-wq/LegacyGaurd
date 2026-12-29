"""Python translation of CBACT03C: Read and print account cross reference data file.

Written by rule by runner/cobol2py.py, not by hand and not by an AI: one function per paragraph, one statement per
statement. translations/_machine.py holds what the statements do, and the files. The translations in other
languages are made from this one (runner/polyglot.py)."""
from translations._machine import GoBack, move, play, Program, store, subtract

DATA = r"""
FILE:
01 FD-XREFFILE-REC
    05 FD-XREF-CARD-NUM PIC X(16)
    05 FD-XREF-DATA PIC X(34)
WORKING:
01 CARD-XREF-RECORD
    05 XREF-CARD-NUM PIC X(16)
    05 XREF-CUST-ID PIC 9(09)
    05 XREF-ACCT-ID PIC 9(11)
    05 FILLER PIC X(14)
01 XREFFILE-STATUS
    05 XREFFILE-STAT1 PIC X
    05 XREFFILE-STAT2 PIC X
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
    w.display('START OF EXECUTION OF PROGRAM CBACT03C')
    w.perform(p_0000_xreffile_open)
    # TRACE: COBOL L74-L81 (PROCEDURE DIVISION)
    while not (w["END-OF-FILE"] == 'Y'):
        if w["END-OF-FILE"] == 'N':
            w.perform(p_1000_xreffile_get_next)
            if w["END-OF-FILE"] == 'N':
                w.display(w["CARD-XREF-RECORD"])
    # TRACE: COBOL L83-L87 (PROCEDURE DIVISION)
    w.perform(p_9000_xreffile_close)
    w.display('END OF EXECUTION OF PROGRAM CBACT03C')
    raise GoBack


# TRACE: COBOL L92-L116 (1000-XREFFILE-GET-NEXT)
def p_1000_xreffile_get_next(w):
    # TRACE: COBOL L93-L93 (1000-XREFFILE-GET-NEXT)
    w.read("XREFFILE-FILE", w["CARD-XREF-RECORD"])
    # TRACE: COBOL L94-L103 (1000-XREFFILE-GET-NEXT)
    if w["XREFFILE-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
        w.display(w["CARD-XREF-RECORD"])
    elif w["XREFFILE-STATUS"] == '10':
        move(16, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L104-L115 (1000-XREFFILE-GET-NEXT)
    if w.on("APPL-AOK"):
        pass
    elif w.on("APPL-EOF"):
        move('Y', w["END-OF-FILE"])
    else:
        w.display('ERROR READING XREFFILE')
        move(w["XREFFILE-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L118-L134 (0000-XREFFILE-OPEN)
def p_0000_xreffile_open(w):
    # TRACE: COBOL L119-L120 (0000-XREFFILE-OPEN)
    move(8, w["APPL-RESULT"])
    w.open("XREFFILE-FILE", "INPUT")
    # TRACE: COBOL L121-L125 (0000-XREFFILE-OPEN)
    if w["XREFFILE-STATUS"] == '00':
        move(0, w["APPL-RESULT"])
    else:
        move(12, w["APPL-RESULT"])
    # TRACE: COBOL L126-L133 (0000-XREFFILE-OPEN)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR OPENING XREFFILE')
        move(w["XREFFILE-STATUS"], w["IO-STATUS"])
        w.perform(p_9910_display_io_status)
        w.perform(p_9999_abend_program)


# TRACE: COBOL L136-L152 (9000-XREFFILE-CLOSE)
def p_9000_xreffile_close(w):
    # TRACE: COBOL L137-L138 (9000-XREFFILE-CLOSE)
    store(0 + 8, w["APPL-RESULT"])
    w.close("XREFFILE-FILE")
    # TRACE: COBOL L139-L143 (9000-XREFFILE-CLOSE)
    if w["XREFFILE-STATUS"] == '00':
        subtract(w["APPL-RESULT"], w["APPL-RESULT"])
    else:
        store(0 + 12, w["APPL-RESULT"])
    # TRACE: COBOL L144-L151 (9000-XREFFILE-CLOSE)
    if w.on("APPL-AOK"):
        pass
    else:
        w.display('ERROR CLOSING XREFFILE')
        move(w["XREFFILE-STATUS"], w["IO-STATUS"])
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


PROGRAM = Program("CBACT03C", DATA, [
    procedure_division, p_1000_xreffile_get_next, p_0000_xreffile_open, p_9000_xreffile_close, p_9999_abend_program,
    p_9910_display_io_status], using=(), files={'XREFFILE-FILE': ('XREFFILE', 'FD-XREFFILE-REC', 'XREFFILE-STATUS')})


def run(files: dict) -> dict:
    return play(PROGRAM, files)
