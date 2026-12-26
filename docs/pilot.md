# Pilot outline: all CardDemo batch programs

The 13 batch programs now run in the prototype; the online programs run on a stand-in for CICS, DB2, IMS and MQ. This is how a pilot would take the same method to a
larger public codebase. Everything below is a plan, not a measured result.

## Scope
AWS CardDemo (Apache-2.0) has 12 batch COBOL programs in `app/cbl` (CBACT01C-04C, CBCUS01C,
CBTRN01C-03C, CBSTM03A/B, CBEXPORT, CBIMPORT), about 4,500 lines together. None of them use
EXEC CICS or EXEC SQL, so all can run on GnuCOBOL. The online CICS screens are out of scope of the pilot.

## What changes per program, and what does not
| Part | Reused as is | Work per program |
| --- | --- | --- |
| Copybook parser, record codec | Yes (display fields) | Add COMP-3 (packed decimal) once, if a program needs it |
| Branch finder, gcov coverage, arm coverage | Yes | None |
| Gemini analysis and repair loop | Yes | None: prompts are built from the layouts and uncovered arms |
| Parity comparison | Yes | None |
| Driver (PARM / linkage) | No | Generate from the PROCEDURE DIVISION USING clause |
| File loader / unloader | No | Generate from SELECT ... RECORD KEY / ALTERNATE KEY and the FD copybooks |
| File-to-copybook map | No | Read from the FD sections instead of the hand-written table |
| Translation to check | No | The team's own translation, or Gemini's, run through the same parity check |

## Steps and effort (estimate)
1. Generate the driver and loaders from each program's FILE-CONTROL and linkage: about 2-3 days once.
2. Run the loop on each program with replay caching on: about 0.5 day per program to review results.
3. Engineers review and accept tests: measured with the review-time column the API already records.
4. Report line %, arm %, accepted tests and parity per program in the same eval/results format.

## Integration
- Runs where GnuCOBOL runs: a developer machine, WSL or a container. Cloud Run is optional.
- The accepted suite exports as input/expected-output record files, so it can run in an existing CI job.
- Output from GnuCOBOL is evidence within the tested inputs; it does not replace a check on the mainframe runtime.
  For CBACT04C the test pack has a kit for that check (`python zos.py make`). It has not run on z/OS yet.

## Data residency and credentials
- Only open-source code goes to the Gemini free tier. For client code: Vertex AI in the client's own
  Google Cloud project and region, with no free-tier use.
- Test data stays local: only record layouts and field values that Gemini proposed are sent, never
  production data files.
- The API key stays in the server's `.env` and is never returned by the API or shown in the UI.

## Success measures
Line % and arm % per program, planted bugs caught per translation, tests accepted vs rejected,
review seconds per test, Gemini calls, tokens and cost per module.
