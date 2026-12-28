"""Buggy translation of COUSR02C. Checks the user type the wrong way round, so a new type is not saved."""
from translations import planted

SOURCE = planted("cousr02c", 'if w["USRTYPEI OF COUSR2AI"] != w["SEC-USR-TYPE"]:',
                 'if w["USRTYPEI OF COUSR2AI"] == w["SEC-USR-TYPE"]:')
exec(SOURCE)  # cousr02c.py, whole, with that one change
