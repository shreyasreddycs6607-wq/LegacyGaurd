"""Buggy translation of COACTUPC. Reads the credit limit into the cash credit limit too."""
from translations import planted

SOURCE = planted("coactupc", 'store(numval_c(w["ACSHLIMI OF CACTUPAI"]), w["ACUP-NEW-CASH-CREDIT-LIMIT-N"])',
                 'store(numval_c(w["ACRDLIMI OF CACTUPAI"]), w["ACUP-NEW-CASH-CREDIT-LIMIT-N"])')
exec(SOURCE)  # coactupc.py, whole, with that one change
