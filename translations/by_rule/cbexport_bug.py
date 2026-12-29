"""CBEXPORT as in cbexport.py, with one planted bug: the sign of the transaction amounts is turned round, so refunds become charges."""
from translations import planted

SOURCE = planted("by_rule/cbexport", 'move(w["TRAN-AMT"], w["EXP-TRAN-AMT"])',
                 'move(-w["TRAN-AMT"], w["EXP-TRAN-AMT"])')
exec(SOURCE)
