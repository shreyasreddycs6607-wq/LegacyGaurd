"""Python translation of COBSWAIT: UTILITY PROGRAM TO WAIT (PARM IN CENTISECONDS).

Written by rule by runner/cobol2py.py, not by hand and not by an AI: one function per paragraph, one statement per
statement. translations/_machine.py holds what the statements do, and the files. The translations in other
languages are made from this one (runner/polyglot.py)."""
from translations._machine import GoBack, move, play, Program

DATA = r"""
WORKING:
01 MVSWAIT-TIME PIC 9(8) COMP
01 PARM-VALUE PIC X(8)
"""


# TRACE: COBOL L34-L40 (PROCEDURE DIVISION)
def procedure_division(w):
    # TRACE: COBOL L36-L40 (PROCEDURE DIVISION)
    w.accept(w["PARM-VALUE"], "SYSIN")
    move(w["PARM-VALUE"], w["MVSWAIT-TIME"])
    pass  # CALL MVSWAIT: off the mainframe there is nothing to wait for
    raise GoBack


PROGRAM = Program("COBSWAIT", DATA, [procedure_division], using=())


def run(files: dict) -> dict:
    return play(PROGRAM, files)
