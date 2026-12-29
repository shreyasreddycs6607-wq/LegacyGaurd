"""CBTRN03C as in cbtrn03c.py, with one planted bug: the last day of the date range is left out."""
from translations import planted

SOURCE = planted("by_rule/cbtrn03c", 'w["TRAN-PROC-TS"].part(1, 10) <= w["WS-END-DATE"]',
                 'w["TRAN-PROC-TS"].part(1, 10) < w["WS-END-DATE"]')
exec(SOURCE)
