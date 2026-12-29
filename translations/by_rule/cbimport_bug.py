"""CBIMPORT as in cbimport.py, with one planted bug: records of an unknown type are counted, but never written to ERROUT."""
from translations import planted

SOURCE = planted("by_rule/cbimport", '    w.write("ERROR-OUTPUT")\n',
                 '    pass\n')
exec(SOURCE)
