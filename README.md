# LegacyGuard

LegacyGuard builds a verified test suite around a legacy COBOL batch program before anyone changes or
translates it. **Gemini proposes test inputs. The original program, run on GnuCOBOL, produces the
expected outputs.** An engineer reviews each test, and the accepted suite then checks a Python
translation. One that still runs but has a planted rounding bug fails with 12.50 expected and 12.51 found.

Built for CODE RED '26, Niveus PS 01 "Verified AI Modernization of Legacy Code". It covers one module,
CBACT04C (the interest calculator from AWS CardDemo), end to end.

## How it works

| Step | What happens | Where |
| --- | --- | --- |
| Analysis | Parser lists paragraphs, every IF / EVALUATE / READ INVALID KEY arm, and the files. Gemini adds a plain-English rule per arm; any line number it gets wrong is flagged Unverified | `runner/branches.py`, `engine/analyze.py` |
| Generate | Gemini returns test inputs as JSON field values; a deterministic codec encodes them into fixed-width records (EBCDIC overpunch signs) | `engine/generate.py`, `runner/codec.py` |
| Execute | Each test runs on GnuCOBOL in a fresh temp folder; gcov gives per-line hits, and branch-arm coverage is computed from them | `runner/run.py`, `runner/coverage.py` |
| Repair loop | Uncovered arms and failed attempts go back to Gemini, up to 4 rounds; it stops on a plateau, the round limit or the quota | `engine/loop.py` |
| Review | Accept, reject or edit and re-run each test, or write your own test inputs (POST /api/modules/{id}/tests). Verified / Unverified badge (did the run hit the claimed arm?); Sensitive badge when inputs hold card or account numbers | web: Review |
| Parity | The accepted suite runs against `translations/cbact04c.py` (correct) and `cbact04c_bug.py` (round() instead of truncation) | `runner/parity.py` |
| Evaluation | Shipped sample data vs a one-shot Gemini baseline vs the loop: coverage, wrong guessed outputs, calls, tokens, time, cost | `eval.py` |

Parity results are **evidence within the tested inputs**, not a guarantee of equivalence.

## Where Gemini is used

| Task | Model (see `engine/config.py`, `docs/models.md`) | What it decides |
| --- | --- | --- |
| `analyze` | `LG_ANALYSIS_MODEL` (default `gemini-flash-latest`) | Paragraph purposes, business rules, file purposes. Never line numbers |
| `generate` | `LG_GENERATION_MODEL` (default `gemini-flash-lite-latest`) | Test inputs only, never expected outputs |
| `baseline` | same as generate | 10 tests with guessed outputs, used only to measure how often guessing is wrong |

All calls go through `engine/gemini_client.py`: disk cache (`cache/`), replay mode (`LG_REPLAY=1`),
4 retries with exponential backoff and jitter on 429/5xx, and a log in the `gemini_calls` table of
`data/legacyguard.db`. The API key lives only in the server's `.env`; it is never logged, returned by
the API or shown in the UI. Only the open-source CardDemo sample is sent to the free tier.

## Setup (WSL Ubuntu)

```bash
cd /mnt/c/Desktop/codered          # or your clone
bash setup_wsl.sh                  # apt installs GnuCOBOL + gcc (asks for your sudo password), venv, build
nano .env                          # GEMINI_API_KEY=...
```

## Run

```bash
bash run_api.sh                                   # API on http://localhost:8000 (docs at /docs)
~/lg-venv/bin/python -m pytest -q                 # tests
~/lg-venv/bin/python eval.py                      # writes eval/results.json and eval/results.md (--runs 3 for 3 runs)
```

Web app (Windows or WSL, Node 22):

```bash
cd web && npm install && npm run dev              # http://localhost:5173, proxies /api to :8000
```

Demo switches in `.env` (restart the API after changing them): `LG_REPLAY=1` serves only saved Gemini replies
and shows a "Replay mode" banner (it can also be toggled in the About panel). `LG_SIMULATE_429=1` makes every
live call return 429, to show the retry counter and the "Gemini quota reached - using saved replies" fallback.

## Verified facts the runner depends on

- Compile flags: `cobc -m -std=ibm -fsign=EBCDIC -g -A "--coverage -fno-lto -O0" -Q "--coverage -fno-lto"`.
  Without `-fsign=EBCDIC`, a balance of -500.00 is silently read as +500.00.
- `COMPUTE` without `ROUNDED` truncates: 1000.40 at 15% gives 12.50 (Python `round()` gives 12.51).
- The date is pinned with `COB_CURRENT_DATE`; TRAN-ORIG-TS and TRAN-PROC-TS are masked before comparing.
- Harness: `runner/harness/` has RUNINT (driver for the PARM date), CEE3ABD (stub for IBM's abend service),
  LOADIDX (text to indexed files) and UNLOADACCT (indexed ACCTFILE back to text).

## Limits

Batch programs only (no CICS or DB2). ASCII sample data, not EBCDIC binary. GnuCOBOL is not the mainframe
runtime. Only CBACT04C has a harness: uploading another program gives a clear message. The pass rate on
unmodified code is 100% by construction; the real measures are coverage and planted bugs caught.

A plan for taking the method to all 12 CardDemo batch programs is in [docs/pilot.md](docs/pilot.md).

## Sample source and license

`samples/` holds CBACT04C.cbl, five copybooks and ASCII data from
[AWS CardDemo](https://github.com/aws-samples/aws-mainframe-modernization-carddemo), Apache-2.0
(`samples/LICENSE-CardDemo`).
