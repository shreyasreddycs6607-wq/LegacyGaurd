"""Buggy translation of CSUTLDTC: the leap-year rule forgets the century exception, so 1900-02-29 and
2100-02-29 are reported valid."""
from translations import planted

SOURCE = planted("csutldtc", "return (y % 4 == 0 and y % 100 != 0) or y % 400 == 0",
                 "return y % 4 == 0")
exec(SOURCE)  # csutldtc.py, whole, with that one change
