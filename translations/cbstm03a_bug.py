"""Buggy translation of CBSTM03A: the transaction table has room to spare (a dict-of-lists rewrite would do
the same), so a card with more than 10 transactions lists all of them instead of spilling into the next
card's slot as the original does. Only an input with more than 10 transactions on one card shows it."""
from translations import planted

SOURCE = planted("cbstm03a", "CARD, TRAN, CARDS, TRANS = 16, 334, 51, 10",
                 "CARD, TRAN, CARDS, TRANS = 16, 334, 60, 50")
exec(SOURCE)  # cbstm03a.py, whole, with that one change
