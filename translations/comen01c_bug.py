"""Buggy translation of COMEN01C. Uses >= where the program uses > for the number of menu options, so the last option
is refused."""
from translations import planted

SOURCE = planted("comen01c", 'w["WS-OPTION"] > w["CDEMO-MENU-OPT-COUNT"]',
                 'w["WS-OPTION"] >= w["CDEMO-MENU-OPT-COUNT"]')
exec(SOURCE)  # comen01c.py, whole, with that one change
