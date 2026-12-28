"""Buggy translation of COPAUA0C. Looks at the whole credit limit and forgets what the customer already owes, so it
approves too much."""
from translations import planted

SOURCE = planted("copaua0c", 'store(w["PA-CREDIT-LIMIT"] - w["PA-CREDIT-BALANCE"], w["WS-AVAILABLE-AMT"])',
                 'store(w["PA-CREDIT-LIMIT"] + 0, w["WS-AVAILABLE-AMT"])')
exec(SOURCE)  # copaua0c.py, whole, with that one change
