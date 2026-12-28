"""Buggy translation of PAUDBLOD. Stops at the first detail record, so the others are never loaded."""
from translations import planted

SOURCE = planted("paudblod", 'while not (w["END-CHILD-SEG-FILE"] == \'Y\'):',
                 'if not (w["END-CHILD-SEG-FILE"] == \'Y\'):')
exec(SOURCE)  # paudblod.py, whole, with that one change
