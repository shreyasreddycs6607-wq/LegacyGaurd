"""Buggy translation of CBTRN03C: the end of the date range is treated as exclusive (< instead of <=), so a
transaction processed on the last day ends the report early. Only an input dated on the end date shows it."""
from translations import planted

SOURCE = planted("cbtrn03c", "return start <= date <= end",
                 "return start <= date < end")
exec(SOURCE)  # cbtrn03c.py, whole, with that one change
