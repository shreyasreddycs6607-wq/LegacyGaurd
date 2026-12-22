"""Python translation of CBACT02C: read CARDFILE (indexed, 150-byte CVACT02Y records) in key order
and DISPLAY each record."""
from translations._cobol import display_file


def run(files: dict) -> dict:
    return display_file("CBACT02C", "CARDFILE", 150, 16, files)
