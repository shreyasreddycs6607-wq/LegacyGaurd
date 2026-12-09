# Team prompts: take LegacyGuard from 1 COBOL program to all 12 CardDemo batch programs

Repo: https://github.com/shreyasreddycs6607-wq/LegacyGaurd (branch `main`)
Live demo: https://legacyguard-cbc7.onrender.com

The 12 CardDemo batch programs (Apache-2.0, https://github.com/aws-samples/aws-mainframe-modernization-carddemo, folder `app/cbl`, copybooks in `app/cpy`, sample data in `app/data/ASCII`):
CBACT01C, CBACT02C, CBACT03C, CBACT04C (done), CBCUS01C, CBTRN01C, CBTRN02C, CBTRN03C, CBSTM03A, CBSTM03B, CBEXPORT, CBIMPORT.
So 11 programs remain. None use EXEC CICS or EXEC SQL; if one does, mark it "unsupported" with the reason instead of faking it.

How to use: each person pastes the SHARED PREAMBLE first, then one numbered prompt, into Claude Code (or any coding agent) opened in a fresh clone of the repo. Do prompt 1 first; prompts 2 to 4 can start at the same time; 5 to 7 need 1 and 2 merged; 8 to 10 need 5 to 7.

---

## SHARED PREAMBLE (paste before every prompt)

You are working on LegacyGuard, in the GitHub repo https://github.com/shreyasreddycs6607-wq/LegacyGaurd. Clone it, read CLAUDE.md, README.md and docs/contracts.md first. The product builds a verified test suite around a legacy COBOL batch program: Gemini proposes test INPUTS, the original program run on GnuCOBOL produces the EXPECTED OUTPUTS, and a Python translation is checked against them.

Rules you must follow:
- Work on your own branch named as given in your prompt. Commit small and often. When your work passes its tests, push the branch to the repo (`git push -u origin <branch>`). Never push to `main` directly and never force-push. Everything you build must end up pushed to this repo.
- Never commit `.env`, API keys, the SQLite database, `build/` or `cache/`. Never print or log a key.
- Call Gemini only through `engine/gemini_client.py`. Send only open-source CardDemo code, never confidential code.
- Line numbers, paragraphs and branches come from the parser (`runner/branches.py`), never from Gemini.
- Never write "guaranteed" or "equivalent" in UI copy or docs. Say "evidence within the tested inputs".
- Endpoints and JSON shapes in docs/contracts.md are fixed. If you must change one, stop and list the change in your final message instead of making it silently.
- Every new function gets a pytest test. Run `pytest` before saying you are done and report which tests need `cobc` (GnuCOBOL 3.1.2 under WSL or Linux) and could not run.
- Only edit the folders your prompt names.
- Finish by printing: what you built, the branch name, test results, and anything you could not verify.

---

## Prompt 1: Generate the harness for any program (branch `feat/harness-generator`)
Folders: `runner/`. Today `runner/harness/RUNINT.cob`, `LOADIDX.cob` and `UNLOADACCT.cob` are hand-written for CBACT04C, and `runner/paths.py` has a hand-written file-to-copybook table. Write `runner/gen_harness.py` that, given any CardDemo batch `.cbl` file, reads SELECT ... ASSIGN / ORGANIZATION / ACCESS / RECORD KEY / ALTERNATE KEY from FILE-CONTROL and the FD copybooks, and generates: (a) a driver that calls the program (handle `PROCEDURE DIVISION USING` PARM and no-PARM programs), (b) loaders that turn line-sequential text into the right GnuCOBOL file organisation (indexed, sequential, relative), (c) an unloader for every output file, and (d) the file-to-copybook map. Keep CBACT04C working exactly as before: its existing tests must still pass. Add tests that generate harnesses for all 12 programs and compile each with `cobc -m -std=ibm -fsign=EBCDIC`; report which programs fail to compile and why.

## Prompt 2: Packed decimals and richer copybooks (branch `feat/codec-comp3`)
Folders: `runner/copybook.py`, `runner/codec.py`, `tests/`. The codec handles DISPLAY fields with EBCDIC overpunch. Scan the copybooks and programs of all 12 CardDemo batch programs for USAGE clauses and layouts the codec does not handle: COMP-3 (packed decimal), COMP/BINARY, REDEFINES, OCCURS, nested groups, 88-levels, signed SEPARATE. Implement each one that appears, with round-trip tests (encode then decode returns the same values, and the byte layout matches a hand-computed example). Write a table in `docs/codec-support.md` of every clause found, which programs use it, and whether it is now supported.

## Prompt 3: Many modules in the API (branch `feat/multi-module-api`)
Folders: `api/`, `engine/`, `runner/paths.py`, `tests/`, `docs/contracts.md`. The API accepts only `CBACT04C` (`MODULES = {"CBACT04C"}`) and rejects other uploads. Make modules data-driven: a module registry (name, source path, copybook folder, file map, PARM spec) stored in the database, populated from the bundled CardDemo programs and from a user upload of a `.cbl` plus its copybooks. Every existing endpoint must work for any registered module, and unsupported programs (CICS, SQL, or ones that fail to compile) must return the existing `invalid_input` or `compile_error` error with a plain-English reason. Add `GET /api/modules` (list with status: ready, unsupported, failed) and record it in docs/contracts.md. CBACT04C behaviour and tests must not change. Use the harness generator from prompt 1 behind a small interface so you can start before it lands.

## Prompt 4: Module picker in the web app (branch `feat/web-module-picker`)
Folders: `web/` only. Read `web/src/api.ts`, `store.tsx`, `App.tsx` and the screens. The web app is fixed to CBACT04C. Add a module picker on Home (a list of modules with their status from `GET /api/modules`) and make all screens and the status bar follow the chosen module, keeping state per module so switching does not lose accepted tests. Keep the current bold, simple look and the colour rules (green pass, red fail, amber unverified). Add fixture data for three modules so the app can be demoed with `VITE_USE_FIXTURES=1`. Run `npm run build` and fix every type error.

## Prompt 5: The account and card readers (branch `feat/programs-cbact`)
Folders: `samples/`, `translations/`, `tests/`. Depends on prompts 1 and 2. Bring CBACT01C, CBACT02C and CBACT03C into the system: fetch each program, its copybooks and sample data from CardDemo, get it compiling and running on GnuCOBOL through the generated harness, and capture which branch arms the sample data reaches. Report each program's line % and arm % from the existing coverage tool, and the uncovered arms. Do not hand-write expected outputs: they come from running the COBOL.

## Prompt 6: The customer and transaction programs (branch `feat/programs-cbtrn`)
Folders: `samples/`, `translations/`, `tests/`. Depends on prompts 1 and 2. Same job as prompt 5 for CBCUS01C, CBTRN01C, CBTRN02C and CBTRN03C. CBTRN02C and CBTRN03C post and report transactions across several files and may write reject files: make sure every output file is unloaded and compared. Note any date, timestamp or counter fields that vary between runs and add them to the masked fields list, with a comment saying why.

## Prompt 7: The hard four (branch `feat/programs-statement-export`)
Folders: `samples/`, `translations/`, `tests/`. Depends on prompts 1 and 2. Same job for CBSTM03A, CBSTM03B, CBEXPORT and CBIMPORT. CBSTM03A calls CBSTM03B and uses tables and report output; CBEXPORT and CBIMPORT use multi-record-type files and possibly REDEFINES. Handle CALL between programs in the harness (compile both, set `COB_LIBRARY_PATH`). If a program cannot run on GnuCOBOL, write down exactly which statement blocks it and mark it unsupported rather than guessing.

## Prompt 8: Python translations and planted bugs (branch `feat/translations`)
Folders: `translations/`, `runner/parity.py`, `tests/`. Depends on prompts 5 to 7. For each program that runs, write a correct Python translation that reproduces the COBOL exactly (use `Decimal` and truncation where COMPUTE has no ROUNDED), plus a second copy with exactly one planted bug that still runs (rounding instead of truncation, off-by-one on a boundary, wrong sign handling, swapped branch). Make `TRANSLATIONS` in `runner/parity.py` data-driven per module. A test must show the correct translation passes every accepted test and the bug build is caught.

## Prompt 9: Evaluation across all programs (branch `feat/eval-all`)
Folders: `eval.py`, `eval/`, `engine/baseline.py`, `tests/`. Depends on prompts 5 to 7. Extend `eval.py` to run, for every supported module: the shipped sample data, the one-shot Gemini baseline, and the LegacyGuard loop, with repeated runs. Report line %, arm %, wrong expected outputs, planted bugs caught, Gemini calls, tokens, seconds and cost per module, and list every run including failures, in `eval/results.json` and `eval/results.md`. It must be reproducible with one command and must keep working when Gemini returns 429 (use the existing replay cache).

## Prompt 10: Deploy, docs and CI (branch `feat/deploy-docs`)
Folders: `Dockerfile`, `render.yaml`, `README.md`, `docs/`, `.github/`. Keep the Render deploy working (https://legacyguard-cbc7.onrender.com): the Docker image must bundle all supported programs and GnuCOBOL 3.1.2. Add a GitHub Actions workflow that runs `pytest` with `gnucobol3` installed and builds the web app. Update README.md and docs/pilot.md with the real list of supported and unsupported programs and why, the real measured results from `eval/results.md`, and how to add a new program. Do not claim anything that was not measured.
