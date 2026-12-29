# Architecture

LegacyGuard builds a test suite around one legacy COBOL batch program before anyone changes it.
One rule shapes the whole design: **Gemini proposes test inputs; the original program, run on
GnuCOBOL, decides the expected outputs.** Nothing Gemini says about outputs or line numbers is trusted
without a check.

```mermaid
flowchart LR
  UI[React app<br/>web/] -->|REST, docs/contracts.md| API[FastAPI<br/>api/main.py]
  API --> P[Parser<br/>runner/branches.py]
  API --> L[Repair loop<br/>engine/loop.py]
  L --> G[Gemini client<br/>engine/gemini_client.py]
  L --> C[Codec<br/>runner/codec.py]
  C --> R[GnuCOBOL runner + gcov<br/>runner/run.py, runner/coverage.py]
  API --> Y[Parity<br/>runner/parity.py]
  Y --> T[Python translations<br/>translations/]
  L --> DB[(SQLite<br/>data/legacyguard.db)]
  G --> DB
  G --> K[(Reply cache<br/>cache/)]
```

## The flow for one program

1. **Parse.** `runner/branches.py` reads the COBOL source and lists paragraphs, every `IF`, `EVALUATE`
   and `READ ... INVALID KEY` arm, and the files used, with line numbers. This is the only source of
   structure. Gemini adds plain-English rules (`engine/analyze.py`); any line it cites that does not
   match the parser is marked Unverified.
2. **Propose.** For each uncovered arm, `engine/generate.py` asks Gemini for input field values as JSON.
   Gemini never sees or writes expected outputs.
3. **Encode.** `runner/codec.py` turns those values into fixed-width records using the copybooks
   (`runner/copybook.py`), including EBCDIC overpunch signs, `COMP-3` and `COMP`. A value that does not
   fit its `PIC` is rejected before anything runs.
4. **Run.** `runner/run.py` loads the records into GnuCOBOL indexed files in a fresh temporary folder,
   runs the program through the `RUNINT` driver with the date pinned, and reads the output files back.
   `gcov` gives per-line hit counts; `runner/coverage.py` works out which arms ran.
5. **Repair.** `engine/loop.py` sends the arms still missed, and what the program printed, back to Gemini.
   Before the first request, LegacyGuard's own tests run: each file missing, boundary values from the record
   layouts, the exact values at which a condition changes its answer (`engine/limit_search.py`), results too big
   for their field (`engine/overflow_search.py`), and each file
   operation made to fail (`runner/harness/IOFAULT.c`). Arms the parser proves
   unreachable are reported as dead code and not asked for. The loop stops when every reachable arm is covered,
   when a round adds nothing, after four rounds, or when Gemini is unavailable. Every run is stored with its test, round, model and job.
6. **Strengthen.** Reaching a line does not show its value is checked. For a program with a checked translation,
   `runner/mutate.py` changes that translation one operator at a time and finds the changes no test notices. The
   loop keeps boundary records that expose one, then asks Gemini for inputs that expose the rest. A test is kept only
   if it notices something new, and GnuCOBOL still decides its expected output. If the checked translation itself
   disagrees with GnuCOBOL on such an input, the test is kept and the log says so.
7. **Review.** An engineer accepts, rejects or edits each test in the web app, or writes one. A test is
   Verified only if its run hit the arm it claimed to target.
8. **Parity.** `runner/parity.py` runs the accepted tests against a Python translation and compares every
   output field, with the timestamp fields masked. The result is evidence within the tested inputs.
   `runner/shrink.py` makes a failing input as small as it can. Where there is no translation, `runner/cobol_mutate.py`
   still measures the tests, by planting changes in copies of the COBOL. Those copies are compiled in their own
   temporary folders; the files in `build/` are never touched. `engine/fresh.py` compares both programs on inputs no
   accepted test uses, and `runner/drift.py` reruns the accepted tests under other compiler settings.

## Invariants

- Expected outputs come only from GnuCOBOL runs.
- Paragraphs, branches and line numbers come only from the parser.
- Every Gemini call goes through `engine/gemini_client.py`, which caches replies, retries 429 and 5xx
  with backoff, waits out the free tier's per-minute limit, supports replay mode and logs each call. The API key
  never leaves the server. With `LG_BACKEND=ollama` the same client asks a local model instead, and only that.
- The API shapes in `docs/contracts.md` are fixed; the web app and the tests rely on them.
- The build pins `-fsign=EBCDIC` (negative signs) and `-fdefaultbyte=32` (bytes the program never
  writes), so expected outputs are the same on every machine.

## Where state lives

| What | Where | Lifetime |
| --- | --- | --- |
| Tests, runs, jobs, Gemini call log | `data/legacyguard.db` (SQLite) | Until the disk is reset; on Render's free plan, every deploy |
| Gemini replies | `cache/` | Same; used for replay mode |
| Compiled program and harness | `build/` | Rebuilt by `python -m runner.build --force` |
| Evaluation results | `eval/results.json`, `eval/results.md` | Written by `python eval.py` |

## Limits

CICS, DB2, IMS and MQ are a stand-in (`runner/region.py`), not the IBM products. ASCII sample data. GnuCOBOL is not the mainframe runtime, so a
pilot would also compare against mainframe output. The web app runs one generation job at a time.

## Each step and its code

| Step | What happens | Where |
| --- | --- | --- |
| Analysis | The parser lists paragraphs and every `IF`, `EVALUATE` and `READ INVALID KEY` arm, plus the files used. Gemini adds a plain-English rule for each arm. If Gemini gets a line number wrong, the item is marked Unverified | `runner/branches.py`, `engine/analyze.py` |
| Generate | Gemini proposes test inputs as JSON field values. A fixed codec turns them into fixed-width records, with EBCDIC overpunch signs | `engine/generate.py`, `runner/codec.py` |
| Execute | Each test runs on GnuCOBOL in its own temp folder. `gcov` gives per-line hit counts, and arm coverage is worked out from them (an empty ELSE inside a loop counts when its IF ran more often than its THEN) | `runner/run.py`, `runner/coverage.py` |
| Fault injection | Before asking Gemini, LegacyGuard runs one test per file with that file missing, then makes each file operation fail in turn. That reaches the I/O error arms, which no record contents can | `engine/generate.py` (`fault_tests`, `io_fault_tests`), `runner/harness/IOFAULT.c` |
| Limits | The two neighbouring values at which each `<` or `>` condition changes its answer become tests | `engine/limit_search.py` |
| Repair loop | Uncovered arms and failed attempts go back to Gemini, up to four rounds. It stops when only dead code is left, after two rounds in a row that add nothing, at the round limit, or on the quota | `engine/loop.py` |
| Strengthen | Changes to the translation that no test notices go to Gemini, up to two rounds | `engine/loop.py` (`mutation_step`), `runner/mutate.py` |
| Review | Accept, reject or edit a test, or write your own inputs (`POST /api/modules/{id}/tests`). Each test shows Verified or Unverified, depending on whether its run hit the arm it was meant for. Tests whose inputs hold card or account numbers get a Sensitive badge | `web/`, Review screen |
| Parity | The accepted tests run against `translations/cbact04c.py` (correct) and `cbact04c_bug.py` (uses `round()` instead of truncation). The other 12 runnable programs have the same pair. For any of them Gemini can suggest a fix: it sees the code without comments (they can name the bug) and the differences, and the server re-runs the tests on a patched copy, in a separate process, to check it | `runner/parity.py`, `engine/suggest_fix.py` |
| Evaluation | Sample data, a one-shot Gemini baseline and the repair loop, compared on coverage, wrong guesses, calls, tokens, time and cost | `eval.py` |

Parity results are **evidence within the tested inputs**. They say nothing about behaviour outside those inputs.

## Facts the runner relies on

- Compile flags: `cobc -m -std=ibm -fsign=EBCDIC -fdefaultbyte=32 -g -A "--coverage -fno-lto -O0" -Q "--coverage -fno-lto"`. Without `-fsign=EBCDIC`, a balance of `-500.00` is read as `+500.00`. Without `-fdefaultbyte=32`, the unwritten tail of a text field holds spaces on one machine and NUL bytes on another.
- `COMPUTE` without `ROUNDED` truncates. `1000.40` at 15% gives `12.50`. Python's `round()` gives `12.51`.
- The date is pinned with `COB_CURRENT_DATE`. `TRAN-ORIG-TS` and `TRAN-PROC-TS` are masked before comparing.
- `runner/harness/` holds `RUNINT` (the driver that takes the PARM date), `CEE3ABD` (a stub for IBM's abend service), `LOADIDX` (text into indexed files), `IOFAULT` (makes a chosen file operation fail) and `UNLOADACCT` (the indexed `ACCTFILE` back to text) for CBACT04C, plus the stubs the other programs call: `COBDATFT`, `CEEDAYS`, `MVSWAIT`, and `DRVDTC`, which calls `CSUTLDTC`. Loaders for the other programs' indexed files are generated per record layout.
