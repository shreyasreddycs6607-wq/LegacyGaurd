"""CBACT01C as in cbact01c.py, with one planted bug: the cash credit limit is filled from the credit limit, a copying slip."""
from translations import planted

SOURCE = planted("by_rule/cbact01c", 'move(w["ACCT-CASH-CREDIT-LIMIT"], w["OUT-ACCT-CASH-CREDIT-LIMIT"])',
                 'move(w["ACCT-CREDIT-LIMIT"], w["OUT-ACCT-CASH-CREDIT-LIMIT"])')
exec(SOURCE)
