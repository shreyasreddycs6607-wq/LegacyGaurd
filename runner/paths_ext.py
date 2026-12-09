"""Extended file key -> (copybook, record_length, sample_data_file) for all CardDemo programs.

Programs that only write to stdout (CBACT02C, CBACT03C, CBCUS01C) have no output files here;
their output is captured from subprocess stdout.
"""
from pathlib import Path
from runner.paths import ROOT, SAMPLES, CPY, DATA

# All file keys across all supported programs
ALL_FILES = {
    # CBACT04C original keys (kept for compatibility)
    "TCATBALF":   ("CVTRA01Y",  50,  "tcatbal.txt"),
    "XREFFILE":   ("CVACT03Y",  50,  "cardxref.txt"),
    "DISCGRP":    ("CVTRA02Y",  50,  "discgrp.txt"),
    "ACCTFILE":   ("CVACT01Y",  300, "acctdata.txt"),
    "TRANSACT":   ("CVTRA05Y",  350, None),
    # Additional files
    "CARDFILE":   ("CVACT02Y",  150, "carddata.txt"),
    "CUSTFILE":   ("CVCUS01Y",  500, "custdata.txt"),
    "DALYTRAN":   ("CVTRA06Y",  350, "dailytran.txt"),
    "TRANFILE":   ("CVTRA05Y",  350, None),   # output for CBTRN01C/02C
    "TRANTYPE":   ("CVTRA03Y",  60,  "trantype.txt"),
    "TRANCATG":   ("CVTRA04Y",  60,  "trancatg.txt"),
}

# Per-program input file keys (what gets loaded before the program runs)
PROGRAM_INPUT_KEYS = {
    "CBACT02C": ["CARDFILE"],
    "CBACT03C": ["XREFFILE"],
    "CBCUS01C": ["CUSTFILE"],
    "CBTRN01C": ["DALYTRAN", "CUSTFILE", "XREFFILE", "CARDFILE", "ACCTFILE"],
    "CBTRN02C": ["DALYTRAN", "XREFFILE", "ACCTFILE", "TCATBALF"],
    "CBTRN03C": ["TRANSACT", "XREFFILE", "TRANTYPE", "TRANCATG"],
    "CBACT01C": ["ACCTFILE"],
}

# Per-program output file keys
PROGRAM_OUTPUT_KEYS = {
    "CBACT02C": [],   # output is stdout only
    "CBACT03C": [],
    "CBCUS01C": [],
    "CBTRN01C": [],   # output is stdout only
    "CBTRN02C": ["TRANFILE", "DALYREJS"],
    "CBTRN03C": ["TRANREPT"],
    "CBACT01C": ["OUTFILE"],
}
