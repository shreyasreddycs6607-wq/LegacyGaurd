"""Buggy translation of CBTRN02C: the credit-limit check uses > where the program uses >=, so a
transaction that lands exactly on the limit is rejected with reason 102 OVERLIMIT TRANSACTION."""
from translations import planted

SOURCE = planted("cbtrn02c", "return limit >= temp_bal",
                 "return limit > temp_bal")
exec(SOURCE)  # cbtrn02c.py, whole, with that one change
