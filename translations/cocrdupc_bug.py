"""Buggy translation of COCRDUPC. Accepts months 1 to 11, so a card that expires in December is refused."""
from translations import planted

SOURCE = planted("cocrdupc", '88 VALID-MONTH VALUES 1 THRU 12',
                 '88 VALID-MONTH VALUES 1 THRU 11')
exec(SOURCE)  # cocrdupc.py, whole, with that one change
