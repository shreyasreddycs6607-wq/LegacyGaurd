# LegacyGuard contracts

The routes of the modernization pipeline (`/api/projects/...`) are in [pipeline-contracts.md](pipeline-contracts.md). They are additions.

## Unified workflow additions (28 December 2026)

These routes are additive. Existing analysis, generation, review and parity response shapes are unchanged.
The new model workflows accept bundled open-source CardDemo modules only. Uploaded/client code is refused
before a model call. All model requests use `engine/gemini_client.py`, including its existing retry, cache,
replay and usage logging. No API keys are accepted by these routes.

| Method | Path | Request and response |
| --- | --- | --- |
| POST | `/api/modules/{id}/understand` | No body. Returns `{module, summary, structure, claims, model, usage, created_at, source_sha256}`. `structure` is the parser map. Each claim retains `kind`, `target`, `explanation`, `start_line`, `end_line`, plus `status: verified/unverified` and `parser_range: {start_line, end_line}`. `usage` is the corresponding call's model, input/output tokens, cache flag, retries and timestamp, or null if unavailable. Stored in SQLite `understandings`. |
| POST | `/api/modules/{id}/translate` | No body. Requires a batch module and accepted, comparable tests. Returns `{id, module, attempts, code, status, verified, traceability, accepted, fresh, smallest, model, source_sha256, note, history}`; `repair_error` is present if a later model call fails. Initial generation plus at most two repairs. Each candidate is saved under a new `data/staging/<id>/attempt-N.py`; human translations are never overwritten. `accepted` and `fresh` contain `tests_run`, `tests_passed`, `diffs`, and optional `problem`/`timed_out`. `fresh` may be null. |
| POST | `/api/modules/{id}/test` | No body or `{translation_id: "<id returned by translate>"}`. Returns `{job_id}`. Runs the existing deterministic-first, branch-guided loop. An optional candidate is compared against the generated tests' original-program outputs after generation. Tests still require engineer review. A candidate must belong to this module and its source hash must still match. Poll the existing jobs endpoint. |
| GET | `/api/modules/{id}/baseline-eval` | No body. Returns `{module, available, generated_at, runs, tests, translation, translation_parity, note}`. Reads the module's persisted evaluation rows, test labels, latest generated translation and latest job's candidate parity. It does not start an evaluation or a model call. `tests` contains `{id, author, target_arm, claim_vs_run, sensitive}`; `author` is `deterministic`, a model ID, or `human`. |

Citation verification checks ranges, not the truth of an English explanation. Paragraph and arm claims
must match parser ranges exactly; a business rule's range must lie within its named paragraph or arm.
Absent, unknown or invalid citations are unverified. The current file parser does not expose declaration
ranges, so file citations remain unverified and their parser range is null-valued.

Translation results also contain `usage: {calls, tokens_in, tokens_out, retries, failed_calls,
cached_calls, seconds, cost_usd}` for this generation/repair invocation. Costs are token-based estimates
using the configured price table. The existing module-load route now returns HTTP 400 (rather than 500)
for a GnuCOBOL compile error; its `{error, message}` response shape is unchanged.

Generated Python uses `run(files)` and the existing parity record format. Imports are limited to selected
Decimal, codec and Field helpers. It executes in a subprocess with a temporary working directory, an
allowlisted environment and a maximum 30-second timeout. This restricted worker is not an OS sandbox for
arbitrary uploaded code. Candidate code cannot import model clients, filesystem or process modules. Classes, `match` statements and
frame, generator, traceback or code attributes are refused.

A translation is verified only when its citations pass, all comparable accepted tests match, and a
nonempty set of fresh inputs also matches. Up to 24 fresh candidates are proposed per successful accepted
test pass; duplicates of accepted or previously exposed fresh inputs are excluded. Actual fresh counts
are reported. Every fresh expected output comes from the original program. Repair feedback includes
executable differences and a bounded shrink result where a difference exists. `verified` is evidence
within the tested inputs. It is not proof about other inputs or a mainframe runtime.

Evaluation rows now include the same field-level parity comparison for all three approaches, mutation
counts, a bounded smallest failing input, and call retry/failure totals. The one-shot predictions are
scored separately; they never become the suite's golden outputs. `wrong_expected` is the percentage of
predicted fields that differed, not a whole-test failure percentage. The report's `generated_at` identifies
when the saved evaluation ran; old result files are not silently recomputed or backfilled.

Validation commands (Python 3.12, from the repository root):

```sh
python -m pip install -r requirements.txt
python -m pytest tests/test_workflow.py tests/test_codec.py tests/test_codec_extended.py tests/test_branches.py tests/test_eval.py -q
python -m pytest tests -q
python eval.py --modules CBACT04C --runs 1
python eval.py --modules CBACT04C --runs 1 --replay
```

The full suite and evaluation require GnuCOBOL and gcov, normally in WSL/Linux. Replay needs matching
cached replies; a cache miss is reported, never replaced with invented results. Model quota errors use
the existing structured error handling. Completed tests remain stored. Invalid modules use the existing
400/404 checks; translation compile and original execution timeout errors produce structured 400 responses.

Fixed on 8 Dec 2026. The API, the engine and the web app all use these names and shapes.
Change them only on purpose, and update this file in the same commit.

## File keys
Input files: `TCATBALF`, `XREFFILE`, `DISCGRP`, `ACCTFILE`. Output files: `TRANSACT`, plus the
rewritten `ACCTFILE`. Field names are the copybook names (for example `TRAN-CAT-BAL`).

| File key | Copybook | Record length |
| --- | --- | --- |
| TCATBALF | CVTRA01Y | 50 |
| XREFFILE | CVACT03Y | 50 |
| DISCGRP | CVTRA02Y | 50 |
| ACCTFILE | CVACT01Y | 300 |
| TRANSACT | CVTRA05Y | 350 |

## Endpoints

| Method | Path | Returns |
| --- | --- | --- |
| GET | /api/health | `{gemini_key_loaded: bool, cobc_version, replay_mode: bool, gemini_calls_today}`. Also `code_edit: bool` (22 Dec): whether /parity/try accepts an edited line; `debug: bool`, `backend: "Gemini" or "Ollama"` and `backend_problem: str or null` (why the chosen backend cannot answer now) (23 Dec) |
| GET | /api/modules | `{modules: [{id, name, status, reason}]}`. `status` is `ready`, `subroutine` (bundled, tested through the program that calls it; added 22 Dec), `unsupported` (an upload that uses CICS, SQL, IMS or MQ) or `failed` (cobc rejects it); `reason` is plain English: empty when ready, or a note on a line-preserving compatibility patch (added 9 Dec) or on the CICS, DB2, IMS or MQ stand-in it runs on (23 Dec). All 44 CardDemo programs are listed (22 Dec) |
| POST | /api/modules | `{module_id, status}`. Body: `{"sample": "<any bundled ready program id>"}` (any of the 43 since 23 Dec), or a multipart upload: form field `file` (.cbl/.cob) plus optional repeated field `copybooks`. The program is registered under its PROGRAM-ID. If it is not `ready` the response is a 400 (`invalid_input` or `compile_error`) with the reason, and it still appears in GET /api/modules. Since 22 Dec an upload is `ready` when it compiles and every file has a record length; `sample` then also accepts its id to reload it |
| POST | /api/modules/{id}/analyze | Analysis |
| POST | /api/modules/{id}/generate | `{job_id}`. Starts the repair loop in the background |
| GET | /api/jobs/{job_id} | `{status, round, max_rounds, line_pct, arm_pct, stop_reason, log: [str]}`. Also `mutation: {caught, mutants}` once the job has checked its tests against changed copies of the translation (23 Dec) |
| GET | /api/modules/{id}/jobs | `{jobs: [{job_id, status, stop_reason, line_pct, arm_pct, created_at}]}`, newest first, at most 20. A job still running reports its live status and coverage. The web app uses it to find the latest job after a reload or in a new browser (added 21 Dec) |
| GET | /api/modules/{id}/tests | `[TestCase with its RunResult]` |
| POST | /api/modules/{id}/tests | TestCase. Body: `{"inputs": {...}, "target_arm": "B07.then", "rationale": "..."}`; a test the engineer writes, run on GnuCOBOL. `target_arm` and `rationale` are optional; `provenance.source` is `engineer` (added 9 Dec) |
| PATCH | /api/tests/{test_id} | TestCase. Body: `{"decision": "accept"}`, `{"decision": "reject"}`, or `{"inputs": {...}}` (an edit re-runs the test) |
| POST | /api/modules/{id}/parity | ParityReport. Body: `{"translation": "correct"}` or `{"translation": "bug"}`. A program with no checked translation gets a 400 `invalid_input` saying so (22 Dec) |
| GET | /api/modules/{id}/languages | `{languages: [{id, name, file, ready, reason, source, bug: {line, original, changed}}]}`: translations in languages other than Python: for every program that runs on its own (only for CBACT04C before 29 Dec). `ready` is false when the server lacks the tool to run one. `/parity`, `/parity/smallest` and `/parity/fresh` take an optional `"language": <id>` (default `"python"`), and the ParityReport then has `language` (added 26 Dec) |
| GET | /api/translate | `{languages: [{id, name, ext, ready, reason}], examples: [{id, name, language, about, source}], own_code, max_source}`: what the Translate code screen offers. `own_code` is true only with `LG_OWN_CODE=1` (added 26 Dec) |
| POST | /api/translate/recognise | body `{name, source, copybooks: {file: text}}` → `{language, module, match: same\|changed\|renamed\|null, changed_lines, program_id, kind, job, reads, writes, check: records\|console\|null, reason, contract}`: which program a file is. `check` null means it cannot be converted here, and `reason` says why. A COBOL batch program that is not from CardDemo is registered as an upload (added 26 Dec) |
| POST | /api/translate | body `{example}` or `{source, source_language}`, with `target_language` and optionally `target_source` (check this translation, no model) and `tests: [{why, stdin, files}]` (up to 40; without them the model proposes inputs) → `{job_id}`. For COBOL that `recognise` checks by `records`, the tests are the program's accepted tests, its sample data and boundary values, and `tests` is ignored. 400 for own code when `own_code` is false; the examples and unchanged CardDemo programs always run (added 26 Dec) |
| GET | /api/translate/{job_id} | `{job_id, status: running\|done\|failed, source_language, target_language, source, own_translation, log, rounds: [{round, compiled, passed, run, new_inputs}], notes, module, not_compared, result, error, seconds, note}`; `result` also has `remarks: [{line, rule, text}]`, what reading the new code showed for a COBOL program (28 Dec), and is `{code, round, build_error, tests: [{why, stdin, files, expected, actual, difference}], passed, new_inputs: {run, passed} \| null, match}`. The original program's run is `expected`. `difference` is `{where, line, field?, expected, actual}`. While it runs, `result` is null. Jobs are kept in memory (added 26 Dec) |
| GET | /api/translate/{job_id}/download | zip: `original/`, `translation/`, `tests.json`, `run_tests.py`, `README.txt` (added 26 Dec) |
| POST | /api/modules/{id}/parity/suggest-fix | FixSuggestion. Body as parity. Gemini proposes one patch to the Python translation; the server re-runs the accepted tests on the patched code, then about 40 new inputs (`fresh: {passed, run}`, 24 Dec), and sets `verified` only when both match (added 9 Dec; for every program with a translation since 22 Dec) |
| POST | /api/modules/{id}/mutation | MutationScore: `{module, mutants, of, caught, survivors: [{line, change}], tests, note}`. Single-change copies of the correct translation (comparison flipped, + and - swapped, a constant off by one, int/round swapped, leading zeros dropped) run against the accepted tests; a crash or a hang counts as caught. The latest result also appears as `mutation` in the Report (added 22 Dec) |
| POST | /api/modules/{id}/cobol-mutation | MutationScore of the COBOL itself, for every program: single changes planted in copies of the source, compiled and run against the accepted tests. Each entry of `survivors` also has `code`, the line in the program. `only: {test_id: [{line, change, code}]}` lists the changes a single test noticed (24 Dec). A call tries up to 40 more changes for about a minute and returns the total so far; it starts again when the accepted tests change. The latest result also appears as `cobol_mutation` in the Report (added 23 Dec) |
| POST | /api/modules/{id}/parity/smallest | SmallestInput: `{test_id, records_before, records, runs, finished, inputs: {file: [{field: value}]}, absent: [files that were not there], near: {file, record, field, differs, matches} or null, diff, note}`. Body as parity. The first differing test made as small as about 45 seconds allow, with GnuCOBOL re-run on each smaller input; `finished` is false when time ran out. Blank and zero fields are left out of `inputs`. 400 when nothing differs (added 23 Dec) |
| POST | /api/modules/{id}/parity/fresh | `{tests_run, tests_passed, seed, diffs, smallest: SmallestInput or null, note}`. Body as parity. Up to 40 random inputs made from the accepted tests and the sample data, run on GnuCOBOL and on the translation (added 24 Dec) |
| POST | /api/modules/{id}/lost-digits | `{module, watched, tests, lost: [{line, code, fields, tests: [test ids]}]}`: the statements whose result was too big for the field on an accepted test. The latest result also appears as `lost_digits` in the Report (added 24 Dec) |
| POST | /api/modules/{id}/drift | `{module, tests, settings: [{name, what, flag, tests: [test ids], example: Diff or null, problem: str or null}], note}`: the accepted tests on the original compiled with one compiler setting changed at a time (signs, unset bytes, dialect) (added 24 Dec) |
| GET | /api/modules/{id}/test-pack | A zip with the accepted tests, the program and a script that runs them without the app. 400 when nothing is accepted (added 24 Dec) |
| GET | /api/modules/{id}/translation | `{file, source, code_edit, mutants: [{id, line, change}]}`: the correct Python translation and every single-change mutant of it (added 22 Dec) |
| POST | /api/modules/{id}/parity/try | TryResult: `{line, change, tests_run, tests_passed, caught_by: [test ids], diffs, timed_out?, note}`. Body `{"mutant": <id>}`, or `{"line": <n>, "text": "<new line>"}` when the server sets `LG_ALLOW_CODE_EDIT=1` (otherwise 400: it would run the posted code). Runs in a separate process with a timeout; the translation file is never written (added 22 Dec) |
| GET | /api/portfolio | `{programs: [{id, name, status, reason, line_pct, arm_pct, tests, accepted, parity: {passed, run, bug_passed, bug_caught} or {error} or null, mutation: {caught, mutants} or null, translation, calls, transfers, copies}], note}`: every program at once for the portfolio screen. Coverage is the latest finished job; parity runs live on the accepted tests. `?format=pdf` downloads it as a PDF (added 22 Dec) |
| GET | /api/modules/{id}/report | Report (from eval/results.json plus the run log). `?format=html` for an HTML export, `?format=pdf` for the verification report as a PDF download (22 Dec) |
| GET | /api/modules/{id}/source | `{module, source}`: the COBOL text for the code viewer (added 8 Dec) |
| GET | /api/modules/{id}/coverage | `{tests, by_hand, line_pct, arm_pct, lines_hit, executable, arms_covered}`: what every test that is not rejected reaches together, those written by hand (`by_hand`) included. The percentages are null before the first test (added 28 Dec) |
| GET | /api/modules/{id}/trace | Trace. `?translation=correct\|bug&language=python`. Which COBOL lines each part of the translation, each test and each wrong value comes from. Read-only; no model is asked (added 28 Dec) |
| POST | /api/chat | ChatReply. Body: `{"module", "question", "screen"?, "translation"?, "language"?, "history"?: [{"role": "user" or "copilot", "text"}]}`. A question of up to 1,000 characters about the program on screen. 503 `gemini_unavailable` with the true reason (missing key, quota, overload) when no model answers and the question is not one of the usual four, which are then answered from the parser and the runs (added 28 Dec) |
| POST | /api/cobolbot | BotReply: `{answer, links: [{label, to}], chips: [string], source: "model" or "facts", model, problem}`. Body: `{"question", "history"?: [{"role": "user" or "cobolbot", "text"}]}`. A question of up to 500 characters about the website, from the Home screen; the last 6 turns are used. `links` are screens of the web app, `chips` are questions to offer next. A chip's question is answered from checked facts without a model. When no model answers, `source` is `facts` and `problem` gives the true reason (missing key, quota, overload, replay mode); it is not an error (added 28 Dec) |
| POST | /api/settings | Health. Body: `{"replay_mode": true}`; the About panel's replay toggle (added 8 Dec). Refused unless the server runs with `LG_DEBUG=1` (23 Dec) |

Every endpoint under `/api/modules/{id}/...` except `/source` returns 400 `invalid_input` or `compile_error` ("cannot run here: <reason>") when the module is not `ready`, and 404 `not_found` when the id is unknown.

## Error format
Every error response: `{"error": "<code>", "message": "<plain English>"}`.
Codes: `invalid_input`, `compile_error`, `gemini_unavailable`, `replay_miss`, `not_found`.

## Shapes

### Analysis
```json
{
  "module": "CBACT04C",
  "paragraphs": [
    {"name": "1200-GET-INTEREST-RATE", "start": 415, "end": 440,
     "purpose": "Reads the interest rate for the account's group", "verified": true}
  ],
  "branches": [
    {"id": "B07", "kind": "IF", "line": 436, "condition": "DISCGRP-STATUS = '23'",
     "arms": [
       {"id": "B07.then", "start": 437, "end": 438,
        "rule": "If the account's group has no rate, use the DEFAULT group's rate", "verified": true},
       {"id": "B07.else", "start": null, "end": null, "rule": "", "verified": true}
     ]}
  ],
  "files": [
    {"key": "DISCGRP", "copybook": "CVTRA02Y", "org": "INDEXED", "mode": "INPUT",
     "purpose": "Interest rate per account group, transaction type and category"}
  ]
}
```
An arm with `start: null` has no statements of its own (an IF without ELSE). Count it as
covered when its IF line ran and the THEN arm did not, for that test.
An arm the parser can prove unreachable also has `dead: "<why>"` (23 Dec). It still counts in `arm_pct`, but no test
is asked for it; when only such arms are left the job's `stop_reason` is `only_dead_code_left`.
`arm_pct` is `null` for a program without branches (23 Dec).

### TestCase
```json
{
  "id": "T012",
  "module": "CBACT04C",
  "round": 2,
  "target_arm": "B07.then",
  "rationale": "Group ID not in DISCGRP, so the DEFAULT rate is used",
  "inputs": {
    "TCATBALF": [{"TRANCAT-ACCT-ID": 1, "TRANCAT-TYPE-CD": "01", "TRANCAT-CD": 1, "TRAN-CAT-BAL": 1000.40}],
    "ACCTFILE": [{"ACCT-ID": 1, "ACCT-ACTIVE-STATUS": "Y", "ACCT-GROUP-ID": "NOSUCHGRP"}],
    "XREFFILE": [{"XREF-CARD-NUM": "0000000000000001", "XREF-CUST-ID": 1, "XREF-ACCT-ID": 1}]
  },
  "status": "verified",
  "decision": "pending",
  "provenance": {"model": "<model id>", "prompt_sha256": "<hash>", "created_at": "<iso time>"}
}
```
`status` is `verified` when the run hit `target_arm`, otherwise `unverified`.
`decision` is `pending`, `accepted` or `rejected`. A file missing from `inputs` uses the sample file.
A file given as the string `"missing"` (for example `{"XREFFILE": "missing"}`) is not there when the program
runs, so its OPEN fails; `TRANSACT` can be `"missing"` too. LegacyGuard writes one such test per file before the
Gemini rounds, with `provenance.source` `fault-injection` (added 22 Dec).
`"IO_FAULT": "<SELECT name> <OPERATION> <status>[ #n]"` (for example `"ACCTFILE REWRITE 30"`) makes that file operation
fail with that status, the nth time it runs (added 23 Dec). A Python translation has no such file layer, so parity
leaves these tests out.

### RunResult
`outputs` has one key per file the program writes (CBACT04C: `TRANSACT` and `ACCTFILE`). Since 22 Dec other programs return their own output files, decoded with each file's record layout. `inputs` in a TestCase likewise uses the program's own input file names.
```json
{
  "test_id": "T012",
  "run_id": "R0057",
  "rc": 0,
  "duration_ms": 180,
  "outputs": {
    "TRANSACT": [{"TRAN-ID": "2022071800000001", "TRAN-AMT": 12.50,
                  "TRAN-ORIG-TS": "<masked>", "TRAN-PROC-TS": "<masked>"}],
    "ACCTFILE": [{"ACCT-ID": 1, "ACCT-CURR-BAL": 12.50}]
  },
  "lines_hit": [415, 416, 418, 419, 436, 437, 438],
  "arms_hit": ["B07.then"],
  "stdout": "...",
  "error": null
}
```

### ParityReport
```json
{
  "translation": "bug",
  "tests_run": 14, "tests_passed": 13,
  "diffs": [
    {"test_id": "T012", "file": "TRANSACT", "record": 0, "field": "TRAN-AMT",
     "expected": "12.50", "actual": "12.51"}
  ],
  "note": "Evidence within the tested inputs. Inputs outside them were not checked."
}
```
`not_compared` (23 Dec) is the number of accepted tests left out because they make a file operation fail.
A FixSuggestion also has `attempts` (23 Dec): 1, or 2 when the first patch did not pass and the model was shown why.

### Trace
```json
{
  "module": "CBACT04C", "program_id": "CBACT04C", "source": "...",
  "sections": [{"name": "INPUT-OUTPUT", "start": 26, "end": 59}],
  "paragraphs": [{"name": "1300-COMPUTE-INTEREST", "start": 462, "end": 470}],
  "copies": [{"name": "CVTRA01Y", "line": 97, "found": true}],
  "fields": [{"name": "WS-MONTHLY-INT", "level": 5, "line": 168, "copybook": null, "pic": "S9(09)V99", "groups": ["WS-MISC-VARS"]}],
  "coverage": {"tests": 25, "by_hand": 1, "line_pct": 99.7, "arm_pct": 96.7},
  "line_status": {"464": "covered", "220": "uncovered", "189": "partial"},
  "dead": [{"start": 220, "end": 220, "why": "..."}],
  "tests": [{"id": "T011", "target_arm": "B23.then", "decision": "accepted", "status": "verified", "by_hand": false, "lines_hit": [464], "arms_hit": ["B23.then"]}],
  "translation": {"translation": "bug", "language": "python", "file": "translations/cbact04c_bug.py", "source": "...",
    "mappings": [{"cobol_lines": [464, 465], "paragraph": "1300-COMPUTE-INTEREST", "python_lines": [23, 25], "covered_by_tests": ["T011"]}]},
  "parity": {"tests_run": 13, "tests_passed": 10},
  "failing": [{"test_id": "T011", "file": "TRANSACT", "record": 0, "field": "TRAN-AMT", "expected": "12.50", "actual": "12.51", "count": 1,
    "cobol_lines": [464, 465], "paragraph": "1300-COMPUTE-INTEREST", "python_lines": [23, 25], "hint": "The COBOL statement has no ROUNDED...",
    "steps": [{"cobol_lines": [490, 490], "paragraph": "1300-B-WRITE-TX", "code": "MOVE WS-MONTHLY-INT TO TRAN-AMT"}]}],
  "note": "Evidence within the tested inputs. ..."
}
```
`line_status` has the lines GnuCOBOL can run; `partial` is a decision that ran, with an outcome no test took. `dead` lists lines no input can
reach. `mappings` come from the `# TRACE: COBOL L464-L465 (1300-COMPUTE-INTEREST)` comments in the translation, each checked against the
parser. `failing` has each different field of a test once (`count` times), with the statements behind it, read backwards from the field
through the statements that test ran; `cobol_lines` is where to look first, null when nothing can be said. `translation` is null for a
program without one, `parity` before a test is accepted.

### ChatReply
```json
{"answer": "It cuts off ... [Lines 464-465, 1300-COMPUTE-INTEREST].", "model": "gemini-3.5-flash", "source": "model", "problem": null,
 "citations": [{"text": "[Lines 464-465, 1300-COMPUTE-INTEREST]", "start": 464, "end": 465, "paragraph": "1300-COMPUTE-INTEREST", "ok": true, "problem": null}]}
```
Every cited range is checked against the parser: `ok` is false, and `problem` says why, when the lines or the paragraph do not fit.
`source` is `facts` when no model answered; `problem` then gives the reason.

### Report
```json
{
  "rows": [
    {"source": "sample_data", "line_pct": "<measured>", "arm_pct": "<measured>", "wrong_expected": null,
     "gemini_calls": 0, "tokens_in": 0, "tokens_out": 0, "seconds": "<measured>", "cost_usd": 0},
    {"source": "baseline", "...": "..."},
    {"source": "legacyguard", "...": "..."}
  ],
  "runs": [{"run_id": "R0057", "source": "legacyguard", "ok": true, "error": null}],
  "assumptions": ["Batch programs only", "ASCII sample data", "Timestamps masked",
                  "GnuCOBOL is not the mainframe runtime"]
}
```
