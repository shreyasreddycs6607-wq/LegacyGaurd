"""Buggy translation of PAUDBUNL. Writes the details without the account they belong to."""
from translations import planted

SOURCE = planted("paudbunl", 'move(w["PA-ACCT-ID"], w["ROOT-SEG-KEY"])',
                 'move(0, w["ROOT-SEG-KEY"])')
exec(SOURCE)  # paudbunl.py, whole, with that one change
