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
