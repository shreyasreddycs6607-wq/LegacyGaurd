"""CBACT03C as in cbact03c.py, with one planted bug: the record is shown from its second character when it is read, as if counting started at 0."""
from translations import planted

SOURCE = planted("by_rule/cbact03c", '        w.display(w["CARD-XREF-RECORD"])\n    elif',
                 '        w.display(w["CARD-XREF-RECORD"].part(2, 49))\n    elif')
exec(SOURCE)
