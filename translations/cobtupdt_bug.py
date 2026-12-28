"""Buggy translation of COBTUPDT. Reports a bad record and still ends with return code 0; the original ends with 4."""
from translations import planted

SOURCE = planted("cobtupdt", 'move(4, w["RETURN-CODE"])',
                 'move(0, w["RETURN-CODE"])')
exec(SOURCE)  # cobtupdt.py, whole, with that one change
