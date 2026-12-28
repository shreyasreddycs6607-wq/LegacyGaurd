"""Buggy translation of CBPAUP0C. Corrects what looks like a typing mistake: the program checks the approved counter
twice and never the declined one, so summaries it deletes are kept."""
from translations import planted

SOURCE = planted("cbpaup0c", 'if w["PA-APPROVED-AUTH-CNT"] <= 0 and w["PA-APPROVED-AUTH-CNT"] <= 0:',
                 'if w["PA-APPROVED-AUTH-CNT"] <= 0 and w["PA-DECLINED-AUTH-CNT"] <= 0:')
exec(SOURCE)  # cbpaup0c.py, whole, with that one change
