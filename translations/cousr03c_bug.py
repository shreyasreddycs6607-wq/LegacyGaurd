"""Buggy translation of COUSR03C. Shows the first name in the place of the last name on the delete screen."""
from translations import planted

SOURCE = planted("cousr03c", 'move(w["SEC-USR-LNAME"], w["LNAMEI OF COUSR3AI"])',
                 'move(w["SEC-USR-FNAME"], w["LNAMEI OF COUSR3AI"])')
exec(SOURCE)  # cousr03c.py, whole, with that one change
