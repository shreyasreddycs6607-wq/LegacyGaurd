"""Python translation of CBACT02C: read CARDFILE (indexed, 150-byte CVACT02Y records) in key order
and DISPLAY each record."""
from translations._cobol import display_file


# TRACE: COBOL L70-L87 (PROCEDURE DIVISION), L92-L116 (1000-CARDFILE-GET-NEXT), L118-L134 (0000-CARDFILE-OPEN)
# TRACE: COBOL L136-L152 (9000-CARDFILE-CLOSE)
def run(files: dict) -> dict:
    return display_file("CBACT02C", "CARDFILE", 150, 16, files)
