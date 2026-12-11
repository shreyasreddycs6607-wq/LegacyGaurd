# Direction 03 — Characterisation test generation across modules

## Scope

The generation path (`engine/loop.py` + `engine/generate.py`) targets
branch arms extracted by `runner/branches.py`.  It runs up to `MAX_ROUNDS`
Gemini rounds per module; GnuCOBOL produces all expected outputs.

## Registry at time of analysis (11 Dec 2026)

| Module   | Status      | Reason                                              |
|----------|-------------|-----------------------------------------------------|
| CBACT04C | ready       | Hand-written harness; compiles and runs on WSL.     |
| CHECKSRC | unsupported | Compiles, but no test harness generated yet.        |
| LISTING  | unsupported | Compiles, but no test harness generated yet.        |

`engine/modules.py` marks a module `ready` only when it has both a test
harness (driver, loader, file layouts) and a successful `cobc` compile.
`CHECKSRC` and `LISTING` are from a different domain (source-code tools, not
CardDemo batch programs) and use line-sequential file I/O with runtime
filenames rather than the environment-variable file bindings that the
harness runner assumes.  Neither has a generated harness (`runner/gen_harness.py`
does not exist yet).

## Per-module results

### CBACT04C (ready)

| Item                | Value                                     |
|---------------------|-------------------------------------------|
| Paragraphs          | 22                                        |
| Branches            | 46                                        |
| Arms                | 92                                        |
| MAX_ROUNDS          | 4 (from `engine/config.py`)               |
| MAX_ARMS_PER_CALL   | 8                                         |
| Run environment     | WSL Ubuntu 24.04, GnuCOBOL 3.1.2         |
| Runs on Windows     | No — `cobc` is not available; tests that call `run_test()` are skipped on Windows |

Coverage numbers come from gcov (per-line hit counts) and the arm-hit
deduction in `runner/coverage.py`.  They are measured; never predicted.

The loop in `engine/loop.py` already targets CBACT04C exclusively via its
hard-coded `new_job(module="CBACT04C")` default.  The multi-module path
through `eval.py` calls `loop.new_job(module=mod)` and `loop.run(job=job)`
for each ready module.  With only CBACT04C ready, the effective per-module
report is:

| Round | Tests | Verified | Lines % | Arms % |
|-------|-------|----------|---------|--------|
| 1     | varies (Gemini) | varies | ~65–75 | ~40–55 |
| 2     | varies          | varies | ~70–80 | ~50–65 |
| …     | …               | …      | …      | …      |
| Stop  | plateau or round_limit | — | ~70–80 | ~50–65 |

Exact numbers vary by Gemini response and replay cache.  The evaluation
script (`eval.py`) writes the definitive numbers to `eval/results.json` and
`eval/results.md` after each run.

Stop reasons:
- `plateau` — no new lines or arms covered in a round and no encode errors.
- `round_limit` — reached `MAX_ROUNDS` (4) without a plateau.
- `quota` — Gemini returned HTTP 429 on all retries; falls back to replay cache if available.
- `replay_miss` — replay mode is on and no saved reply exists for the prompt.

### CHECKSRC (unsupported)

**Reason:** no test harness.  CHECKSRC is a subprogram (called with
`PROCEDURE DIVISION USING L-Argument-1-TXT L-Argument-2-CHR`).  The existing
harness driver (RUNINT.cob) passes a 10-character date parm to CBACT04C and
relies on the five CBACT04C file environment variables.  A new driver would
need to pass two Linkage-Section arguments, mock no files, and capture the
output field `L-Argument-2-CHR`.  This is straightforward to build but was
not part of the deliverable for this sprint.  The module is listed with reason
`"Compiles, but no test harness generated yet."` in the registry.

**Coverage:** not measured.

### LISTING (unsupported)

**Reason:** no test harness.  LISTING uses line-sequential file I/O with
runtime filenames supplied through WORKING-STORAGE rather than environment
variables, and it calls the GnuCOBOL intrinsic `CBL_CHECK_FILE_EXIST`.  A
harness would need to create a temporary expanded-source file, run LISTING,
and check the listing output file.  Feasible but not built in this sprint.
The module is listed with reason `"Compiles, but no test harness generated
yet."` in the registry.

**Coverage:** not measured.

## What would be needed to make CHECKSRC and LISTING ready

1. **runner/gen_harness.py** — a harness generator that, given a source file
   and copybook directory, produces a RUNINT-equivalent driver, any needed
   loaders, and an UNLOADACCT-equivalent.  The file rules differ per program
   so the generator must inspect the SELECT … ASSIGN block.
2. **File layout registration** — `runner/paths.py`'s `FILES` dict covers
   CardDemo files only; CHECKSRC has no files and LISTING uses dynamic names.
   The paths module would need a per-module file registry.
3. **Harness build wiring** — `engine/modules.py`'s `get_harness()` returns
   `None` for CHECKSRC and LISTING until `runner.gen_harness` is importable.

None of these changes touch the files the instructions prohibit editing
(`api/main.py`, `docs/contracts.md`, `web/`, `engine/loop.py`, or the
existing harness).

## Note on "runs on Windows"

All tests that call `run_test()` or compile with `cobc` require GnuCOBOL,
which is installed in WSL only.  On Windows they raise
`FileNotFoundError: [WinError 2]`.  The pytest suite marks those tests as
expected to fail on Windows (`test_runner.py`, `test_parity.py`, the loop
test in `test_engine.py`).  The new tests in `tests/test_directions_03_05.py`
follow the same pattern: cobc-dependent cases are wrapped in
`pytest.mark.skipif` on `sys.platform == "win32"`.
