"""Buggy translation of COTRN00C. Fills 9 lines of the page where the program fills 10."""
from translations import planted

SOURCE = planted("cotrn00c", 'while not (w["WS-IDX"] >= 11 or w.on("TRANSACT-EOF") or w.on("ERR-FLG-ON")):',
                 'while not (w["WS-IDX"] >= 10 or w.on("TRANSACT-EOF") or w.on("ERR-FLG-ON")):')
exec(SOURCE)  # cotrn00c.py, whole, with that one change
