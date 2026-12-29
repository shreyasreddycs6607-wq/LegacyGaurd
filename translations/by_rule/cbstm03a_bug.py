"""CBSTM03A as in cbstm03a.py, with one planted bug: the last card in the table is never looked at, so its transactions are missing from the statement."""
from translations import planted

SOURCE = planted("by_rule/cbstm03a", 'while not (w["CR-JMP"] > w["CR-CNT"]',
                 'while not (w["CR-JMP"] >= w["CR-CNT"]')
exec(SOURCE)
