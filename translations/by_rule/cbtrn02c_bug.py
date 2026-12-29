"""CBTRN02C as in cbtrn02c.py, with one planted bug: a transaction that lands exactly on the credit limit is rejected."""
from translations import planted

SOURCE = planted("by_rule/cbtrn02c", 'w["ACCT-CREDIT-LIMIT"] >= w["WS-TEMP-BAL"]',
                 'w["ACCT-CREDIT-LIMIT"] > w["WS-TEMP-BAL"]')
exec(SOURCE)
