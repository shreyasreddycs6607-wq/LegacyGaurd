# Handover: make every program work like CBACT04C

Written 28 Dec 2026. Branch `feat/all-modules`, on top of commit `3985020`. It is not on the live site.

## Goal
CBACT04C goes through every step: load, analysis, generate, review, parity (correct copy and planted bug), line by line,
suggested fix, report, portfolio. The other programs should too.

## Status, 29 Dec 2026
**The 30 programs now have translations**, on branch `feature/online-translations`. Steps 1 to 5, 7 and 8 below are done.
- All 30 match GnuCOBOL on every input tried: about 3,475 (LegacyGuard's written tests plus 30 random ones each).
- Each has a planted bug that at least one automatic test catches (`tests/test_cobol2py.py`).
- `runner/mutate.py` now writes a changed copy only when it is needed. With 985 possible changes in COACTUPC, writing them all took a minute.
- Known leftover: on fields that hold no valid number, some moves and comparisons in `translations/_machine.py` still differ
  from GnuCOBOL (406 of 116,000 random probes). No program here showed it.
- Still open: step 6, and the evaluation rows (step 9, asks Gemini, so ask Shreyas first).

The rest of this page is the plan as it was on 28 December.

## Where each program differs from CBACT04C

| Programs | What works | What is different or missing |
|---|---|---|
| CBACT04C | Everything | The reference |
| 10 programs: CBACT01C, CBACT02C, CBACT03C, CBCUS01C, CBTRN01C, CBTRN02C, CBTRN03C, CBEXPORT, CBIMPORT, COBSWAIT | Every step, in Python | No Java, TypeScript, Go, Rust, C, C++ or C# copy. No z/OS job files |
| CBSTM03A, CSUTLDTC | Same as the 10 above | The planted bug was **not caught** in the 22 Dec evaluation (0 of 1 each) |
| CBSTM03B | Tested through CBSTM03A | A subroutine. It has no run of its own, so leave it |
| The 30 online, DB2, IMS and MQ programs | Load, analysis, generate, review, coverage, bugs planted in the COBOL | **No translation in the product.** So these do nothing: parity, planted Python bug, line by line on the Python side, suggested fix, mutation score, the parity part of report and portfolio. No evaluation row |

Update, 29 Dec: every program that runs on its own now has the seven other languages (`runner/polyglot.py`). z/OS jobs exist
only for CBACT04C (`runner/zos.py`).

## Done so far for the 30
- `runner/cobol2py.py`: turns the COBOL into Python by rule. No AI. All 30 programs convert.
- `translations/_machine.py`: what the generated Python uses for storage, MOVE, comparisons and files.
- `runner/cobol2py_check.py`: compares the generated Python with GnuCOBOL.
- `runner/branches.py`: a paragraph name whose full stop is on the next line is now found (`2000-SEND-MAP` in COTRTLIC).

Existing test suite: 699 passed with the `branches.py` change. The three new files have **no tests yet**.

## Result against GnuCOBOL
3,389 of 3,475 inputs match. 23 of the 30 programs match on every input tried. These 7 do not:

| Program | Match | Field | Original | Translation |
|---|---|---|---|---|
| COACTUPC | 259 of 263 | SCREENOUT ACRDLIM | `+   ,   ,   .00` | `-777,777,777.76` |
| COACTVWC | 66 of 67 | SCREENOUT ACRDLIM | `+   ,   ,   .00` | `-777,777,777.76` |
| COBIL00C | 119 of 128 | SCREENOUT CURBAL | `+          .00` | `-7777777777.76` |
| COPAUA0C | 37 of 61 | PAUTSUM0 PA-CREDIT-LIMIT (23), PA-DECLINED-AUTH-AMT (1) | `0.00`, `-797979772.97` | `-777777777.76`, `202020227.03` |
| COPAUS0C | 132 of 168 | SCREENOUT CREDLIM | `         .00` | `-77777777.76` |
| COPAUS1C | 74 of 85 | SCREENOUT AUTHAMT (10), AUTHDT (1) | ` 02020202.02`, `01/00/00` | `  2020202.02`, `00/00/00` |
| COTRN00C | 165 of 166 | SCREENOUT TDATE01 | `bA/-b/05` | `bA/-b/00` |

Likely causes (not confirmed). All are fields that hold no valid number, in `translations/_machine.py`:
1. **Spaces in a signed number field.** `Ref.unscaled` counts each space as -16, which gives the 7777... values. When GnuCOBOL
   moves such a field to an edited or packed field it gives 0. This is most of the 86 mismatches.
2. **Packed fields holding spaces** (the 0202... values). See `_edit` and `store_unscaled`: a leading zero is kept, and a sign differs.
3. **Text that is not a number moved to a number field** (the dates in COTRN00C and COPAUS1C). See `_digits`: the original keeps some digits.

Test each with a tiny COBOL program before changing the rule. Do not guess: GnuCOBOL decides.

## What to do next, in order
1. Fix the 7 programs above until the check shows a full match for all 30.
2. Write the translations: `python -m runner.cobol2py` creates `translations/<program>.py`.
3. Add a planted bug for each: `translations/<program>_bug.py`, one realistic changed line, with `planted()`. Copy `translations/cbtrn02c_bug.py`.
4. Add the 30 to `TRANSLATIONS` in `runner/parity.py`. The random parity, trace and suggested-fix tests then cover them by themselves.
5. Add the name and description of each bug to `BUGS` in `web/src/screens/Parity.tsx`.
6. Make the planted bug of CBSTM03A and CSUTLDTC get caught: generate a card with more than 10 transactions, and the date 1900-02-29.
7. Write tests for `cobol2py.py`, `_machine.py` and `cobol2py_check.py`.
8. Correct the texts that say the 30 have no translation: `engine/cobolbot.py` lines 50, 51, 59 and 76; `README.md` lines 17, 27, 96, 147 and 330.
9. Evaluation rows for the 30 (`python eval.py`) use Gemini calls. Ask Shreyas first.
10. Run all tests, then check Parity, Line by line, Report and Portfolio on the local app.

## How to run the check
In WSL Ubuntu 24.04 with the Python packages installed, from the project folder. All 30 take about a minute.

    python -m runner.cobol2py_check
    python -m runner.cobol2py_check COBIL00C

## Rules to keep
- GnuCOBOL decides every expected output, never an AI.
- Say openly that CICS, DB2, IMS and MQ are LegacyGuard's stand-in, and that the translation uses the **same** stand-in. Parity here checks the program's logic, not the stand-in.
- Write "evidence within the tested inputs".
- Do not change the JSON shapes in `docs/contracts.md` without asking.
- Never commit `.env` or a key. Leave `data/` and `demo-files/` out of commits.
- Pushing to `main` or `main-temp` redeploys the live site and wipes its tests. Ask Shreyas first.
