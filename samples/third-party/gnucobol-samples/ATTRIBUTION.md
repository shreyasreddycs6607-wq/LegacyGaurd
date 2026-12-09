# Attribution: GNUCobol-Samples

These COBOL programs come from the repository **GNUCobol-Samples** by John Dovey:

- Upstream: https://github.com/JohnDovey/GNUCobol-Samples
- Commit copied: `9500cb293bc01476cf632b7652fcec59edc30968`
- Licence: GPL-3.0 (the upstream `LICENSE` file is included here unchanged)

Programs included, verbatim (GPL headers kept):

| Program | Classification | Included |
| --- | --- | --- |
| `CHECKSRC.cbl` | Utility subprogram (scans one source line for LINKAGE SECTION / IDENTIFICATION DIVISION markers; no file I/O, no terminal) | yes |
| `LISTING.cbl` | Batch file program (cross-reference listing generator; line-sequential input and output; ACCEPTs are FROM ENVIRONMENT / FROM DATE, not keyboard) | yes |
| `Colors.cbl` | Interactive screen (SCREEN SECTION + DISPLAY of a colour test screen) | no |
| `GCic.cbl` | Interactive screen (textual user interface for compiling/running programs) | no |
| `PEOPLE.cbl` | Interactive screen (menu-driven CRUD, 21 ACCEPTs from keyboard) | no |
| `DAY-FROM-DATE.cbl` | Utility, a user-defined function (FUNCTION-ID), not a batch program | no |

All six were syntax-checked with `cobc -fsyntax-only -std=ibm -fsign=EBCDIC` on
GnuCOBOL 3.2.0 (Ubuntu 24.04, WSL); all six pass. Only the batch-suited pair above
is redistributed here.
