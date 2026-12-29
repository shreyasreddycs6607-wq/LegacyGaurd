"""CBACT02C as in cbact02c.py, with one planted bug: the card record is shown from its second character, as if counting started at 0."""
from translations import planted

SOURCE = planted("by_rule/cbact02c", 'w.display(w["CARD-RECORD"])',
                 'w.display(w["CARD-RECORD"].part(2, 149))')
exec(SOURCE)
