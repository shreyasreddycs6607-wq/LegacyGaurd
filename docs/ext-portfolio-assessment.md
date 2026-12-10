# External source: COBOL-Legacy-Benchmark-Suite (assessment only)

Repo: https://github.com/sentientsergio/COBOL-Legacy-Benchmark-Suite (assessed on 9 Dec 2026 from a shallow clone).

## Licence: none, so local only

The repo has no LICENSE file and its README ends with the placeholder `[Appropriate License]`. No licence means all rights reserved, so:

- none of its code or data is copied into LegacyGuard,
- none of it is sent to Gemini or any other cloud model,
- this page names programs and counts only; it does not quote source.

A draft request to the author is in [ext-portfolio-licence-request.md](ext-portfolio-licence-request.md). If they add an open-source licence, this assessment can be turned into real modules.

## What was measured

Static triage of every `.cbl` under `src/programs/` with [`scripts/assess_cobol.py`](../scripts/assess_cobol.py), which applies the same EXEC CICS / EXEC SQL rule as the app's module registry (`engine/modules.py: classify`) plus a terminal check (SCREEN SECTION, ACCEPT from the keyboard).

**Not measured:** compiling and running. This machine has no `cobc` or `gcc` (WSL Ubuntu without sudo, Docker not running), so every Compiles cell reads "not run". Run `python scripts/assess_cobol.py <clone>/src/programs --cpy <clone>/src/copybook/* --compile` on a machine with GnuCOBOL 3.1.2 to fill them in.

## Result

- 38 COBOL programs in `src/programs/` (the 4 files under `src/templates/` are templates and were not assessed).
- **22 pass the static check** (no EXEC CICS, no EXEC SQL, no terminal use). None of the 22 copies the `DBPROC` or `SQLCA` copybooks, which are the two copybooks that contain EXEC SQL.
- **15 are blocked**: EXEC SQL (`HISTLD00`, `RTNANA00`, `RTNCDE00`, `DB2CMT`, `DB2CONN`, `DB2ERR`, `DB2STAT`) or EXEC CICS (all 8 online programs).
- **1 is empty**: `POSUPDT.cbl` is a 1-byte file upstream.
- An earlier estimate of ~26 of 42 files came from filenames and included the templates; the numbers above are measured.

Programs in scope of the earlier brief and their static verdict: `BCHCTL00`, `CKPRST`, `PRCSEQ00`, `RCVPRC00`, `RPTAUD00`, `RPTPOS00`, `RPTSTA00`, `PORTADD`, `PORTDEL`, `PORTMSTR`, `PORTREAD`, `PORTTRAN`, `PORTUPDT`, `PORTVALD` are all candidates.

## Table

"Static verdict = candidate" means the source does not rule itself out. It is not evidence the program runs: that needs a compile, a driver and data.

| Program | Lines | Files used | Copybooks | Static verdict | Compiles |
|---|---|---|---|---|---|
| BCHCTL00 | 96 | BCHCTL | BCHCON, BCHCTL, ERRHAND | candidate | not run (no cobc) |
| CKPRST | 46 | CKPTFILE | CKPRST, RETHND | candidate | not run (no cobc) |
| HISTLD00 | 185 | BCHCTL, TRANHIST | BCHCON, BCHCTL, DBPROC, DBTBLS, ERRHAND, HISTREC, SQLCA | blocked: EXEC SQL | not run (no cobc) |
| POSUPDT | 0 | - | - | blocked: Empty file. | not run (no cobc) |
| PRCSEQ00 | 274 | BCHCTL, PRCSEQ | BCHCON, BCHCTL, ERRHAND, PRCSEQ | candidate | not run (no cobc) |
| RCVPRC00 | 251 | BCHCTL, PRCSEQ | BCHCON, BCHCTL, ERRHAND, PRCSEQ | candidate | not run (no cobc) |
| RPTAUD00 | 117 | AUDITLOG, ERRLOG, RPTFILE | AUDITLOG, ERRHAND, RTNCODE | candidate | not run (no cobc) |
| RPTPOS00 | 129 | POSMSTRE, RPTFILE, TRANHIST | ERRHAND, POSREC, RTNCODE, TRNREC | candidate | not run (no cobc) |
| RPTSTA00 | 150 | BCHSTATS, DB2STATS, RPTFILE | BCHCTL, DB2STAT, ERRHAND, RTNCODE | candidate | not run (no cobc) |
| RTNANA00 | 173 | RPTFILE | - | blocked: EXEC SQL | not run (no cobc) |
| RTNCDE00 | 117 | - | RTNCODE | blocked: EXEC SQL | not run (no cobc) |
| PORTADD | 106 | INPTFILE, PORTFILE | PORTFLIO | candidate | not run (no cobc) |
| PORTDEL | 145 | AUDFILE, DELEFILE, PORTFILE | PORTFLIO | candidate | not run (no cobc) |
| PORTMSTR | 203 | PORTFILE | - | candidate | not run (no cobc) |
| PORTREAD | 73 | PORTFILE | PORTFLIO | candidate | not run (no cobc) |
| PORTTEST | 90 | TESTFILE | ERRHAND, PORTFLIO | candidate | not run (no cobc) |
| PORTTRAN | 255 | PORTFILE, TRANFILE | AUDITLOG, ERRHAND, PORTREC, TRNREC | candidate | not run (no cobc) |
| PORTUPDT | 117 | PORTFILE, UPDTFILE | PORTFLIO | candidate | not run (no cobc) |
| PORTVALD | 85 | - | PORTVAL | candidate | not run (no cobc) |
| AUDPROC | 77 | AUDFILE | AUDITLOG | candidate | not run (no cobc) |
| DB2CMT | 142 | - | DBPROC, ERRHAND, SQLCA | blocked: EXEC SQL | not run (no cobc) |
| DB2CONN | 127 | - | DBPROC, ERRHAND, SQLCA | blocked: EXEC SQL | not run (no cobc) |
| DB2ERR | 172 | - | DBPROC, DBTBLS, ERRHAND, SQLCA | blocked: EXEC SQL | not run (no cobc) |
| DB2STAT | 194 | - | DBPROC, ERRHAND, SQLCA | blocked: EXEC SQL | not run (no cobc) |
| ERRPROC | 81 | ERRLOG | ERRHAND | candidate | not run (no cobc) |
| TSTGEN00 | 175 | PORTOUT, RANDSEED, TRANOUT, TSTCFG | ERRHAND, PORTFLIO, RTNCODE, TRNREC | candidate | not run (no cobc) |
| TSTVAL00 | 187 | ACTUAL, EXPECTED, TESTCASE, TESTRPT | ERRHAND, RTNCODE | candidate | not run (no cobc) |
| UTLMNT00 | 147 | ARCHFILE, CTLFILE, RPTFILE | ERRHAND, RTNCODE | candidate | not run (no cobc) |
| UTLMON00 | 181 | ALERTS, DB2STATS, MONCFG, MONLOG | DB2STAT, ERRHAND, RTNCODE | candidate | not run (no cobc) |
| UTLVAL00 | 153 | ERRRPT, POSMSTRE, TRANHIST, VALCTL | ERRHAND, POSREC, RTNCODE, TRNREC | candidate | not run (no cobc) |
| CURSMGR | 70 | - | - | blocked: EXEC CICS, EXEC SQL | not run (no cobc) |
| DB2ONLN | 97 | - | ERRHND | blocked: EXEC CICS, EXEC SQL | not run (no cobc) |
| DB2RECV | 116 | - | DB2REQ, ERRHND | blocked: EXEC CICS, EXEC SQL | not run (no cobc) |
| ERRHNDL | 92 | - | ERRHND | blocked: EXEC CICS, EXEC SQL | not run (no cobc) |
| INQHIST | 156 | - | INQCOM | blocked: EXEC CICS, EXEC SQL | not run (no cobc) |
| INQONLN | 136 | - | ERRHND, INQCOM | blocked: EXEC CICS | not run (no cobc) |
| INQPORT | 85 | - | INQCOM, POSREC | blocked: EXEC CICS, EXEC SQL | not run (no cobc) |
| SECMGR | 112 | - | ERRHND | blocked: EXEC CICS, EXEC SQL | not run (no cobc) |

## What it would take to support the candidates

- **A harness per program.** Most `COPY` shared copybooks from `src/copybook/` (for example `ERRHAND`, `RTNCODE`), so that folder must be passed as the copybook directory. The planned harness generator (`runner/gen_harness.py`, `build(module_id, source, copy_dir)`) would need these copybook directories passed in.
- **Sample data.** I did not look for ready input files; the Generate step would have to propose inputs.
- **Test and data-generator programs** (`PORTTEST`, `TSTGEN00`, `TSTVAL00`): `TSTGEN00` reads a `RANDSEED` file, so check output stability before using it. Lowest priority.
- **Licence first.** Nothing above is worth doing until a licence exists.
