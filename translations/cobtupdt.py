"""Python translation of COBTUPDT: Update Transaction type based on user input *00040032.

Written by rule by runner/cobol2py.py, not by hand and not by an AI: one function per paragraph, one statement per
statement. translations/_machine.py holds what the statements do. The commands to CICS, DB2, IMS and MQ go to
LegacyGuard's stand-in for them (runner/region.py), the same one the original runs on."""
from translations._machine import GoBack, move, play, Program, string_into, ZEROS

DATA = r"""
FILE:
01 WS-INPUT-VARS
    05 INPUT-TYPE PIC X(1) VALUE SPACES
    05 INPUT-TR-NUMBER PIC X(2) VALUE SPACES
    05 INPUT-TR-DESC PIC X(50) VALUE SPACES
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
01 SQLCA
    05 SQLCAID PIC X(8) VALUE 'SQLCA'
    05 SQLCABC PIC S9(9) COMP VALUE 136
    05 SQLCODE PIC S9(9) COMP VALUE 0
    05 SQLERRM
    49 SQLERRML PIC S9(4) COMP VALUE 0
    49 SQLERRMC PIC X(70) VALUE SPACES
    05 SQLERRP PIC X(8) VALUE SPACES
    05 SQLERRD PIC S9(9) COMP OCCURS 6
    05 SQLWARN PIC X(11) VALUE SPACES
    05 SQLSTATE PIC X(5) VALUE '00000'
01 DCLTRANSACTION-TYPE
    10 DCL-TR-TYPE PIC X(2)
    10 DCL-TR-DESCRIPTION
    49 DCL-TR-DESCRIPTION-LEN PIC S9(4) COMP
    49 DCL-TR-DESCRIPTION-TEXT PIC X(50)
01 FLAGS
    05 LASTREC PIC X(1) VALUE SPACES
01 WORKING-VARIABLES
    05 WS-RETURN-MSG PIC X(80) VALUE SPACES
01 WS-MISC-VARS
    05 WS-VAR-SQLCODE PIC ----9
01 WS-INF-STATUS
    05 WS-INF-STAT1 PIC X
    05 WS-INF-STAT2 PIC X
01 WS-INPUT-REC
    05 INPUT-REC-TYPE PIC X(1) VALUE SPACES
    05 INPUT-REC-NUMBER PIC X(2) VALUE SPACES
    05 INPUT-REC-DESC PIC X(50) VALUE SPACES
"""


# TRACE: COBOL L82-L89 (0001-OPEN-FILES)
def p_0001_open_files(w):
    # TRACE: COBOL L83-L83 (0001-OPEN-FILES)
    w.open("TR-RECORD", "INPUT")
    # TRACE: COBOL L84-L88 (0001-OPEN-FILES)
    if w["WS-INF-STATUS"] == '00':
        w.display('OPEN FILE OK')
    else:
        w.display('OPEN FILE NOT OK')


# TRACE: COBOL L91-L99 (1001-READ-NEXT-RECORDS)
def p_1001_read_next_records(w):
    # TRACE: COBOL L92-L92 (1001-READ-NEXT-RECORDS)
    w.perform(p_1002_read_records)
    # TRACE: COBOL L93-L96 (1001-READ-NEXT-RECORDS)
    while not (w["LASTREC"] == 'Y'):
        w.perform(p_1003_treat_record)
        w.perform(p_1002_read_records)
    # TRACE: COBOL L97-L99 (1001-READ-NEXT-RECORDS)
    w.perform(p_2001_close_stop)
    raise GoBack


# TRACE: COBOL L100-L107 (1002-READ-RECORDS)
def p_1002_read_records(w):
    # TRACE: COBOL L101-L106 (1002-READ-RECORDS)
    if not w.read("TR-RECORD", w["WS-INPUT-REC"]):
        move('Y', w["LASTREC"])
    if w["LASTREC"] != 'Y':
        w.display('PROCESSING   ', w["WS-INPUT-REC"])


# TRACE: COBOL L109-L130 (1003-TREAT-RECORD)
def p_1003_treat_record(w):
    if w["INPUT-REC-TYPE"] == 'A':
        w.display('ADDING RECORD')
        w.perform(p_10031_insert_db)
    elif w["INPUT-REC-TYPE"] == 'U':
        w.display('UPDATING RECORD')
        w.perform(p_10032_update_db)
    elif w["INPUT-REC-TYPE"] == 'D':
        w.display('DELETING RECORD')
        w.perform(p_10033_delete_db)
    elif w["INPUT-REC-TYPE"] == '*':
        w.display('IGNORING COMMENTED LINE')
    else:
        string_into(w["WS-RETURN-MSG"], 'ERROR: TYPE NOT VALID')
        w.perform(p_9999_abend)


# TRACE: COBOL L132-L164 (10031-INSERT-DB)
def p_10031_insert_db(w):
    # TRACE: COBOL L137-L148 (10031-INSERT-DB)
    # EXEC SQL INSERT
    w.exec('COBTUPDT:137', w["SQLCODE"], w["SQLSTATE"], w["SQLERRM"], w["INPUT-REC-NUMBER"], w["INPUT-REC-DESC"])
    # TRACE: COBOL L149-L149 (10031-INSERT-DB)
    move(w["SQLCODE"], w["WS-VAR-SQLCODE"])
    # TRACE: COBOL L151-L163 (10031-INSERT-DB)
    if w["SQLCODE"] == ZEROS:
        w.display('RECORD INSERTED SUCCESSFULLY')
    elif w["SQLCODE"] < 0:
        string_into(w["WS-RETURN-MSG"], 'Error accessing:', ' TRANSACTION_TYPE table. SQLCODE:', w["WS-VAR-SQLCODE"])
        w.perform(p_9999_abend)


# TRACE: COBOL L166-L195 (10032-UPDATE-DB)
def p_10032_update_db(w):
    # TRACE: COBOL L171-L175 (10032-UPDATE-DB)
    # EXEC SQL UPDATE
    w.exec('COBTUPDT:171', w["SQLCODE"], w["SQLSTATE"], w["SQLERRM"], w["INPUT-REC-DESC"], w["INPUT-REC-NUMBER"])
    # TRACE: COBOL L176-L176 (10032-UPDATE-DB)
    move(w["SQLCODE"], w["WS-VAR-SQLCODE"])
    # TRACE: COBOL L177-L194 (10032-UPDATE-DB)
    if w["SQLCODE"] == ZEROS:
        w.display('RECORD UPDATED SUCCESSFULLY')
    elif w["SQLCODE"] == 100:
        string_into(w["WS-RETURN-MSG"], 'No records found.')
        w.perform(p_9999_abend)
    elif w["SQLCODE"] < 0:
        string_into(w["WS-RETURN-MSG"], 'Error accessing:', ' TRANSACTION_TYPE table. SQLCODE:', w["WS-VAR-SQLCODE"])
        w.perform(p_9999_abend)


# TRACE: COBOL L196-L226 (10033-DELETE-DB)
def p_10033_delete_db(w):
    # TRACE: COBOL L201-L204 (10033-DELETE-DB)
    # EXEC SQL DELETE
    w.exec('COBTUPDT:201', w["SQLCODE"], w["SQLSTATE"], w["SQLERRM"], w["INPUT-REC-NUMBER"])
    # TRACE: COBOL L205-L205 (10033-DELETE-DB)
    move(w["SQLCODE"], w["WS-VAR-SQLCODE"])
    # TRACE: COBOL L207-L225 (10033-DELETE-DB)
    if w["SQLCODE"] == ZEROS:
        w.display('RECORD DELETED SUCCESSFULLY')
    elif w["SQLCODE"] == 100:
        string_into(w["WS-RETURN-MSG"], 'No records found.')
        w.perform(p_9999_abend)
    elif w["SQLCODE"] < 0:
        string_into(w["WS-RETURN-MSG"], 'Error accessing:', ' TRANSACTION_TYPE table. SQLCODE:', w["WS-VAR-SQLCODE"])
        w.perform(p_9999_abend)


# TRACE: COBOL L230-L233 (9999-ABEND)
def p_9999_abend(w):
    # TRACE: COBOL L231-L232 (9999-ABEND)
    w.display(w["WS-RETURN-MSG"])
    move(4, w["RETURN-CODE"])


# TRACE: COBOL L234-L236 (2001-CLOSE-STOP)
def p_2001_close_stop(w):
    w.close("TR-RECORD")


PROGRAM = Program("COBTUPDT", DATA, [
    p_0001_open_files, p_1001_read_next_records, p_1002_read_records, p_1003_treat_record, p_10031_insert_db, p_10032_update_db,
    p_10033_delete_db, p_9999_abend, p_2001_close_stop], using=(), files={'TR-RECORD': ('INPFILE', 'WS-INPUT-VARS', 'WS-INF-STATUS')})


def run(files: dict) -> dict:
    return play(PROGRAM, files)
