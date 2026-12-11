# Direction 05 — Service decomposition analysis

## Programs analysed

Three COBOL programs are in `samples/`.  All are treated as one monolith for
the purpose of this analysis (per AGENTS.md).

| Program  | Source                            | Lines | Domain                  |
|----------|-----------------------------------|-------|-------------------------|
| CBACT04C | AWS CardDemo, Apache-2.0          |  552  | Account / Interest calc |
| CHECKSRC | GNUCobol-Samples (Dovey), GPL-3.0 |   75  | Source-code tool        |
| LISTING  | GNUCobol-Samples (Dovey), GPL-3.0 | 2172  | Source-code tool        |

Extraction is entirely static (regex over stripped code lines).  No Gemini
call is made.  Source: `engine/decompose.py`.

---

## Call graph

| Caller   | Calls (static literals)     | Notes                                                |
|----------|-----------------------------|------------------------------------------------------|
| CBACT04C | CEE3ABD                     | IBM abend stub; compiled separately as `CEE3ABD.so`. Not a CardDemo batch program. |
| CHECKSRC | _(none)_                    | Subprogram; called by LISTING.                       |
| LISTING  | CBL_CHECK_FILE_EXIST        | GnuCOBOL intrinsic (file-existence check). LISTING also calls CHECKSRC, but via a data-name CALL (`CALL WS-…`) which the static extractor cannot resolve. |

**Missing edge:** LISTING → CHECKSRC is a data-name CALL.  The static
extractor finds only quoted-literal targets.  Runtime analysis or a
second-pass name-resolution step would be needed to recover this edge.

---

## File access matrix

| Program  | TCATBALF | XREFFILE | DISCGRP | ACCTFILE | TRANSACT | Other files                   |
|----------|----------|----------|---------|----------|----------|-------------------------------|
| CBACT04C | R        | R        | R       | RW       | W        | —                             |
| CHECKSRC | —        | —        | —       | —        | —        | No file I/O                   |
| LISTING  | —        | —        | —       | —        | —        | WS-EXPANDED-SRC-FN-TXT (R), L-LISTING-FN-TXT (W), L-SRC-FN-TXT (R), DISK (sort work) |

**Mode key:** R = reads only (OPEN INPUT), W = writes only (OPEN OUTPUT),
RW = reads and writes (OPEN I-O).

LISTING's file keys are WORKING-STORAGE variables (runtime filenames), not
environment-variable assignments like CBACT04C's.  They do not overlap with
any CardDemo file.

---

## Copybooks

| Program  | Copybooks                                       |
|----------|-------------------------------------------------|
| CBACT04C | CVACT01Y, CVACT03Y, CVTRA01Y, CVTRA02Y, CVTRA05Y |
| CHECKSRC | _(none)_                                        |
| LISTING  | _(none)_                                        |

No two programs share a copybook, so shared-copybook is not a useful
grouping signal for this corpus.

---

## Proposed service groupings

### Rule W — shared writer

Programs that write (OPEN OUTPUT or OPEN I-O) the same file belong together.

| File key  | Writers              |
|-----------|----------------------|
| ACCTFILE  | CBACT04C             |
| TRANSACT  | CBACT04C             |
| L-LISTING | LISTING              |
| DISK      | LISTING (sort work)  |

No two programs write the same file.  Rule W yields three singletons:

```
[[CBACT04C], [CHECKSRC], [LISTING]]
```

### Rule C — call link

Programs that call each other (direct call, either direction) belong together.

The static extractor finds no call from CBACT04C to CHECKSRC or LISTING, and
no call from LISTING to CBACT04C.  The LISTING → CHECKSRC edge is missed
because it uses a data-name CALL.  Rule C also yields three singletons:

```
[[CBACT04C], [CHECKSRC], [LISTING]]
```

---

## Reference grouping (hand-made)

See `docs/decomposition/reference.md` for the full rationale.

```
Group 1: [CBACT04C]           — Account / Interest service
Group 2: [CHECKSRC, LISTING]  — Cross-reference tool service
```

CHECKSRC and LISTING belong together because LISTING calls CHECKSRC (confirmed
by reading the source), they come from the same upstream repository, they
address the same functional problem (source-file cross-referencing), and they
share no CardDemo production files.

---

## Precision and recall

| Rule              | Precision | Recall | F1    | TP | FP | FN |
|-------------------|-----------|--------|-------|----|----|----|
| W (shared writer) | 1.000     | 0.000  | 0.000 |  0 |  0 |  1 |
| C (call link)     | 1.000     | 0.000  | 0.000 |  0 |  0 |  1 |

**Interpretation:**

- One reference pair exists: {CHECKSRC, LISTING}.
- Both rules produce zero same-service pairs, so neither groups CHECKSRC with
  LISTING.  Precision is 1.0 (no wrong co-groupings); recall is 0.0 (the one
  true pair is missed by both).  F1 is 0.0 for both.
- The root cause is the same for both rules: LISTING calls CHECKSRC via a
  data-name rather than a quoted literal, so the static extractor misses the
  edge; and CHECKSRC has no file I/O, so the shared-writer rule has nothing
  to match on.

---

## Rule kept and why

**Kept: Rule C (call link).**

Both rules score identically on this corpus (F1 = 0.0).  Rule C is kept by
tie-break for the following reasons:

1. **Architectural signal.** Call dependencies encode the strongest coupling
   between programs: one cannot be changed independently of the other.  File
   sharing encodes a weaker, data-level coupling that can often be mediated
   by an API boundary.
2. **Scalability.** In a larger CardDemo portfolio (12 batch programs), several
   programs call each other directly (e.g. CBACT03C calls CBACT04C).  Rule C
   would group those correctly with no additional heuristic.
3. **Correctness of the false negative.** Rule C misses CHECKSRC–LISTING only
   because the static extractor does not resolve data-name CALLs.  Fixing the
   extractor (e.g. by tracking the VALUE clauses of CALL data-names) would
   recover the edge without changing the grouping rule.  Rule W has a more
   fundamental blind spot: programs that are purely readers or have no files
   at all can never be grouped by shared writer.

---

## Executable check per service

The instructions require running each proposed service's programs through
`runner/run.py` and checking that they still produce the same outputs.

**Service 1 — [CBACT04C]**

CBACT04C is the only ready module.  It is run by `runner/run.py` as part of
the existing test suite (`tests/test_runner.py`).  Expected outputs (confirmed
in AGENTS.md):

| Record | TRAN-AMT field (cols 133-143) | Decoded value |
|--------|-------------------------------|---------------|
| 1      | `0000000125{`                 | +12.50        |
| 2      | `0000000062N`                 | −6.25         |
| 3      | `0000000154C`                 | +15.43        |

These outputs are verified evidence within the tested inputs; not a guarantee
of equivalent behaviour under all inputs.

The test passes on WSL (GnuCOBOL 3.1.2).  On Windows it fails with
`FileNotFoundError` because `cobc` is not installed; this is expected and
documented in `docs/directions/03-coverage.md`.

**Service 2 — [CHECKSRC, LISTING]** (unsupported modules)

Both programs compile (`cobc -fsyntax-only` succeeds) but have no test
harness.  They cannot be run through `runner/run.py`.  The executable check
for this service is **deferred** until a harness is generated.

---

## Limitations and future work

1. **Data-name CALLs.**  Extend `extract_calls()` to track WORKING-STORAGE
   VALUE clauses so that `CALL WS-Name` where `WS-Name VALUE 'CHECKSRC'` is
   resolved correctly.
2. **More programs.**  With only three programs the scoring has statistical
   noise of ±1 pair.  Registering the other nine CardDemo batch programs
   would give a more meaningful evaluation.
3. **Shared copybook rule.**  A third rule — programs that COPY the same
   copybook — could complement Rule C.  CBACT04C uses all five CardDemo
   copybooks; none of the other two programs use any, so this rule adds nothing
   here but would be useful in a larger corpus.
4. **Transitive closure.**  The current rules apply one hop.  A service with
   A→B and B→C should include C; the union-find in `group_by_calls()` already
   handles this for direct edges but not for data-name calls.
