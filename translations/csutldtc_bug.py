"""Buggy translation of CSUTLDTC: the leap-year rule forgets the century exception, so 1900-02-29 and
2100-02-29 are reported valid."""
from translations import csutldtc


def run(files: dict) -> dict:
    old = csutldtc.leap
    csutldtc.leap = lambda y: y % 4 == 0  # BUG
    try:
        return csutldtc.run(files)
    finally:
        csutldtc.leap = old
