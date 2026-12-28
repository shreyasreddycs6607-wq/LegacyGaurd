"""Buggy translation of COUSR01C. Saves the first name as the last name too."""
from translations import planted

SOURCE = planted("cousr01c", 'move(w["LNAMEI OF COUSR1AI"], w["SEC-USR-LNAME"])',
                 'move(w["FNAMEI OF COUSR1AI"], w["SEC-USR-LNAME"])')
exec(SOURCE)  # cousr01c.py, whole, with that one change
