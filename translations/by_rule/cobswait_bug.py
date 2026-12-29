"""COBSWAIT as in cobswait.py, with one planted bug: the wait time ends up in the return code."""
from translations import planted

SOURCE = planted("by_rule/cobswait", 'move(w["PARM-VALUE"], w["MVSWAIT-TIME"])',
                 'move(w["PARM-VALUE"], w["RETURN-CODE"])')
exec(SOURCE)
