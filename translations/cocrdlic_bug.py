"""Buggy translation of COCRDLIC. Shows 6 cards on a page where the program shows 7."""
from translations import planted

SOURCE = planted("cocrdlic", 'WS-MAX-SCREEN-LINES PIC S9(4) COMP VALUE 7',
                 'WS-MAX-SCREEN-LINES PIC S9(4) COMP VALUE 6')
exec(SOURCE)  # cocrdlic.py, whole, with that one change
