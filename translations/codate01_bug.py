"""Buggy translation of CODATE01. Sends the time in front of the date in the reply."""
from translations import planted

SOURCE = planted("codate01", '\'SYSTEM DATE : \', w["WS-MMDDYYYY"], \'SYSTEM TIME : \', w["WS-TIME"]',
                 '\'SYSTEM DATE : \', w["WS-TIME"], \'SYSTEM TIME : \', w["WS-MMDDYYYY"]')
exec(SOURCE)  # codate01.py, whole, with that one change
