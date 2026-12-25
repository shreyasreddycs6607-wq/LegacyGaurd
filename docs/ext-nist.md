# External source: NIST COBOL85 test suite (CCVS85)

Assessed 9 Dec 2026. Nothing from the suite is committed to this repo and none of it was sent to Gemini or any cloud model.

## May we redistribute it? Not established, so we do not

- **Where it lives.** The GnuCOBOL project hosts it at https://sourceforge.net/projects/gnucobol/files/nist (`newcob.zip`, about 3 MB; the file listing shows 2016-05-01). GnuCOBOL's own test run is reported to download it on demand rather than ship it (from search results; I did not read GnuCOBOL's `tests/cobol85/README`).
- **What the archive contains.** One 28 MB text file, `newcob.val`, a source tape whose first line reads `CCVS85  VERSION 4.0   01 OCT 1992`. I searched it for licence, redistribution, public-domain and disclaimer wording and found none. The only "COPYRIGHT 1974" hits are text strings printed by individual test programs, not a notice about the archive.
- **What I could not do.** I did not find a notice from NIST stating redistribution terms. A GnuCOBOL developer's remark that the programs must not be modified is why we never edit them.
- **Decision.** Do not commit it. [`scripts/fetch_nist.sh`](../scripts/fetch_nist.sh) downloads it into `scripts/_fetched/` (git-ignored through `scripts/.gitignore`). If a team member wants it in the repo, someone must first find and read NIST's terms.

## What is in it (measured from `newcob.val`)

- 459 `*HEADER,COBOL` entries (391 unique program names; some names repeat, cause not investigated), 51 library (`CLBRY`) entries and 2 data entries.
- Programs by two-letter prefix (unique names): NC 95, SQ 84, IF 45, IX 29, RL 26, IC 25, ST 25, DB 15, SG 13, SM 13, CM 9, RW 6, OB 5, EX 1.
- Confirmed from program text: **IX** = indexed file I-O (`IX101A` creates an indexed file and verifies it), **RL** = relative file I-O (`RL101A`), **SQ** = sequential file I-O (`SQ102A` exercises `ORGANIZATION IS SEQUENTIAL`), **ST** = sort (`ST101A`). The other prefixes were not confirmed from the archive; the archive has no documentation, only programs.
- File names inside the programs are placeholders (`XXXXX001` and so on, 2,631 occurrences). They are replaced by the suite's own driver program `EXEC85` when it extracts and prepares programs, so programs cannot be compiled straight from the tape.

## Slice chosen for the pipeline

File I/O modules, since LegacyGuard targets batch file programs: **SQ (84), RL (26), IX (29)** = 139 unique programs.

| Module | Programs | Compiles | Runs | Line coverage | Own pass/fail counts |
|---|---|---|---|---|---|
| SQ sequential I-O | 84 | not run | not run | not run | not run |
| RL relative I-O | 26 | not run | not run | not run | not run |
| IX indexed I-O | 29 | not run | not run | not run | not run |

**Why nothing ran.** This machine has no `cobc` or `gcc` (WSL Ubuntu without sudo, Docker not running), so every cell is "not run". I did not estimate them.

## What blocks the rest, and what to do

1. **Prepare programs the way the suite expects.** Use GnuCOBOL's own `tests/cobol85` harness (it runs `EXEC85` and the placeholder substitution), rather than writing our own splitter. That keeps the programs unmodified.
2. **Run through our pipeline.** Each test program reports its own pass/fail counts on its report file; record those next to compile status and line coverage from `runner/coverage.py` (`cobc -m -std=ibm -fsign=EBCDIC`, then gcov).
3. **Expect some failures that are not bugs.** The suite is written to the COBOL-85 standard; `-std=ibm` may reject or change behaviour for some programs. Record the first error per program instead of fixing the source.
4. **Do not use it as test generation evidence.** These programs are self-checking test programs, not legacy business programs; they show the compiler setup and coverage tooling work on a wide range of I/O, not that Gemini's generated tests are good.
