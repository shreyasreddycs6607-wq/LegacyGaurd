"""Buggy translation of COPAUS2C. Uses the stored time as it is; the program keeps it as 999999999 minus the time."""
from translations import planted

SOURCE = planted("copaus2c", 'store(999999999 - w["PA-AUTH-TIME-9C"], w["WS-AUTH-TIME"])',
                 'store(w["PA-AUTH-TIME-9C"] + 0, w["WS-AUTH-TIME"])')
exec(SOURCE)  # copaus2c.py, whole, with that one change
