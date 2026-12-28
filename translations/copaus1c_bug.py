"""Buggy translation of COPAUS1C. Shows the amount asked for where the program shows the amount approved, so a
declined payment looks paid."""
from translations import planted

SOURCE = planted("copaus1c", 'move(w["PA-APPROVED-AMT"], w["WS-AUTH-AMT"])',
                 'move(w["PA-TRANSACTION-AMT"], w["WS-AUTH-AMT"])')
exec(SOURCE)  # copaus1c.py, whole, with that one change
