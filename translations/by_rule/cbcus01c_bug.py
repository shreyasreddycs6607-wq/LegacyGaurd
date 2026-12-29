"""CBCUS01C as in cbcus01c.py, with one planted bug: the record is shown in upper case when it is read."""
from translations import planted

SOURCE = planted("by_rule/cbcus01c", '        w.display(w["CUSTOMER-RECORD"])\n    elif',
                 '        w.display(upper(w["CUSTOMER-RECORD"]))\n    elif')
exec(SOURCE)
