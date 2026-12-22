# LegacyGuard

Old COBOL is hard to change safely, mostly because nobody has written tests for it. LegacyGuard
writes a verified test suite first, so you can see what the program does before you touch it or translate it.

The split is deliberate. **Gemini suggests test inputs. The original program, run on GnuCOBOL, decides the
expected outputs.** An engineer reviews each test. The accepted tests then run against a Python translation.
If that translation still runs but has a rounding bug, the suite catches it: the example here expects `12.50`
and finds `12.51`.

LegacyGuard was built for CODE RED '26, Niveus Solutions PS 01, "Verified AI Modernization of Legacy Code".

## Where things stand

All 44 COBOL programs of AWS CardDemo are in `samples/`, and the Home screen lists each one with its status.

- **13 run here on GnuCOBOL**, end to end: analysis, test generation, review and report. Their files, keys and
  record layouts are read from each program's own `SELECT` and `FD` entries (`runner/programs.py`);
  `runner/genrun.py` builds, loads, runs and unloads them with line coverage.
- **1 is a subroutine** (`CBSTM03B`), tested through `CBSTM03A`, which calls it.
- **30 cannot run here.** They use CICS screens, DB2, IMS or MQ, and the app says which.
- **Parity** runs for all 13. Each Python translation matches GnuCOBOL byte for byte on the sample data, on edge
  inputs and with each file missing (`tests/test_programs.py`), and each has a copy with one planted bug.
  Legacy quirks are kept, not fixed: the translation must behave like the original, and a "tidied" copy is
  exactly what parity should catch.
- **Tests without Gemini.** Before the Gemini rounds, a layout round sets each field to its PIC's boundary
  values (zero or blank, largest, most negative, seeded random) and keeps the records that reach new code
  (`engine/layout_inputs.py`). Fault injection writes the missing-file tests.
- **Mutation score.** `runner/mutate.py` makes single-change copies of a translation (a flipped comparison,
  + and - swapped, an off-by-one, int and round swapped, leading zeros dropped) and reports how many the
  accepted tests catch, with the survivors by line. Shown on Parity and in the Report.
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
- **Coverage and evaluation numbers** come from `python eval.py` (results in `eval/results.md`). Only
  CBACT04C has a full evaluation so far.

| Program | What it does | Parity translation | Notes |
| --- | --- | --- | --- |
| `CBACT04C` | Interest calculator | Yes (rounding bug) | 78.9% lines, 71.7% arms, planted bug caught (eval, 22 Dec) |
| `CBTRN02C` | Posts daily transactions | Yes (credit-limit bug) | Live run: 81.7% lines, 74.5% arms; a Gemini test at the exact limit caught the bug |
| `CBTRN01C` | Verifies daily transactions | Yes (lookup bug) | |
| `CBACT02C` | Lists cards | Yes (CVV bug) | |
| `CBACT03C` | Lists card cross-references | Yes (width bug) | |
| `CBCUS01C` | Lists customers | Yes (float bug) | |
| `CBACT01C` | Account extracts (COMP-3, arrays, variable records) | Yes (tidy-up bug) | Keeps the cycle debit left from the previous record |
| `CBTRN03C` | Transaction report | Yes (end-date bug) | An out-of-range date ends the report (`NEXT SENTENCE`); the last amount is counted twice |
| `CBEXPORT` | Exports customers, accounts, cards, transactions | Yes (sign bug) | Patched: its RECORD KEY was declared in WORKING-STORAGE |
| `CBIMPORT` | Imports the export file | Yes (silent-skip bug) | Same patch as CBEXPORT |
| `CBSTM03A` | Account statements (calls `CBSTM03B`) | Yes (table bug) | Patched: lines 266-292 read z/OS control blocks. An 11th transaction on a card spills into the next card's slot |
| `COBSWAIT` | Waits a number of centiseconds | Yes (validation bug) | `MVSWAIT` is a no-op stub |
| `CSUTLDTC` | Date validation | Yes (leap-year bug) | `CEEDAYS` stub in `runner/harness/CEEDAYS.c` |

Patches keep every line number, so coverage and the analysis still point at the original source.

### Latest evaluation (CBACT04C, 22 Dec 2026)

One live run per source, `gemini-3.1-flash-lite` for every call. Full table: [eval/results.md](eval/results.md).

| Source | Line % | Arm % | Wrong expected outputs | Planted bug caught | Gemini calls | Cost USD |
| --- | --- | --- | --- | --- | --- | --- |
| Sample data shipped with CardDemo | 67.3 | 53.3 | - | - | 0 | 0 |
| One-shot Gemini baseline (guesses outputs) | 74.5 | 60.9 | 100% | - | 1 | 0.002 |
| LegacyGuard: fault injection, then 4 Gemini rounds | 78.9 | 71.7 | none: GnuCOBOL decides | 1 of 1 | 4 | 0.006 |

What this shows, and what it doesn't:
- LegacyGuard reached more lines and arms than the baseline, and every expected output came from
  GnuCOBOL. Every output the baseline guessed was wrong, so its tests cannot be used as they are.
- Ten of the arms are OPEN failures, which no record contents can reach. LegacyGuard reaches them by
  running one test per file with that file missing (fault injection, no Gemini call).
- The planted rounding bug was caught by a test with two balances for the same account
  (expected 4.16, the buggy translation gives 4.17).
- Still uncovered: CLOSE and WRITE failures, which need faults this harness cannot inject yet, and
  the final-account update in line 220. That line is dead code: the read loop exits before reaching it,
  so CBACT04C never updates the last account's balance. A rewrite that "fixes" this would change behaviour.
- One run per source on 22 Dec. Gemini answered with HTTP 503 (high demand) at times, and the client
  retried, so the time column is not a fair speed figure.

Programs that use `EXEC CICS` or `EXEC SQL` cannot run on GnuCOBOL. They are reported as unsupported with
the reason, not left out. Check the current status in the app.

## How it works

| Step | What happens | Where |
| --- | --- | --- |
| Analysis | The parser lists paragraphs and every `IF`, `EVALUATE` and `READ INVALID KEY` arm, plus the files used. Gemini adds a plain-English rule for each arm. If Gemini gets a line number wrong, the item is marked Unverified | `runner/branches.py`, `engine/analyze.py` |
| Generate | Gemini proposes test inputs as JSON field values. A fixed codec turns them into fixed-width records, with EBCDIC overpunch signs | `engine/generate.py`, `runner/codec.py` |
| Execute | Each test runs on GnuCOBOL in its own temp folder. `gcov` gives per-line hit counts, and arm coverage is worked out from them (an empty ELSE inside a loop counts when its IF ran more often than its THEN) | `runner/run.py`, `runner/coverage.py` |
| Fault injection | Before asking Gemini, LegacyGuard runs one test per file with that file missing, so its OPEN fails. That reaches the open-error arms, which no record contents can | `engine/generate.py` (`fault_tests`), `runner/run.py` |
| Repair loop | Uncovered arms and failed attempts go back to Gemini, up to four rounds. It stops on a plateau, the round limit, or the quota | `engine/loop.py` |
| Review | Accept, reject or edit a test, or write your own inputs (`POST /api/modules/{id}/tests`). Each test shows Verified or Unverified, depending on whether its run hit the arm it was meant for. Tests whose inputs hold card or account numbers get a Sensitive badge | `web/`, Review screen |
| Parity | The accepted tests run against `translations/cbact04c.py` (correct) and `cbact04c_bug.py` (uses `round()` instead of truncation). The other 12 runnable programs have the same pair. For any of them Gemini can suggest a fix: it sees the code without comments (they can name the bug) and the differences, and the server re-runs the tests on a patched copy, in a separate process, to check it | `runner/parity.py`, `engine/suggest_fix.py` |
| Evaluation | Sample data, a one-shot Gemini baseline and the repair loop, compared on coverage, wrong guesses, calls, tokens, time and cost | `eval.py` |

Parity results are **evidence within the tested inputs**. They say nothing about behaviour outside those inputs.

## Where Gemini is used

| Task | Model | What it decides |
| --- | --- | --- |
| `analyze` | `LG_ANALYSIS_MODEL`. The demo server uses `gemini-3.5-flash` | Paragraph purposes, business rules, file purposes. Never line numbers |
| `generate` | `LG_GENERATION_MODEL`. The demo server uses `gemini-3.5-flash` | Test inputs only, never expected outputs |
| `baseline` | Same as `generate` | Ten tests with guessed outputs, used only to measure how often a guess is wrong |
| `suggest_fix` | Same as `analyze` | One patch to the Python translation. The server re-runs the accepted tests on it |

**Suggested fixes, measured live on 22 Dec 2026** (one call per program, one failing test each, planted-bug copies with
comments removed): `gemini-3.5-flash` fixed 10 of 12, and the re-run verified those 10. Its patches for CBIMPORT and
CBSTM03A ran but still differed, and were reported as not verified. An answer took 28 to 208 seconds. With
`gemini-3.1-flash-lite` (about 5 seconds), CBACT04C was fixed and verified on its 14 accepted tests; for CBTRN02C it quoted
code that is not in the file, so the patch was refused.

The defaults in `engine/config.py` are `gemini-3.5-flash` (analysis) and `gemini-3.1-flash-lite`
(generation), both checked live on 22 Dec. The demo server sets its own values through `.env` or the
Render environment settings.

Every call goes through `engine/gemini_client.py`. It keeps a disk cache in `cache/`, supports replay mode
(`LG_REPLAY=1`), retries 429 and 5xx errors four times with exponential backoff and jitter, and logs each call
to the `gemini_calls` table in `data/legacyguard.db`. The API key stays in the server's `.env`. It is never
logged, returned by the API or shown in the UI. Only open-source CardDemo code is sent to the free tier.

## Running it locally

### With Docker (simplest)

```bash
cp .env.example .env              # add your GEMINI_API_KEY
docker compose up --build
```

Then open http://localhost:8000. The database is kept in `./data` between restarts.

### On WSL Ubuntu or Linux

You need Python 3.12 or later, Node 22 or later, and GnuCOBOL 3.1.2 (`gnucobol3`) with `gcc`.

GnuCOBOL 3.1.2 is the version the checks were verified on. Ubuntu 24.04 ships it; Ubuntu 26.04 does not
have the `gnucobol3` package. On Windows, a separate WSL distro works:

```bash
wsl --install -d Ubuntu-24.04
sudo apt-get update && sudo apt-get install -y gnucobol3 gcc
cobc --version      # cobc (GnuCOBOL) 3.1.2.0
```

```bash
bash setup_wsl.sh                 # installs GnuCOBOL and build tools, creates ~/lg-venv, builds the harness
cp .env.example .env              # add your GEMINI_API_KEY (never commit .env)
bash run_api.sh                   # API on http://localhost:8000, Swagger at /docs
```

In a second terminal, start the frontend:

```bash
cd web && npm install && npm run dev     # http://localhost:5173, proxies /api to :8000
```

Tests and evaluation:

```bash
~/lg-venv/bin/python -m pytest -v
~/lg-venv/bin/python eval.py             # writes eval/results.json and eval/results.md
```

To look at the UI without the backend or GnuCOBOL:

```bash
cd web && npm run dev -- --mode fixtures
```

Demo switches (set in `.env`, then restart the API):
- `LG_REPLAY=1` uses only saved replies from `cache/`. The app shows a "Replay mode" banner. You can also turn it on from the About panel.
- `LG_SIMULATE_429=1` makes every live call return HTTP 429, so you can show the retry counter and the "Gemini quota reached - using saved replies" fallback.

## Running the demo

[docs/demo-script.md](docs/demo-script.md) is a timed walk-through: load CBACT04C, analysis, test generation,
review, the parity check that catches the planted bug, and the report. It also covers the failure cases:
a non-COBOL upload, a compile error, and a 429 with the fallback to saved replies. Parts that use saved
replies are marked, and the app shows a Replay mode badge while they are in use.

## Deploying (Render)

The demo runs at https://legacyguard-cbc7.onrender.com. It deploys from `main` using `render.yaml` and the `Dockerfile`.

The Docker build has two stages:
1. `node:22-slim` runs `npm ci` and `npm run build` in `web/`, with `samples/` copied in for raw source imports.
2. `python:3.12-slim-bookworm` installs `gnucobol3` (checked to be 3.1.2), `gcc` and `libc6-dev`, installs `requirements.txt`, copies the repo and the built UI, and runs `python -m runner.build --force`. The COBOL modules are compiled at image build time.

The container then starts `uvicorn api.main:app` and Render checks `/api/health`.

To run your own copy on Render:
1. Connect the repo as a Blueprint, using `render.yaml`.
2. Set `GEMINI_API_KEY` under Environment. `sync: false` in `render.yaml` keeps it out of git.
3. The free plan's disk is temporary, so `data/legacyguard.db` resets on each deploy or restart unless you attach a persistent disk.

The Render deployment is a demo host, not a production service.

Running on Google Cloud is covered in [docs/cloud-run.md](docs/cloud-run.md). Set `GEMINI_USE_VERTEX=1` to call Gemini through Vertex AI in your own project. That path has not been tested against a live Google Cloud project yet. Google's Agent Development Kit is not used.

## Adding a new program

1. **Check it can run.** Batch COBOL only. `runner/programs.py` classifies a program as unsupported when it uses CICS, SQL, IMS or MQ, and the app shows why. Don't fake a run.
2. **Add the files.** The `.cbl` goes in `samples/`, copybooks in `samples/cpy/`, ASCII records in `samples/data/`.
3. **Register it** in `BATCH` in `runner/programs.py`, with sample data for each file name in `SAMPLE_DATA`. Files, keys and layouts come from the source. If the source needs a fix to compile, add a line-preserving entry to `PATCHES`.
4. **Check it runs**: `python -m runner.programs` prints its spec, and `tests/test_programs.py` runs every registered program.
5. **Translations (optional).** Write `translations/<id>.py` and `<id>_bug.py`, register them in `runner/parity.py`, and add the program to `MATCHED` in `tests/test_programs.py`, which checks the translation against GnuCOBOL.

## Continuous integration

GitHub Actions (`.github/workflows/ci.yml`) runs on every push and on pull requests to `main`:
- **`test`:** installs `gnucobol3`, `gcc` and `libc6-dev` on Ubuntu, builds the harness, and runs `pytest -v`.
- **`web`:** runs `npm ci`, `npm run lint`, `npm test` (Vitest) and `npm run build` in `web/`.

## Facts the runner relies on

- Compile flags: `cobc -m -std=ibm -fsign=EBCDIC -fdefaultbyte=32 -g -A "--coverage -fno-lto -O0" -Q "--coverage -fno-lto"`. Without `-fsign=EBCDIC`, a balance of `-500.00` is read as `+500.00`. Without `-fdefaultbyte=32`, the unwritten tail of a text field holds spaces on one machine and NUL bytes on another.
- `COMPUTE` without `ROUNDED` truncates. `1000.40` at 15% gives `12.50`. Python's `round()` gives `12.51`.
- The date is pinned with `COB_CURRENT_DATE`. `TRAN-ORIG-TS` and `TRAN-PROC-TS` are masked before comparing.
- `runner/harness/` holds `RUNINT` (the driver that takes the PARM date), `CEE3ABD` (a stub for IBM's abend service), `LOADIDX` (text into indexed files) and `UNLOADACCT` (the indexed `ACCTFILE` back to text) for CBACT04C, plus the stubs the other programs call: `COBDATFT`, `CEEDAYS`, `MVSWAIT`, and `DRVDTC`, which calls `CSUTLDTC`. Loaders for the other programs' indexed files are generated per record layout.

## Limits

- Batch programs only. No CICS, DB2, IMS or MQ.
- ASCII sample data, not EBCDIC binary files.
- GnuCOBOL is not the mainframe runtime.
- 13 of the 44 CardDemo programs run here. The rest need CICS, DB2, IMS or MQ.
- On unmodified code the pass rate is 100% by construction. The useful numbers are coverage and how many planted bugs the suite catches.

How the pieces fit together is in [docs/architecture.md](docs/architecture.md). The plan for taking this to the rest of the CardDemo batch programs is in [docs/pilot.md](docs/pilot.md).

## Licence and credits

Our code is released under the MIT licence (see [LICENSE](LICENSE)).

The CardDemo sample in `samples/` (`CBACT04C.cbl`, the copybooks and the ASCII data) comes from
[AWS CardDemo](https://github.com/aws-samples/aws-mainframe-modernization-carddemo) under Apache-2.0.
The licence is in `samples/LICENSE-CardDemo`.

LegacyGuard is a student project for CODE RED '26. It is not affiliated with or endorsed by Niveus
Solutions, NTT DATA or Google. Generated tests are proposals. Expected outputs come from GnuCOBOL runs,
not from Gemini, and parity results are evidence within the tested inputs only.
