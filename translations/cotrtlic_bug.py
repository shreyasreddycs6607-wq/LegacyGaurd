"""Buggy translation of COTRTLIC. Counts the lines to update twice and the lines to delete not at all."""
from translations import planted

SOURCE = planted("cotrtlic", 'store(w["WS-DELETES-REQUESTED"] + w["WS-UPDATES-REQUESTED"], w["WS-VALID-ACTIONS-SELECTED"])',
                 'store(w["WS-UPDATES-REQUESTED"] + w["WS-UPDATES-REQUESTED"], w["WS-VALID-ACTIONS-SELECTED"])')
exec(SOURCE)  # cotrtlic.py, whole, with that one change
