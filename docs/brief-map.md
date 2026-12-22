# Brief map: required features and the evidence for each

Checked on 11 Dec 2026, on the live demo (https://legacyguard-cbc7.onrender.com, commit `b60cdae`) and
with the test suite run on GnuCOBOL 3.1.2 in WSL Ubuntu 24.04.

| Brief asks for | Where it is | Endpoint | Test | Checked live |
| --- | --- | --- | --- | --- |
| A working workflow on one real legacy module | Home: pick CBACT04C, load it, then Analysis, Generate, Review, Parity, Report | `POST /api/modules` | `tests/test_api.py::test_full_flow` | Yes: load returned `{"module_id":"CBACT04C","status":"ready"}` |
| Meaningful Gemini use | Analysis (rules per arm), Generate (test inputs, repair rounds), Parity (suggested fix). About lists each use and its model | `/analyze`, `/generate`, `/parity/suggest-fix` | `tests/test_analyze.py`, `tests/test_loop.py`, `tests/test_suggest_fix.py` | Yes: analysis returned 22 paragraphs and 46 branches from `gemini-3.5-flash`; a generate job ran 2 rounds |
| Executable checks | Every test runs on GnuCOBOL; Parity re-runs the accepted inputs on the Python translation | `/generate`, `/parity` | `tests/test_run.py`, `tests/test_parity.py` | Yes: `/api/health` reports `cobc (GnuCOBOL) 3.1.2.0`; the job ran 16 tests on it |
| Source-line traceability | Analysis rows jump to lines in the code viewer. Line numbers come from the parser, and Gemini's line claims are checked | `/analyze`, `/source` | `tests/test_branches.py` | Yes |
| User review of each change | Review: accept, reject or edit and re-run each test. Unverified and Sensitive badges | `PATCH /api/tests/{id}`, `POST /api/modules/{id}/tests` | `tests/test_api.py::test_add_test_rejects_bad_input` | Screens checked; no decision was submitted on the live site |

## Optional ideas

| Idea | Status |
| --- | --- |
| Reviewer-friendly evidence | Per-paragraph Risk column on Analysis (Low or Review), Verified and Sensitive badges on Review |
| Attempt history and field diffs | Rounds table on Generate; field diffs on Parity (`12.50` expected, `12.51` found) |
| Verification and repair loop | `engine/loop.py`, up to 4 rounds. Ran on the live site: job `J0001`, 2 rounds, stopped on plateau |
| Deployable service | Render (live) and local Docker (`docker compose up`). Cloud Run is a written guide only, not deployed |
| Typical workflow | The seven steps, linked to their screens, under "The full workflow, step by step" on Home |

## Gap found during this check, since closed

On the live run, all 16 generated tests ended with return code 16. Gemini supplied ACCTFILE records for
new accounts but no matching XREFFILE records, so CBACT04C abended with `ACCOUNT NOT FOUND` /
`ERROR READING XREF FILE`. Line coverage stopped at 30.5% and arm coverage at 25.0%. The generation prompt
needed to require an XREFFILE record for every new account.

No longer the case: in the evaluation of 22 Dec 2026 (`eval/results.md`), CBACT04C reached 99.7% of lines and 98.9% of arms.
