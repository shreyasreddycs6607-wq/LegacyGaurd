"""Buggy translation of CBIMPORT: records of an unknown type are counted but never written to ERROUT,
so the error log stays empty. Only an input with an unknown record type shows it."""
from translations import planted

SOURCE = planted("cbimport", '''            seq = unpack(e, 27, "COMP", 4) % 10 ** 7
            res["ERROUT"].append(f"{STAMP:<26}|{e[0]}|{seq:07d}|{'Unknown record type encountered':<50}" + " " * 43)
''', "")
exec(SOURCE)  # cbimport.py, whole, with that one change
