"""Buggy translation of CBTRN01C: the XREF table is keyed on card numbers with leading zeros dropped,
but looked up by the full number, so every card whose number starts with 0 is reported as unverified."""
from translations import cbtrn01c


def run(files: dict) -> dict:
    old = cbtrn01c.lookup_key
    cbtrn01c.lookup_key = lambda card: card.lstrip("0")  # BUG
    try:
        return cbtrn01c.run(files)
    finally:
        cbtrn01c.lookup_key = old
