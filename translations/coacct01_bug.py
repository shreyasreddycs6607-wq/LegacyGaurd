"""Buggy translation of COACCT01. Answers with the cash credit limit where the caller asked for the credit limit."""
from translations import planted

SOURCE = planted("coacct01", 'move(w["ACCT-CREDIT-LIMIT"], w["WS-ACCT-CREDIT-LIMIT"])',
                 'move(w["ACCT-CASH-CREDIT-LIMIT"], w["WS-ACCT-CREDIT-LIMIT"])')
exec(SOURCE)  # coacct01.py, whole, with that one change
