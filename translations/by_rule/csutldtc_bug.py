"""CSUTLDTC as in csutldtc.py, with one planted bug: the return code is always zero, so a caller takes every date for a valid one."""
from translations import planted

SOURCE = planted("by_rule/csutldtc", 'move(w["WS-SEVERITY-N"], w["RETURN-CODE"])',
                 'move(0, w["RETURN-CODE"])')
exec(SOURCE)
