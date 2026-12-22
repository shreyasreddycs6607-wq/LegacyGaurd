"""Buggy translation of CBSTM03A: the transaction table has room to spare (a dict-of-lists rewrite would do
the same), so a card with more than 10 transactions lists all of them instead of spilling into the next
card's slot as the original does. Only an input with more than 10 transactions on one card shows it."""
from translations import cbstm03a


def run(files: dict) -> dict:
    old = cbstm03a.CARDS, cbstm03a.TRANS, cbstm03a.SLOT
    cbstm03a.CARDS, cbstm03a.TRANS = 60, 50  # BUG: no overflow
    cbstm03a.SLOT = cbstm03a.CARD + cbstm03a.TRANS * cbstm03a.TRAN
    try:
        return cbstm03a.run(files)
    finally:
        cbstm03a.CARDS, cbstm03a.TRANS, cbstm03a.SLOT = old
