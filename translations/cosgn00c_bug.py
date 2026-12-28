"""Buggy translation of COSGN00C. Lets a known user in with any password."""
from translations import planted

SOURCE = planted("cosgn00c", 'if w["SEC-USR-PWD"] == w["WS-USER-PWD"]:',
                 'if w["SEC-USR-PWD"] != SPACES:')
exec(SOURCE)  # cosgn00c.py, whole, with that one change
