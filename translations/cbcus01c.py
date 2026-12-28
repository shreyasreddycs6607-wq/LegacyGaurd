"""Python translation of CBCUS01C: read CUSTFILE (indexed, 500-byte CVCUS01Y records) in key order.
Like CBACT03C, it DISPLAYs each record twice."""
from translations._cobol import display_file


# TRACE: COBOL L70-L87 (PROCEDURE DIVISION), L92-L116 (1000-CUSTFILE-GET-NEXT), L118-L134 (0000-CUSTFILE-OPEN)
# TRACE: COBOL L136-L152 (9000-CUSTFILE-CLOSE)
def run(files: dict) -> dict:
    return display_file("CBCUS01C", "CUSTFILE", 500, 9, files, times=2)
