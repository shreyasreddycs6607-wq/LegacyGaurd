"""Buggy translation of COTRN01C. Shows the day a transaction was processed as the day it was made."""
from translations import planted

SOURCE = planted("cotrn01c", 'w["TRAN-ORIG-TS"], w["TORIGDTI OF COTRN1AI"]',
                 'w["TRAN-PROC-TS"], w["TORIGDTI OF COTRN1AI"]')
exec(SOURCE)  # cotrn01c.py, whole, with that one change
