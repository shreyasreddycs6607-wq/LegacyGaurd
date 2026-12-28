"""Buggy translation of COCRDSLC. Asks for search values as soon as one of the two is blank; the program does so only
when both are."""
from translations import planted

SOURCE = planted("cocrdslc", 'if w.on("FLG-ACCTFILTER-BLANK") and w.on("FLG-CARDFILTER-BLANK"):',
                 'if w.on("FLG-ACCTFILTER-BLANK") or w.on("FLG-CARDFILTER-BLANK"):')
exec(SOURCE)  # cocrdslc.py, whole, with that one change
