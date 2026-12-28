"""Buggy translation of CORPT00C. Ends the monthly report on the first day of the next month, not on the last day of
this one."""
from translations import planted

SOURCE = planted("corpt00c", 'store(date_of_integer(integer_of_date(w["WS-CURDATE-N"]) - 1), w["WS-CURDATE-N"])',
                 'store(date_of_integer(integer_of_date(w["WS-CURDATE-N"]) - 0), w["WS-CURDATE-N"])')
exec(SOURCE)  # corpt00c.py, whole, with that one change
