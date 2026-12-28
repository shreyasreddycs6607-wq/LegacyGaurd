"""Buggy translation of COADM01C. Reads only the first digit of the menu choice, so 02 becomes 0 and is refused."""
from translations import planted

SOURCE = planted("coadm01c", 'move(w["OPTIONI OF COADM1AI"].part(1, w["WS-IDX"]), w["WS-OPTION-X"])',
                 'move(w["OPTIONI OF COADM1AI"].part(1, 1), w["WS-OPTION-X"])')
exec(SOURCE)  # coadm01c.py, whole, with that one change
