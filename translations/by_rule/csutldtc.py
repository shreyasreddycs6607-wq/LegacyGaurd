"""Python translation of CSUTLDTC.

Written by rule by runner/cobol2py.py, not by hand and not by an AI: one function per paragraph, one statement per
statement. translations/_machine.py holds what the statements do, and the files. The translations in other
languages are made from this one (runner/polyglot.py)."""
from translations._machine import GoBack, initialize, length, move, play, Program, SPACES

DATA = r"""
WORKING:
01 WS-DATE-TO-TEST
    02 Vstring-length PIC S9(4) BINARY
    02 Vstring-text
    03 Vstring-char PIC X OCCURS 0 TO 256 DEPENDING ON Vstring-length of WS-DATE-TO-TEST
01 WS-DATE-FORMAT
    02 Vstring-length PIC S9(4) BINARY
    02 Vstring-text
    03 Vstring-char PIC X OCCURS 0 TO 256 DEPENDING ON Vstring-length of WS-DATE-FORMAT
01 OUTPUT-LILLIAN PIC S9(9) BINARY
01 WS-MESSAGE
    02 WS-SEVERITY PIC X(04)
    02 WS-SEVERITY-N REDEFINES WS-SEVERITY PIC 9(4)
    02 FILLER PIC X(11) VALUE 'Mesg Code:'
    02 WS-MSG-NO PIC X(04)
    02 WS-MSG-NO-N REDEFINES WS-MSG-NO PIC 9(4)
    02 FILLER PIC X(01) VALUE SPACE
    02 WS-RESULT PIC X(15)
    02 FILLER PIC X(01) VALUE SPACE
    02 FILLER PIC X(09) VALUE 'TstDate:'
    02 WS-DATE PIC X(10) VALUE SPACES
    02 FILLER PIC X(01) VALUE SPACE
    02 FILLER PIC X(10) VALUE 'Mask used:'
    02 WS-DATE-FMT PIC X(10)
    02 FILLER PIC X(01) VALUE SPACE
    02 FILLER PIC X(03) VALUE SPACES
01 FEEDBACK-CODE
    02 FEEDBACK-TOKEN-VALUE
        88 FC-INVALID-DATE VALUE X'0000000000000000'
        88 FC-INSUFFICIENT-DATA VALUE X'000309CB59C3C5C5'
        88 FC-BAD-DATE-VALUE VALUE X'000309CC59C3C5C5'
        88 FC-INVALID-ERA VALUE X'000309CD59C3C5C5'
        88 FC-UNSUPP-RANGE VALUE X'000309D159C3C5C5'
        88 FC-INVALID-MONTH VALUE X'000309D559C3C5C5'
        88 FC-BAD-PIC-STRING VALUE X'000309D659C3C5C5'
        88 FC-NON-NUMERIC-DATA VALUE X'000309D859C3C5C5'
        88 FC-YEAR-IN-ERA-ZERO VALUE X'000309D959C3C5C5'
    03 CASE-1-CONDITION-ID
    04 SEVERITY PIC S9(4) BINARY
    04 MSG-NO PIC S9(4) BINARY
    03 CASE-2-CONDITION-ID REDEFINES CASE-1-CONDITION-ID
    04 CLASS-CODE PIC S9(4) BINARY
    04 CAUSE-CODE PIC S9(4) BINARY
    03 CASE-SEV-CTL PIC X
    03 FACILITY-ID PIC XXX
    02 I-S-INFO PIC S9(9) BINARY
LINKAGE:
01 LS-DATE PIC X(10)
01 LS-DATE-FORMAT PIC X(10)
01 LS-RESULT PIC X(80)
"""


# TRACE: COBOL L88-L102 (PROCEDURE DIVISION)
def procedure_division(w):
    # TRACE: COBOL L90-L100 (PROCEDURE DIVISION)
    initialize(w["WS-MESSAGE"])
    move(SPACES, w["WS-DATE"])
    w.perform(a000_main, a000_main_exit)
    move(w["WS-MESSAGE"], w["LS-RESULT"])
    move(w["WS-SEVERITY-N"], w["RETURN-CODE"])
    raise GoBack


# TRACE: COBOL L103-L151 (A000-MAIN)
def a000_main(w):
    # TRACE: COBOL L105-L124 (A000-MAIN)
    move(length(w["LS-DATE"]), w["VSTRING-LENGTH OF WS-DATE-TO-TEST"])
    move(w["LS-DATE"], w["VSTRING-TEXT OF WS-DATE-TO-TEST"], w["WS-DATE"])
    move(length(w["LS-DATE-FORMAT"]), w["VSTRING-LENGTH OF WS-DATE-FORMAT"])
    move(w["LS-DATE-FORMAT"], w["VSTRING-TEXT OF WS-DATE-FORMAT"], w["WS-DATE-FMT"])
    move(0, w["OUTPUT-LILLIAN"])
    w.call('CEEDAYS', w["WS-DATE-TO-TEST"], w["WS-DATE-FORMAT"], w["OUTPUT-LILLIAN"], w["FEEDBACK-CODE"])
    move(w["WS-DATE-TO-TEST"], w["WS-DATE"])
    move(w["SEVERITY OF FEEDBACK-CODE"], w["WS-SEVERITY-N"])
    move(w["MSG-NO OF FEEDBACK-CODE"], w["WS-MSG-NO-N"])
    # TRACE: COBOL L128-L149 (A000-MAIN)
    if w.on("FC-INVALID-DATE"):
        move('Date is valid', w["WS-RESULT"])
    elif w.on("FC-INSUFFICIENT-DATA"):
        move('Insufficient', w["WS-RESULT"])
    elif w.on("FC-BAD-DATE-VALUE"):
        move('Datevalue error', w["WS-RESULT"])
    elif w.on("FC-INVALID-ERA"):
        move('Invalid Era    ', w["WS-RESULT"])
    elif w.on("FC-UNSUPP-RANGE"):
        move('Unsupp. Range  ', w["WS-RESULT"])
    elif w.on("FC-INVALID-MONTH"):
        move('Invalid month  ', w["WS-RESULT"])
    elif w.on("FC-BAD-PIC-STRING"):
        move('Bad Pic String ', w["WS-RESULT"])
    elif w.on("FC-NON-NUMERIC-DATA"):
        move('Nonnumeric data', w["WS-RESULT"])
    elif w.on("FC-YEAR-IN-ERA-ZERO"):
        move('YearInEra is 0 ', w["WS-RESULT"])
    else:
        move('Date is invalid', w["WS-RESULT"])


# TRACE: COBOL L152-L154 (A000-MAIN-EXIT)
def a000_main_exit(w):
    pass


PROGRAM = Program("CSUTLDTC", DATA, [
    procedure_division, a000_main, a000_main_exit], using=('LS-DATE', 'LS-DATE-FORMAT', 'LS-RESULT'))


def run(files: dict) -> dict:
    return play(PROGRAM, files)
