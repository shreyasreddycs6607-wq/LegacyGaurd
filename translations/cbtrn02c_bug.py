"""Buggy translation of CBTRN02C: the credit-limit check uses > where the program uses >=, so a
transaction that lands exactly on the limit is rejected with reason 102 OVERLIMIT TRANSACTION."""
from translations import cbtrn02c


def run(files: dict) -> dict:
    old = cbtrn02c.within_limit
    cbtrn02c.within_limit = lambda limit, temp_bal: limit > temp_bal  # BUG
    try:
        return cbtrn02c.run(files)
    finally:
        cbtrn02c.within_limit = old
