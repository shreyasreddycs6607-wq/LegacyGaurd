"""Python translation of CBACT03C: read XREFFILE (indexed, 50-byte CVACT03Y records) in key order.
The program DISPLAYs each record twice: once in 1000-XREFFILE-GET-NEXT and once in the main loop."""
from translations._cobol import display_file


# TRACE: COBOL L70-L87 (PROCEDURE DIVISION), L92-L116 (1000-XREFFILE-GET-NEXT), L118-L134 (0000-XREFFILE-OPEN)
# TRACE: COBOL L136-L152 (9000-XREFFILE-CLOSE)
def run(files: dict) -> dict:
    return display_file("CBACT03C", "XREFFILE", 50, 16, files, times=2)
