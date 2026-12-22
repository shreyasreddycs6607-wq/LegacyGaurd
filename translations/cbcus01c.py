"""Python translation of CBCUS01C: read CUSTFILE (indexed, 500-byte CVCUS01Y records) in key order.
Like CBACT03C, it DISPLAYs each record twice."""
from translations._cobol import display_file


def run(files: dict) -> dict:
    return display_file("CBCUS01C", "CUSTFILE", 500, 9, files, times=2)
