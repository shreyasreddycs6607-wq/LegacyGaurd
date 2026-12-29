# LegacyGuard

**Tests for old COBOL, written before anyone changes it.**

Old COBOL is hard to change safely, mostly because nobody has written tests for it. LegacyGuard builds a checked test suite
around a program first, so an engineer can see what it does before translating it.

> **Gemini proposes test inputs. The original program, run on GnuCOBOL, decides the expected outputs. An engineer approves.**

The accepted tests then run against a translation. If it runs but has a rounding bug, the suite catches it: in the example
here COBOL gives `12.50` and the faulty translation `12.51`.

Live demo: https://legacyguard-cbc7.onrender.com (free hosting, so the first load can take a minute).
Built by team QuadCore for CODE RED '26, Niveus Solutions PS 01, "Verified AI Modernization of Legacy Code".

![A sample bank program as numbered steps in plain words, each with its COBOL line](docs/images/process-flow.jpg)

## What it does

- **Analysis.** A parser lists every paragraph and decision with its line numbers. Gemini explains them in plain English.
- **Generate tests.** LegacyGuard writes its own tests first: missing files, boundary values, failing reads and writes. Gemini is
  asked only for what is still not covered.
- **Review.** An engineer accepts, rejects or edits each test.
- **Parity check.** The accepted tests run on a translation, and every output field is compared. Planted bugs show whether the
  tests would notice a mistake.
- **Report.** Coverage, tests, parity and the evaluation as a page, a PDF or a zip of tests that runs without LegacyGuard.
- **Knowledge.** Business rules, dependencies, the process flow in plain words, and a comparison with written policies.
- **Modernize.** One program from its source to an approved Python version, with every decision kept.
- **Activity.** Who did what and when, with an Excel download.

[docs/feature-map.md](docs/feature-map.md) says where each feature is in the app.

## Results

All 44 COBOL programs of [AWS CardDemo](https://github.com/aws-samples/aws-mainframe-modernization-carddemo) are in `samples/`:
13 batch programs that run on GnuCOBOL, 1 subroutine, and 30 that use CICS, DB2, IMS or MQ and run on a stand-in we wrote for those.

Evaluation of the 13 batch programs, 22 Dec 2026, one run each:

| Source of the tests | Lines % | Decision outcomes % | Wrong expected outputs | Planted bugs caught |
| --- | --- | --- | --- | --- |
| Sample data shipped with CardDemo | 70.6 | 52.0 | - | - |
| Gemini alone, guessing the outputs once | 74.8 | 59.5 | 87.4% | - |
| LegacyGuard | 99.0 | 94.6 | none: GnuCOBOL decides | 11 of 13 |

Two planted bugs were missed in that run. [docs/programs.md](docs/programs.md) says why and has the results for each program;
the full tables are in [eval/results.md](eval/results.md). Parity results are **evidence within the tested inputs**. They say
nothing about other inputs.

## Run it

With Docker:

```bash
cp .env.example .env              # add your GEMINI_API_KEY
docker compose up --build         # http://localhost:8000
```

On Ubuntu 24.04 or WSL, with Node 22 or later:

```bash
bash scripts/setup_wsl.sh         # GnuCOBOL, Python packages, the COBOL harness, .env
bash scripts/run_api.sh           # the API on http://localhost:8000
cd web && npm install && npm run dev     # in a second terminal: http://localhost:5173
```

Sign in with `REV001` and `demo@123`. That password is public and is for demos only. Accounts, local models, other languages and
deployment are in [docs/setup.md](docs/setup.md).

Tests:

```bash
~/lg-venv/bin/python -m pytest           # 1,080 tests; needs GnuCOBOL
cd web && npm test                       # 75 tests
```

## Where Gemini is used

| Task | What Gemini gives | What checks it |
| --- | --- | --- |
| Analysis | Explanations of paragraphs, decisions and files | The parser finds the structure and the line numbers |
| Test inputs | Input values only | GnuCOBOL runs them and gives the expected outputs |
| Suggested fix | One patch to a translation that failed | The accepted tests run again on the patched copy |
| Conversion (Modernize) | Python code, and corrections to it | Both programs run on the same tests; an engineer approves |
| Rule wording (Knowledge) | Plain English for rules the parser found | An engineer reviews each rule |
| CobolBot and chat | Answers to questions | Lines cited about a program are checked against the source |
| Evaluation baseline | Guessed outputs | Used only to measure how often a guess is wrong |

Every call goes through `engine/gemini_client.py`. The API key stays on the server. Models, limits and measurements are in
[docs/models.md](docs/models.md).

## What is in this repository

| Folder or file | What it holds |
| --- | --- |
| `api/` | The web API (FastAPI), sign-in and PDF reports |
| `engine/` | Gemini calls, test generation, the repair loop, `knowledge/` (rules and search), `pipeline/` (Modernize) |
| `runner/` | The COBOL parser, builds and runs on GnuCOBOL, coverage, parity, planted bugs; `harness/` holds the COBOL and C helpers |
| `translations/` | The Python translations with their planted-bug copies, and other languages |
| `web/` | The React app |
| `samples/` | The CardDemo programs, copybooks and data |
| `datasets/` | Three made-up companies, and the answers used only for scoring |
| `tests/` | The Python tests |
| `eval.py`, `eval_rules.py`, `eval/` | The two evaluation scripts and their results |
| `scripts/` | Setup and start scripts for WSL and Linux |
| `docs/` | The guides; start at [docs/README.md](docs/README.md) |

## Limits

CICS, DB2, IMS and MQ are our own stand-in, not the IBM products, and GnuCOBOL is not a mainframe. The sample data is ASCII.
Uploaded programs that need CICS, DB2, IMS or MQ do not run yet. The full list is in [docs/limits.md](docs/limits.md).

## Licence and credits

Our code is under the MIT licence ([LICENSE](LICENSE)). The CardDemo programs, copybooks and data in `samples/` come from AWS
CardDemo under Apache-2.0 (`samples/LICENSE-CardDemo`).

LegacyGuard is a student project for CODE RED '26. It is not affiliated with or endorsed by Niveus Solutions, NTT DATA or Google.
