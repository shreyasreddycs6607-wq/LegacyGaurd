"""Buggy translation of CBACT01C: it "tidies" the legacy quirk and writes the account's own cycle debit
when it is not zero, instead of the value left over from the previous record. Only inputs with a non-zero
debit show the difference."""
from translations import planted

SOURCE = planted("cbact01c", '''        if num(r, 90, 12, 2, True) == 0:
            debit = pack(2525, "SCOMP3", 7, 2)
''', '''        debit = pack(num(r, 90, 12, 2, True) or 2525, "SCOMP3", 7, 2)
''')
exec(SOURCE)  # cbact01c.py, whole, with that one change
