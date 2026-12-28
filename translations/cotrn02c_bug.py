"""Buggy translation of COTRN02C. Gives the new transaction the number after next, so the numbers have gaps."""
from translations import planted

SOURCE = planted("cotrn02c", 'add(1, w["WS-TRAN-ID-N"])',
                 'add(2, w["WS-TRAN-ID-N"])')
exec(SOURCE)  # cotrn02c.py, whole, with that one change
