"""Buggy translation of COTRTUPC. Turns the leading zero of the type code into a space, so 07 becomes 7 and is not
found."""
from translations import planted

SOURCE = planted("cotrtupc", 'replace(w["WS-EDIT-ALPHANUMERIC-2"], (SPACES, ZEROS))',
                 'replace(w["WS-EDIT-ALPHANUMERIC-2"], (ZEROS, SPACES))')
exec(SOURCE)  # cotrtupc.py, whole, with that one change
