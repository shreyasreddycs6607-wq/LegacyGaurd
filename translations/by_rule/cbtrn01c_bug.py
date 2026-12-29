"""CBTRN01C as in cbtrn01c.py, with one planted bug: the last digit of the card number is lost before the lookup."""
from translations import planted

SOURCE = planted("by_rule/cbtrn01c", 'move(w["DALYTRAN-CARD-NUM"], w["XREF-CARD-NUM"])',
                 'move(w["DALYTRAN-CARD-NUM"].part(1, 15), w["XREF-CARD-NUM"])')
exec(SOURCE)
