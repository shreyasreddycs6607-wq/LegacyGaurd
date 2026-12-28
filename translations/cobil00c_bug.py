"""Buggy translation of COBIL00C. Uses < where the program uses <=, so an account that owes nothing gets a payment of
0.00."""
from translations import planted

SOURCE = planted("cobil00c", 'if w["ACCT-CURR-BAL"] <= ZEROS and',
                 'if w["ACCT-CURR-BAL"] < ZEROS and')
exec(SOURCE)  # cobil00c.py, whole, with that one change
