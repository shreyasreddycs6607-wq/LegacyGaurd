# LegacyGuard

Old COBOL is hard to change safely, mostly because nobody has written tests for it. LegacyGuard
writes a verified test suite first, so you can see what the program does before you touch it or translate it.

The split is deliberate. **Gemini suggests test inputs. The original program, run on GnuCOBOL, decides the
expected outputs.** An engineer reviews each test. The accepted tests then run against a Python translation.
If that translation still runs but has a rounding bug, the suite catches it: the example here expects `12.50`
and finds `12.51`.

LegacyGuard was built for CODE RED '26, Niveus Solutions PS 01, "Verified AI Modernization of Legacy Code".

## Finding your way around

The app has six sections: **Dashboard**, **Projects**, **Modernize**, **Knowledge**, **Reports** and **Settings**. Start a
project, press **Start Modernization**, and it goes on until an engineer has to decide. The **Simple / Advanced** switch at
the top changes how much is shown, never the data. [docs/feature-map.md](docs/feature-map.md) says where every feature is.

## Where things stand

All 44 COBOL programs of AWS CardDemo are in `samples/`, and the Programs page (under Projects) lists each one with its status.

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
- **Convert old code to a new language.** On Convert code, upload a program. LegacyGuard recognises the CardDemo programs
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
- **Research.** Which papers this rests on, what we measured, and where they disagree with us: [docs/research.md](docs/research.md).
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

### Latest evaluation (all 13 programs, 22 Dec 2026, 19:55 UTC, before the limit tests of 23 Dec)

One live run per source and program, `gemini-3.1-flash-lite` for every call, no failed runs. Percentages are averages
over the programs; the analysis calls are counted separately in the full table: [eval/results.md](eval/results.md).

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
  the 11 of 13 above stays the fair number until a new evaluation ([docs/research.md](docs/research.md)).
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

## How it works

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

## Where Gemini is used

| Task | Model | What it decides |
| --- | --- | --- |
| `analyze` | `LG_ANALYSIS_MODEL` | Paragraph purposes, business rules, file purposes. Never line numbers |
| `chat` | `LG_CHAT_MODEL` (`gemini-3.5-flash`), then `LG_GENERATION_MODEL` | Answers about the program. Cited lines are checked by the parser |
| `generate` | `LG_GENERATION_MODEL` | Test inputs only, never expected outputs |
| `baseline` | Same as `generate` | Ten tests with guessed outputs, used only to measure how often a guess is wrong |
| `translate` | `LG_CONVERT_MODEL` (`gemini-3.5-flash`), then `LG_GENERATION_MODEL` | The converted program. Running it next to the original decides whether it is right |
| `suggest_fix` | Same as `analyze` | One patch to the Python translation. The server re-runs the accepted tests on it |

**Suggested fixes, measured live on 22 Dec 2026** (one call per program, one failing test each, planted-bug copies with
comments removed): `gemini-3.5-flash` fixed 10 of 12, and the re-run verified those 10. Its patches for CBIMPORT and
CBSTM03A ran but still differed, and were reported as not verified. An answer took 28 to 208 seconds. With
`gemini-3.1-flash-lite` (about 5 seconds), CBACT04C was fixed and verified on its 14 accepted tests; for CBTRN02C it quoted
code that is not in the file, so the patch was refused. A patch that does not pass now gets one retry, in which the model
sees what still differed. Tried again that way, CBIMPORT was fixed and verified (65 seconds); CBSTM03A still was not, after two attempts.

The defaults in `engine/config.py` are `gemini-3.5-flash` (analysis) and `gemini-3.1-flash-lite`
(generation), both checked live on 22 Dec. The demo server sets its own values through `.env` or the
Render environment settings.

Every call goes through `engine/gemini_client.py`. It keeps a disk cache in `cache/`, supports replay mode
(`LG_REPLAY=1`), retries 429 and 5xx errors four times with exponential backoff and jitter (or for as long as the free tier's per-minute
limit asks), and logs each call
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

### Signing in, accounts and the activity log

The app opens with a sign-in page. A new database gets four demo accounts, `REV001` to `REV004`, with the password `demo@123`. That
password is public, so the demo accounts show who did what in a demo and protect nothing. For real use, set `LG_DEMO_PASSWORD`
before the first start.

- **More accounts:** "Create an account" on the sign-in page asks for an ID, a password and the creation code. The code is
  `LG_CREATION_CODE`, or, when that is not set, a random one the server writes to `data/creation_code.txt` (never committed).
- **Activity** in the menu lists every action with who and when, for everybody who is signed in. "Download Excel file" saves the
  filtered lines and the history of every project. Lines are only added; the database refuses changes.
- `LG_LOGIN=0` switches sign-in off, for scripts on your own computer.

### The translations in other languages

They need their own tools; a language whose tool is missing is greyed out in the app. On Ubuntu 24.04:
`sudo apt-get install -y openjdk-21-jdk-headless golang-go rustc g++ dotnet-sdk-10.0`, and Node 22.18 or later for
TypeScript. `python -m runner.languages` compiles them all, which takes a minute or two; otherwise each is compiled the
first time it is used. The sources written by rule are then in `build/lang/<language>/programs/src/`. The
Docker image has them ready.

### Converting your own code

Convert code always works for the built-in examples and for unchanged CardDemo programs. `LG_OWN_CODE=1` in `.env` also
allows programs, and new versions, that people bring. That runs their code on your machine: it gets none of the server's
keys, limits on time, memory and output, and, where the API runs as root on Linux or WSL, a user of its own with no
network and no view of the project. A container such as Render's cannot take the network away, so leave it off there.

### Modernizing a program step by step

The Modernize section takes one COBOL program through five stages (Understand, Business rules, Convert, Test and verify, Review and
finish). Behind them are 24 steps, from the source to an engineer's decision: rules and their
review, conversion to Python that follows the approved rules, tests, both programs run side by side, diagnosis, corrected
versions, new inputs, approval and seven Markdown documents. Every version, result and decision is kept, and a result is
shown as out of date when something it was made from changed. It stops where an engineer has to decide.

The withdrawal example (`samples/pipeline/`) needs no model: choose the version with a planted mistake on the Code tab, run
the comparison, then use the reference. Nothing new has to be installed, and the database gets its new tables when the
server starts. Generated programs only run when the server can shut them in (Linux namespaces or a separate user, as with
Convert code). `LG_WEAK_ISOLATION=1` accepts time and memory limits alone; use it on your own computer only.
Rules, risk and search come from the Knowledge workspace. A rule has one record: reviewing it on either screen counts on
both, and test results and accepted fixes go back to Knowledge. Details: [docs/person2-codebase-analysis.md](docs/person2-codebase-analysis.md) and
[docs/pipeline-contracts.md](docs/pipeline-contracts.md).

### Sample companies

`datasets/enterprise_samples/` holds three made-up companies (banking, payroll, insurance): COBOL programs, copybooks and
policies. Choose one under Knowledge, or start a project with one of its programs under Modernize. The
Policies tab compares the limits in the code with those in the policies. A difference waits for an engineer, and a decision
never changes the program. The answers for scoring are in `datasets/evaluation_only/`, which the app does not read;
`python eval_rules.py` measures the rule extraction and writes [eval/business_rules.md](eval/business_rules.md).

### With a local model instead of Gemini

Install [Ollama](https://ollama.com), run `ollama pull qwen2.5-coder:7b`, and set `LG_BACKEND=ollama` in `.env`.
Every task then goes to that model, at no cost, and nothing leaves the machine: addresses outside your own network and
Ollama's cloud models are refused, and it never falls back to Gemini. `LG_OLLAMA_MODEL`, `LG_OLLAMA_URL` and
`LG_OLLAMA_CTX` change the model, address and context size. A 7B model explains a program well but writes weak tests and
fixes; the measurements are in [docs/models.md](docs/models.md).

If the API runs in WSL and Ollama on Windows, WSL cannot reach it by default. Either install Ollama inside WSL, or
put `networkingMode=mirrored` under `[wsl2]` in `%UserProfile%\.wslconfig` and run `wsl --shutdown`.

Demo switches (set in `.env`, then restart the API):
- `LG_DEBUG=1` shows the replay switch in the About panel. Without it the switch is hidden and the API refuses it.
- `LG_REPLAY=1` uses only saved replies from `cache/`. The app shows a "Replay mode" banner. With `LG_DEBUG=1` you can also turn it on from the About panel.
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

1. **Check it can run.** Batch COBOL runs as it is. The stand-in for CICS, SQL, IMS and MQ covers what the 30 bundled programs use; another program may need more commands in `runner/region.py`. Don't fake a run.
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
- `runner/harness/` holds `RUNINT` (the driver that takes the PARM date), `CEE3ABD` (a stub for IBM's abend service), `LOADIDX` (text into indexed files), `IOFAULT` (makes a chosen file operation fail) and `UNLOADACCT` (the indexed `ACCTFILE` back to text) for CBACT04C, plus the stubs the other programs call: `COBDATFT`, `CEEDAYS`, `MVSWAIT`, and `DRVDTC`, which calls `CSUTLDTC`. Loaders for the other programs' indexed files are generated per record layout.

## Limits

- CICS, DB2, IMS and MQ are a stand-in written for the bundled programs, not the IBM products. It keeps their documented
  rules and return codes for the commands those programs use, and has not been compared with a real mainframe.
- ASCII sample data, not EBCDIC binary files.
- GnuCOBOL is not the mainframe runtime.
- The translations are checked on field values that are valid for their PIC. On letters in a numeric field, where a
  mainframe program would normally abend, six of them behave differently from GnuCOBOL.
- Uploaded programs that use CICS, DB2, IMS or MQ do not run yet.
- The 30 online, DB2, IMS and MQ translations follow the COBOL paragraph by paragraph and call the same stand-in as the
  original, so a mistake in the stand-in would not show in parity. They are not idiomatic Python. On some fields that
  hold no valid number, random probes still found moves and comparisons where our Python rules differ from GnuCOBOL.
- We made the translations in other languages too. Those of the interest calculator are by hand. The others are written by
  rule from one source, so they read like COBOL, and a mistake in those rules would be in all seven. Files are read and
  written by LegacyGuard on their behalf.
- Convert code takes one source file in its language's standard library. COBOL can bring copybooks, and works on files or
  on what is typed and printed; the 31 CardDemo programs that use CICS, DB2, IMS or MQ, or run only inside another
  program, are recognised but not converted. Missing files and failing file operations are not part of its tests.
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
