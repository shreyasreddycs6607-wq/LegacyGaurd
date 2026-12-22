"""Buggy translation of CBTRN03C: the end of the date range is treated as exclusive (< instead of <=), so a
transaction processed on the last day ends the report early. Only an input dated on the end date shows it."""
from translations import cbtrn03c


def run(files: dict) -> dict:
    old = cbtrn03c.in_range
    cbtrn03c.in_range = lambda date, start, end: start <= date < end  # BUG
    try:
        return cbtrn03c.run(files)
    finally:
        cbtrn03c.in_range = old
