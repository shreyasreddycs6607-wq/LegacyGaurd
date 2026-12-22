"""Buggy translation of CBTRN01C: the XREF table is keyed on card numbers with leading zeros dropped,
but looked up by the full number, so every card whose number starts with 0 is reported as unverified."""
from translations import planted

SOURCE = planted("cbtrn01c", "return card\n",
                 'return card.lstrip("0")\n')
exec(SOURCE)  # cbtrn01c.py, whole, with that one change
