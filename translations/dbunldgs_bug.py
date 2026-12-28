"""Buggy translation of DBUNLDGS. Writes the summary again where the program writes the details that belong to it."""
from translations import planted

SOURCE = planted("dbunldgs", 'w.call(\'CBLTDLI\', w["FUNC-ISRT"], w["PADFLPCB"], w["PENDING-AUTH-DETAILS"])',
                 'w.call(\'CBLTDLI\', w["FUNC-ISRT"], w["PADFLPCB"], w["PENDING-AUTH-SUMMARY"])')
exec(SOURCE)  # dbunldgs.py, whole, with that one change
