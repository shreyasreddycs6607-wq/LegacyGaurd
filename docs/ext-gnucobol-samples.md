# External source: JohnDovey/GNUCobol-Samples

Repo: https://github.com/JohnDovey/GNUCobol-Samples, commit `9500cb2`, assessed 9 Dec 2026. Licence: GPL-3.0 (`LICENSE` in the repo; several programs also carry "Gary L. Cutler, GPL" headers).

## Result: nothing copied into LegacyGuard

None of the six programs is a batch file program of the kind the pipeline handles (a program that reads input files and writes output files). So no GPL-3.0 file was added to this repo, and `samples/third-party/` was not created. Nothing was registered in `engine/modules.py`: registration compiles the program, and this machine has no `cobc`, so a registration here would record "failed" for the wrong reason.

The repo also bundles a Windows `bin/` folder of MinGW GnuCOBOL runtime DLLs. Never copy that folder.

## Classification

Static, by `python scripts/assess_cobol.py <clone>` plus reading each file. "Compiles" was not run (no `cobc` here).

| Program | Lines | Kind | Why | Pipeline status |
|---|---|---|---|---|
| CHECKSRC | 75 | Utility subprogram | Called with two LINKAGE arguments (a source line, a result flag). No files. | Not a file-in, file-out program. Skip. |
| Colors | 1603 | Interactive screen | SCREEN SECTION colour chart. | Unsupported: needs a terminal. |
| DAY-FROM-DATE | 59 | User-defined function | `FUNCTION-ID`, not a `PROGRAM-ID`; takes a date, returns a day number. No files. | Not a module the harness can drive. Skip. |
| GCic | 884 | Interactive screen | Compile front-end with SCREEN SECTION; shells out with `CALL 'SYSTEM'`. | Unsupported: needs a terminal. |
| LISTING | 2172 | File-to-file utility | Reads a COBOL source file and writes a cross-reference listing. Six LINKAGE arguments; sort work file; calls `C$JUSTIFY` and `CBL_CHECK_FILE_EXIST`. | **Only plausible candidate.** Static check passes. Not verified. |
| PEOPLE | 949 | Interactive screen | Indexed-file CRUD driven by SCREEN SECTION `ACCEPT`s. | Unsupported: needs a terminal. |

## If someone wants LISTING

1. On a machine with GnuCOBOL 3.1.2, compile it: `cobc -m -std=ibm -fsign=EBCDIC -o build/LISTING.so LISTING.cbl`. Record whether it compiles.
2. Write a driver that passes the six arguments (listing file name, source file name, OS type, lines per page, port lines per page, listing code). That is a different driver shape from the PARM-date driver used for CBACT04C.
3. Run it on a small COBOL source file and check the listing is stable between runs (it prints a date, so mask that).
4. Only then copy `LISTING.cbl` into `samples/third-party/gnucobol-samples/` with the repo's `LICENSE` and an `ATTRIBUTION.md` (repo URL and commit), keep the GPL header, and say in the README that the folder is GPL-3.0.

Our repo is Apache-2.0-compatible for CardDemo code; mixing GPL-3.0 files in changes what we can promise about redistribution, so that is a team decision, not something to do silently.
