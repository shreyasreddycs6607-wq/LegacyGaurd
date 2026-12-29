# The programs: what runs, and how well it is tested

All 44 COBOL programs of AWS CardDemo are in `samples/`, and the Home screen lists each one with its status.

- **13 batch programs run on GnuCOBOL**, end to end: analysis, test generation, review and report. Their files, keys and
  record layouts are read from each program's own `SELECT` and `FD` entries (`runner/programs.py`);
  `runner/genrun.py` builds, loads, runs and unloads them with line coverage.
- **1 is a subroutine** (`CBSTM03B`), tested through `CBSTM03A`, which calls it.
- **30 use CICS screens, DB2, IMS or MQ, and run on LegacyGuard's stand-in** for those, not on a mainframe.
  The COBOL itself is compiled by GnuCOBOL. Each `EXEC` block becomes one call (`runner/mainframe.py`) that Python
  answers (`runner/region.py`): files, screens, SQL on SQLite, the IMS segments and the MQ queues. No line moves, so
  coverage maps to the original source. A test for an online program is a conversation: the key pressed and what is
  typed at each step. Ready-made conversations, key and field variations, and failures of each store are in
  `engine/online.py`. Their Python translations were written by rule, without AI (`runner/cobol2py.py`), and use the same
  stand-in as the original. Parity for them checks the program's own logic, not the stand-in.
- **Parity** runs for all 43 programs that run on their own. The 13 batch translations match GnuCOBOL byte for byte on the
  sample data, on edge inputs, with each file missing (`tests/test_programs.py`) and on random valid records
  (`tests/test_random_parity.py`). The other 30 match on LegacyGuard's written tests and random records
  (`python -m runner.cobol2py_check`). Every translation has a copy with one planted bug.
  For the 30, tests generated without any model caught all 30 planted bugs (29 Dec 2026). We chose bugs that the written tests
  can reach, so this is a check that the parts work together, not a detection rate.
  Legacy quirks are kept, not fixed: the translation must behave like the original, and a "tidied" copy is
  exactly what parity should catch.
- **Tests without Gemini.** Before asking Gemini, LegacyGuard writes its own tests and keeps those that reach new
  code: each file missing, each field at its PIC's boundary values (`engine/layout_inputs.py`), and each file
  operation (OPEN, READ, WRITE, REWRITE, CLOSE) made to fail (`runner/harness/IOFAULT.c`).
  Fields that hold a date also get the dates calendar code gets wrong (29 February 1900, 2000 and 2023), and a table gets
  one record more than it holds.
- **Lost digits.** When a result is too big for its field, COBOL drops the leading digits without a word. LegacyGuard finds
  the statements where that can happen and writes tests for them (`runner/lost_digits.py`).
- **Tests exactly on the limits.** For every `IF` with `<` or `>` that one numeric input field can turn, LegacyGuard
  runs the program and halves the range until two neighbouring values give different answers: a transaction of 2065.00
  is accepted and 2065.01 rejected (`engine/limit_search.py`). That finds limits the program computes, which are not
  written anywhere. Limits that are written down, dates included, are read from the condition (`engine/layout_inputs.py`).
- **Other languages.** The interest calculator is also translated to Java, TypeScript, Go, Rust, C, C++ and C#
  (`translations/<language>/`). Each is an ordinary program that reads the input files from a folder and writes its
  output files there, so the same accepted tests check it (`runner/languages.py`). Each has a second version with one
  line changed to round the interest. On 26 Dec all seven matched GnuCOBOL on 301 inputs (the starter records and 300
  random ones), and the changed version of each was caught. The other 42 programs have the same seven languages, written
  by rule and without AI (`runner/polyglot.py`), each also with a planted bug. They compute everything themselves, and ask
  LegacyGuard only for what files, CICS, DB2, IMS and MQ answer: the same stand-in the original runs on. Suggested fixes, the mutation score and the test pack
  still work on the Python translation only.
- **Convert old code to a new language.** Through `/api/translate` (the app has no screen for it), send a program. LegacyGuard recognises the CardDemo programs
  by their code, also when a copy was changed or renamed, and names the batch job that runs them. Then choose the new
  language, and either bring the new code or let Gemini write it. The original runs on test inputs and gives every
  expected output; where the new code differs, Gemini gets the difference and corrects it, up to three times. A version
  that matches every test is then run on 24 inputs made on the spot. The download holds both programs, the tests and a
  script that runs them without the app. Languages, in any direction: COBOL, Python, Java, JavaScript, TypeScript, Go,
  Rust, C, C++ and C# (`engine/translate.py`, `engine/cobol_module.py`, `runner/anylang.py`).
- **Bugs planted in the COBOL.** For any program, with or without a translation, Parity can plant one change at a time in
  a copy of the COBOL, compile it and run the accepted tests (`runner/cobol_mutate.py`). What no test noticed is listed by line.
- **The smallest failing input.** When a translation differs, LegacyGuard drops records and empties fields while the
  difference stays, with GnuCOBOL run again each time (`runner/shrink.py`). The planted rounding bug comes down from 154
  records to 4: a balance of 1000.40 at 15%, 12.50 from COBOL and 12.51 from Python. A second try at a fix gets it too.
  It also shows the nearest value on which both programs agree.
- **Inputs no test has used.** Parity can run both programs on 40 new inputs, and any that differ can be kept as a test. A
  suggested fix is marked verified only if it matches on such inputs too (`engine/fresh.py`).
- **What only this test does.** Review shows the planted bugs that no other accepted test notices.
- **Other compiler settings.** Parity can rerun the accepted tests with GnuCOBOL set up differently and shows what changes:
  with signs read the PC way, -6.25 of interest becomes 6.25 (`runner/drift.py`).
- **Test pack.** The accepted tests download as a zip with inputs, expected outputs and a script. It runs in CI without LegacyGuard.
- **Mainframe kit for CBACT04C.** Its test pack also writes the z/OS jobs (JCL) and EBCDIC test data, sends them by FTP, and
  compares what the mainframe wrote with what GnuCOBOL wrote (`runner/zos.py`). The JCL follows CardDemo's own. It has
  not run on a mainframe yet: only the conversion and the comparison are tested.
- **Research.** Which papers this rests on, what we measured, and where they disagree with us: [docs/research.md](research.md).
- **Line by line.** The COBOL and its Python translation side by side. Click either one to see its counterpart, the tests that
  ran it, and lines no test ran. From a difference on Parity, "Show the lines" opens the COBOL statement the wrong value comes
  from: for 12.50 against 12.51 that is the `COMPUTE` on lines 464-465. The parser and the runs find it, not a model.
- **Dead code.** A branch the parser can prove unreachable is reported with the reason, and no test is asked for it.
  In CBACT04C that is line 220, so the last account's interest is never added to its balance.
- **Tests that check values, not just lines.** After the branch rounds, LegacyGuard changes the translation one
  operator at a time and looks for changes no test notices. It keeps boundary records that expose one, then asks
  Gemini for inputs that expose the rest. A test is kept only if it notices something new.
- **No cloud needed.** `LG_BACKEND=ollama` uses a free local model instead of Gemini.
- **Mutation score.** `runner/mutate.py` makes single-change copies of a translation (a flipped comparison,
  + and - swapped, an off-by-one, int and round swapped, leading zeros dropped) and reports how many the
  accepted tests catch, with the survivors by line. Shown on Generate, on Parity and in the Report.
- **Plant a bug.** On Parity, pick any mutant (or, on a local server started with `LG_ALLOW_CODE_EDIT=1`,
  edit one line) and see which accepted tests catch it. The change runs in a separate process with a
  timeout; the translation file is never written. Line editing is off by default because it runs the
  posted code on the server.
- **Portfolio.** "All programs" lists every program with its status, coverage, tests, live parity, planted-bug
  result and mutation score, filterable by status, plus who calls or hands control to whom and which
  copybooks programs share (`GET /api/portfolio`, `runner.programs.dependencies`).
- **PDF reports.** Report and "All programs" each download a verification report: coverage, accepted tests,
  parity, mutation score, the one-shot Gemini baseline and the assumptions (`api/report_pdf.py`). It says so
  where something has not been measured.
- **Uploads.** A batch program uploaded with its copybooks is read from its own `SELECT`/`FD` entries and
  runs end to end, or the app says exactly what is missing.
- **Coverage and evaluation numbers** come from `python eval.py` (results in `eval/results.md`), for all 13 programs.

## Results per program

| Program | What it does | Sample data, lines / arms % | LegacyGuard, lines / arms % | Planted bug caught | Changes noticed | Planted bug | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `CBACT04C` | Interest calculator | 67.3 / 53.3 | 99.7 / 98.9 | Yes | 30 of 41 | rounding bug | |
| `CBTRN02C` | Posts daily transactions | 68.7 / 56.9 | 100.0 / 99.0 | Yes | 45 of 65 | credit-limit bug | |
| `CBTRN01C` | Verifies daily transactions | 63.1 / 52.9 | 100.0 / 98.6 | Yes | 17 of 25 | lookup bug | |
| `CBACT02C` | Lists cards | 55.7 / 59.1 | 100.0 / 95.5 | Yes | 0 of 2 | CVV bug | |
| `CBACT03C` | Lists card cross-references | 56.3 / 59.1 | 100.0 / 95.5 | Yes | 1 of 3 | width bug | |
| `CBCUS01C` | Lists customers | 56.3 / 59.1 | 100.0 / 95.5 | Yes | 1 of 3 | float bug | |
| `CBACT01C` | Account extracts (COMP-3, arrays, variable records) | 70.2 / 54.5 | 100.0 / 97.7 | Yes | 83 of 92 | tidy-up bug | Keeps the cycle debit left from the previous record |
| `CBTRN03C` | Transaction report | 69.0 / 54.5 | 99.4 / 96.6 | Yes | 127 of 150 | end-date bug | An out-of-range date ends the report (`NEXT SENTENCE`); the last amount is counted twice |
| `CBEXPORT` | Exports customers, accounts, cards, transactions | 85.8 / 50.0 | 100.0 / 100.0 | Yes | 112 of 128 | sign bug | Patched: its RECORD KEY was declared in WORKING-STORAGE |
| `CBIMPORT` | Imports the export file | 78.8 / 52.9 | 99.5 / 97.1 | Yes | 64 of 101 | silent-skip bug | Same patch as CBEXPORT |
| `CBSTM03A` | Account statements (calls `CBSTM03B`) | 89.7 / 61.9 | 98.6 / 90.5 | **No** | 105 of 150 | table bug | Patched: lines 266-292 read z/OS control blocks. An 11th transaction on a card spills into the next card's slot |
| `COBSWAIT` | Waits a number of centiseconds | 100.0 / - | 100.0 / - | Yes | - | validation bug | `MVSWAIT` is a no-op stub |
| `CSUTLDTC` | Date validation | 56.4 / 10.0 | 89.7 / 70.0 | **No** | 48 of 132 | leap-year bug | `CEEDAYS` stub in `runner/harness/CEEDAYS.c` |

Patches keep every line number, so coverage and the analysis still point at the original source.

## Latest evaluation (all 13 programs, 22 Dec 2026, 19:55 UTC, before the limit tests of 23 Dec)

One live run per source and program, `gemini-3.1-flash-lite` for every call, no failed runs. Percentages are averages
over the programs; the analysis calls are counted separately in the full table: [eval/results.md](../eval/results.md).

| Source | Line % | Arm % | Wrong expected outputs | Planted bugs caught | Gemini calls | Cost USD |
| --- | --- | --- | --- | --- | --- | --- |
| Sample data shipped with CardDemo | 70.6 | 52.0 | - | - | 0 | 0 |
| One-shot Gemini baseline (guesses outputs) | 74.8 | 59.5 | 87.4% | - | 13 | 0.020 |
| LegacyGuard | 99.0 | 94.6 | none: GnuCOBOL decides | 11 of 13 | 31 | 0.037 |

What this shows, and what it doesn't:
- **Most of the coverage needs no model.** Missing files, boundary values and failing file operations reach most arms.
  Gemini adds the cases that need meaning, such as a date on the last day of the report range, which is what catches the
  planted bug in CBTRN03C.
- **Two planted bugs are still missed.** CBSTM03A's shows only with an 11th transaction on one card, and CSUTLDTC's only
  on 29 February of a year like 1900 or 2100. No test the run kept has that input. The bugs are never shown to the model.
  Since 24 Dec LegacyGuard writes tests of both kinds and catches both, but we added them after seeing these two misses, so
  the 11 of 13 above stays the fair number until a new evaluation ([docs/research.md](research.md)).
- **Changes noticed** counts single changes to the checked translation that the tests catch, at most 150 per program:
  633 of 892 overall. Coverage alone would hide this gap. Some of the rest alter nothing a test could see.
- **The tool found mistakes in our own work.** Tests aimed at unnoticed changes showed that our CBIMPORT translation
  crashed on malformed packed fields. Following that up with random records showed that it also read a binary amount
  with cents 100 times too large, and that the CBACT04C loader skipped records given out of key order. All three are
  fixed, and `tests/test_random_parity.py` now checks every translation that way. A run with 70 random
  data sets per program found no differences; the default is 12.
- CBACT04C's uncovered line 220 is dead code: the read loop exits before reaching it, so the last account's balance is
  never updated. A rewrite that "fixes" this would change behaviour.
- One run per source, so small differences between programs mean little. Times include waits for the free tier's
  per-minute limit.

The 30 programs that run on the stand-in are not in this evaluation: it was run before they had translations. An
uploaded program that uses CICS, DB2, IMS or MQ is still reported as unsupported, with the reason.

## Adding a new program

1. **Check it can run.** Batch COBOL runs as it is. The stand-in for CICS, SQL, IMS and MQ covers what the 30 bundled programs use; another program may need more commands in `runner/region.py`. Don't fake a run.
2. **Add the files.** The `.cbl` goes in `samples/`, copybooks in `samples/cpy/`, ASCII records in `samples/data/`.
3. **Register it** in `BATCH` in `runner/programs.py`, with sample data for each file name in `SAMPLE_DATA`. Files, keys and layouts come from the source. If the source needs a fix to compile, add a line-preserving entry to `PATCHES`.
4. **Check it runs**: `python -m runner.programs` prints its spec, and `tests/test_programs.py` runs every registered program.
5. **Translations (optional).** Write `translations/<id>.py` and `<id>_bug.py`, register them in `runner/parity.py`, and add the program to `MATCHED` in `tests/test_programs.py`, which checks the translation against GnuCOBOL.
