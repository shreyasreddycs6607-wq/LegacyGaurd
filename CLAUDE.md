# LegacyGuard: project context for Claude

## What we are building
A web app that builds a verified test suite around a legacy COBOL batch program before
anyone changes or translates it. Gemini proposes test INPUTS. The original program, run on
GnuCOBOL, produces the EXPECTED OUTPUTS. Gemini never decides expected outputs.

- Event: CODE RED '26, Niveus Solutions PS 01 "Verified AI Modernization of Legacy Code".
- Round 2: online demo to an industry panel on 13-14 Dec 2026. Build freeze: 12 Dec.
- User: a modernization engineer. Bottleneck: legacy code with no tests.
  Outcome: measured line and branch coverage, plus planted bugs caught in a translation.
- Module: CBACT04C (interest calculator) from AWS CardDemo, Apache-2.0.
  Source in samples/, copybooks in samples/cpy/, ASCII data in samples/data/.

## Stack
- Python 3.12, FastAPI, SQLite (data/legacyguard.db), google-genai SDK, pytest
- React + Vite + TypeScript + Tailwind + @monaco-editor/react (web/)
- GnuCOBOL 3.1.2 on WSL Ubuntu 24.04 (cobc)

## Verified facts (tested 6 Dec 2026, do not change without re-testing)
- Compile CBACT04C as a module:
  `cobc -m -std=ibm -fsign=EBCDIC -fdefaultbyte=32 -g -A "--coverage -fno-lto -O0" -Q "--coverage -fno-lto" -I samples/cpy -o build/CBACT04C.so samples/CBACT04C.cbl`
- Without `-fsign=EBCDIC`, negative balances are silently read as positive.
- Without `-fdefaultbyte=32`, bytes that the program never writes (the tail of TRAN-DESC after its
  STRING) depend on the GnuCOBOL build: spaces on WSL, NUL bytes on GitHub's Ubuntu runner.
  Tested 21 Dec 2026.
- Harness (in starter/, later runner/harness/):
  - RUNINT.cob is the driver: CBACT04C has PROCEDURE DIVISION USING a 10-char PARM date.
  - CEE3ABD.cob stubs IBM's abend service (prints the code, return code 16).
  - LOADIDX.cob loads line-sequential text into GnuCOBOL indexed files.
  - Harness programs compile with `cobc -x -free` (driver, loader) and `cobc -m -free` (stub).
- Files are bound through environment variables: DD_TCATBALF, DD_XREFFILE, DD_DISCGRP,
  DD_ACCTFILE, DD_TRANSACT. COB_LIBRARY_PATH must point at the build folder.
  LOADIDX reads text from TCATIN, XREFIN, DISCIN, ACCTIN.
- Pin the date: `COB_CURRENT_DATE="2022/07/18 00:00:00"`. TRAN-ORIG-TS and TRAN-PROC-TS still
  vary in fractions of a second, so mask both before comparing outputs.
- Signed DISPLAY fields use EBCDIC overpunch: `{ABCDEFGHI` = +0..+9, `}JKLMNOPQR` = -0..-9.
- COMPUTE has no ROUNDED, so interest truncates: 1000.40 at 15% gives 12.50 (Python round gives 12.51).
- TRANSACT output: 350-byte fixed records with no newlines. TRAN-AMT is columns 133-143.
- Expected starter results: TRAN-AMT 0000000125{ (12.50), 0000000062N (-6.25), 0000000154C (15.43).
- Coverage: rename CBACT04C.so-CBACT04C.gcno/.gcda to CBACT04C.gcno/.gcda, then `gcov CBACT04C.c`
  writes CBACT04C.cbl.gcov with per-line hit counts. gcov reports no branches for the .cbl file,
  so branch (arm) coverage is computed by us from line hits. Delete the .gcda before each test
  run to get per-test coverage, and run tests one at a time.
- Sample data quirks: every TCATBAL balance is zero, and ACCT-GROUP-ID is blank in every
  account (the value A000000000 sits in the ZIP field), so every rate lookup falls back to DEFAULT.
- File to copybook: TCATBALF=CVTRA01Y, XREFFILE=CVACT03Y, DISCGRP=CVTRA02Y,
  ACCTFILE=CVACT01Y, TRANSACT=CVTRA05Y.

## Rules
- Call Gemini only through engine/gemini_client.py. The key comes from .env and is never
  printed, logged, returned by the API, shown in the UI or committed.
- LG_BACKEND=openai swaps in OpenAI (engine/openai_client.py) for one feature only: generating test
  inputs (engine/generate.py). Analysis, baseline and suggested fixes always stay on Gemini. GnuCOBOL,
  never OpenAI or Gemini, decides every expected output. OPENAI_API_KEY is read from the environment
  on the server only, same as GEMINI_API_KEY: never sent to the frontend, never committed.
- Free tier: send only the open-source sample, never confidential code.
- Paragraphs, branches and line numbers come from the parser (runner/branches.py), never from Gemini.
  Gemini explains them; anything Gemini claims about lines is checked against the source.
- Never write "guaranteed equivalent". Say "evidence within the tested inputs".
- Endpoints and JSON shapes in docs/contracts.md are fixed. Ask before changing them.
- Feature priorities are in docs/checklist.md. Build P0 first.
- Every new function gets a pytest test. Run the tests before saying a step is done.
- Only edit the folders the current step names.

## Layout
```
runner/        COBOL parser, builds and runs, coverage, parity, planted bugs; harness/*.cob
engine/        Gemini calls, test generation, repair loop; knowledge/ (rules, search), pipeline/ (Modernize)
api/           main.py, pipeline.py, knowledge.py, signin.py, report_pdf.py
web/           React app: src/SignIn.tsx, src/App.tsx (menu, routes), src/screens/, src/knowledge/; where every feature is: docs/feature-map.md
samples/       the 44 CardDemo programs, cpy/, data/, pipeline/, LICENSE-CardDemo
datasets/      enterprise_samples/ (made-up companies), evaluation_only/ (answers: never read by the app)
translations/  <id>.py (correct), <id>_bug.py (planted bug), other languages
eval.py        evaluation script; writes eval/results.json and eval/results.md
scripts/       setup_wsl.sh, run_api.sh
docs/          README.md is the index; contracts.md, checklist.md, models.md, architecture.md; archive/ holds old notes
```
