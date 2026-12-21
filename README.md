# LegacyGuard

Old COBOL is hard to change safely, mostly because nobody has written tests for it. LegacyGuard
writes a verified test suite first, so you can see what the program does before you touch it or translate it.

The split is deliberate. **Gemini suggests test inputs. The original program, run on GnuCOBOL, decides the
expected outputs.** An engineer reviews each test. The accepted tests then run against a Python translation.
If that translation still runs but has a rounding bug, the suite catches it: the example here expects `12.50`
and finds `12.51`.

LegacyGuard was built for CODE RED '26, Niveus Solutions PS 01, "Verified AI Modernization of Legacy Code".

## Where things stand

- **CBACT04C** (the interest calculator from AWS CardDemo) runs end to end: analysis, test generation, review,
  parity check and report.
- **The other CardDemo batch programs** are in `samples/`. They are being registered one at a time. The app
  shows each one as ready or unsupported, with the reason. Nothing is marked ready until it has a harness.
- **Coverage and evaluation numbers** come from `python eval.py` (results in `eval/results.md`). Only
  CBACT04C has been evaluated so far.

| Program | Status | Line % | Arm % | Baseline wrong-guess % | Planted bugs caught | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| `CBACT04C` | Ready | 78.9 | 71.7 | 100 | 1 of 1 | Harness, codec, parser, `translations/cbact04c.py` and `cbact04c_bug.py` |
| `CBACT01C` | In samples, not ready | - | - | - | - | Harness and translation in progress |
| `CBACT02C` | In samples, not ready | - | - | - | - | Harness and translation in progress |
| `CBACT03C` | In samples, not ready | - | - | - | - | Harness and translation in progress |
| `CBCUS01C` | In samples, not ready | - | - | - | - | Harness and translation in progress |
| `CBTRN01C` | In samples, not ready | - | - | - | - | Translation exists; harness pending |
| `CBTRN02C` | In samples, not ready | - | - | - | - | Harness pending |
| `CBTRN03C` | In samples, not ready | - | - | - | - | Harness pending |
| `CBSTM03A` | In samples, not ready | - | - | - | - | Harness pending |
| `CBSTM03B` | In samples, not ready | - | - | - | - | Harness pending |
| `CSUTLDTC` | Utility, not a target | - | - | - | - | Called by other programs |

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
| Parity | The accepted tests run against `translations/cbact04c.py` (correct) and `cbact04c_bug.py` (uses `round()` instead of truncation). Gemini can suggest a fix, and the server re-runs the tests to check it | `runner/parity.py`, `engine/suggest_fix.py` |
| Evaluation | Sample data, a one-shot Gemini baseline and the repair loop, compared on coverage, wrong guesses, calls, tokens, time and cost | `eval.py` |

Parity results are **evidence within the tested inputs**. They say nothing about behaviour outside those inputs.

## Where Gemini is used

| Task | Model | What it decides |
| --- | --- | --- |
| `analyze` | `LG_ANALYSIS_MODEL`. The demo server uses `gemini-3.5-flash` | Paragraph purposes, business rules, file purposes. Never line numbers |
| `generate` | `LG_GENERATION_MODEL`. The demo server uses `gemini-3.5-flash` | Test inputs only, never expected outputs |
| `baseline` | Same as `generate` | Ten tests with guessed outputs, used only to measure how often a guess is wrong |
| `suggest_fix` | Same as `analyze` | One patch to the Python translation. The server re-runs the accepted tests on it |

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

1. **Check it can run.** Batch COBOL only: no `EXEC CICS` and no `EXEC SQL`. If `cobc` rejects a program, mark it unsupported and say why. Don't fake a run.
2. **Add the files.** Put the `.cbl` in `samples/`, copybooks in `samples/cpy/`, and ASCII records in `samples/data/`. Keep the source and licence notes with them.
3. **Check the data types.** Look at every `PIC` and `USAGE` clause (`COMP-3`, `COMP`/`BINARY`, `REDEFINES`, `OCCURS`) against `runner/copybook.py` and `runner/codec.py`. Add round-trip tests in `tests/test_codec.py` for anything missing.
4. **Wire up the harness.** Register the file keys, copybooks, record lengths and data files in `runner/paths.py`. Add the driver and file loaders in `runner/harness/`. Compile them in `runner/build.py` with the verified flags, and set the `DD_<FILEKEY>` variables and `COB_CURRENT_DATE` in `runner/run.py`.
5. **Mask the noisy fields.** Timestamps and counters change between runs. Add them to `MASKED` in `runner/parity.py`, with a comment saying why.
6. **Write the translations.** Write a faithful Python version, using `Decimal` and truncation where `COMPUTE` has no `ROUNDED`. Write one buggy variant too. Register both in `runner/parity.py`.
7. **Register and test.** Add the module to `api/main.py`. Add tests for the codec, the GnuCOBOL run and the parity check. Run `pytest -v`, then `python eval.py` to update the table above.

## Continuous integration

GitHub Actions (`.github/workflows/ci.yml`) runs on every push and on pull requests to `main`:
- **`test`:** installs `gnucobol3`, `gcc` and `libc6-dev` on Ubuntu, builds the harness, and runs `pytest -v`.
- **`web`:** runs `npm ci`, `npm run lint`, `npm test` (Vitest) and `npm run build` in `web/`.

## Facts the runner relies on

- Compile flags: `cobc -m -std=ibm -fsign=EBCDIC -fdefaultbyte=32 -g -A "--coverage -fno-lto -O0" -Q "--coverage -fno-lto"`. Without `-fsign=EBCDIC`, a balance of `-500.00` is read as `+500.00`. Without `-fdefaultbyte=32`, the unwritten tail of a text field holds spaces on one machine and NUL bytes on another.
- `COMPUTE` without `ROUNDED` truncates. `1000.40` at 15% gives `12.50`. Python's `round()` gives `12.51`.
- The date is pinned with `COB_CURRENT_DATE`. `TRAN-ORIG-TS` and `TRAN-PROC-TS` are masked before comparing.
- `runner/harness/` holds `RUNINT` (the driver that takes the PARM date), `CEE3ABD` (a stub for IBM's abend service), `LOADIDX` (text into indexed files) and `UNLOADACCT` (the indexed `ACCTFILE` back to text).

## Limits

- Batch programs only. No CICS or DB2.
- ASCII sample data, not EBCDIC binary files.
- GnuCOBOL is not the mainframe runtime.
- Only CBACT04C is ready in the demo right now. Uploading another program returns a clear message saying why.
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
