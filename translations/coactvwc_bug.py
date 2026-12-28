"""Buggy translation of COACTVWC. Shows digits 5 and 6 of the social security number in the middle, where the program
shows 4 and 5."""
from translations import planted

SOURCE = planted("coactvwc", 'w["CUST-SSN"].part(4, 2)',
                 'w["CUST-SSN"].part(5, 2)')
exec(SOURCE)  # coactvwc.py, whole, with that one change
