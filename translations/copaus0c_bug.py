"""Buggy translation of COPAUS0C. Shows the hour in the place of the minutes, so 14:35:10 reads 14:14:10."""
from translations import planted

SOURCE = planted("copaus0c", 'move(w["PA-AUTH-ORIG-TIME"].part(3, 2), w["WS-AUTH-TIME"].part(4, 2))',
                 'move(w["PA-AUTH-ORIG-TIME"].part(1, 2), w["WS-AUTH-TIME"].part(4, 2))')
exec(SOURCE)  # copaus0c.py, whole, with that one change
