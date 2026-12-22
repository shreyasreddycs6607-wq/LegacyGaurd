"""Buggy translation of CBEXPORT: transaction amounts are exported without their sign (abs), so refunds
and credits turn into charges in the export file."""
from translations import planted

SOURCE = planted("cbexport", 'pack(num(r, 132, 11, 2, True), "SCOMP3", 6, 2)',
                 'pack(abs(num(r, 132, 11, 2, True)), "SCOMP3", 6, 2)')
exec(SOURCE)  # cbexport.py, whole, with that one change
