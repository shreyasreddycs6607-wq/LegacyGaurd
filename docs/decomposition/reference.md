# Service grouping reference — hand-made

**Purpose:** a human-labelled "ground truth" against which the two automated
grouping rules (Rule W and Rule C) are scored by precision and recall.

**Source:** CardDemo documentation, program headers, and the ATTRIBUTION.md
file for the GNUCobol-Samples programs.  No Gemini input.

**Scope:** the three COBOL programs currently in `samples/`:

| Program   | Source                                 | Domain            |
|-----------|----------------------------------------|-------------------|
| CBACT04C  | AWS CardDemo, Apache-2.0               | Account / Interest |
| CHECKSRC  | GNUCobol-Samples (Dovey), GPL-3.0      | Tool / Utility     |
| LISTING   | GNUCobol-Samples (Dovey), GPL-3.0      | Tool / Utility     |

---

## Reference groups

### Group 1 — Account / Interest service

**Members:** `CBACT04C`

**Reason:** CBACT04C is a CardDemo batch interest-calculation program.  It
reads transaction-category balances (TCATBALF), account master records
(ACCTFILE), card cross-references (XREFFILE), and discount-group interest
rates (DISCGRP); it writes new transaction records (TRANSACT) and rewrites
updated account balances (ACCTFILE).  All five files are CardDemo production
data files with no overlap with the GNUCobol-Samples programs.  CBACT04C
calls only `CEE3ABD` (an IBM abend stub with no equivalent in the other
programs).  It is therefore isolated in its own service.

### Group 2 — Cross-reference tool service

**Members:** `CHECKSRC`, `LISTING`

**Reason:**

- Both are utility programs from the same upstream repository (GNUCobol-Samples
  by John Dovey, GPL-3.0) and address the same functional problem: generating a
  cross-reference listing of a GnuCOBOL source file.
- CHECKSRC is a subprogram (PROCEDURE DIVISION USING) called by LISTING to
  scan individual source lines for `LINKAGE SECTION` and `IDENTIFICATION
  DIVISION` markers.  LISTING calls CHECKSRC directly by name (static CALL).
- Neither program accesses any CardDemo production file (ACCTFILE, TRANSACT,
  DISCGRP, etc.).
- Their shared tool domain and direct call dependency justify placing them in
  one service.

**Caveat on static analysis:** The CALL in LISTING uses a GnuCOBOL-specific
pattern (`CALL 'CBL_CHECK_FILE_EXIST'`) in addition to its call to CHECKSRC.
The static extractor in `engine/decompose.py` finds only quoted-literal CALL
targets; dynamic CALL statements would require runtime analysis.  The
CHECKSRC–LISTING call relationship is confirmed from the source text directly.

---

## Why each automated rule misses this grouping

### Rule W (shared writer)

CHECKSRC has no file I/O at all.  LISTING writes to `L-LISTING-FN-TXT`
(the listing output file).  Because CHECKSRC writes nothing, Rule W cannot
place CHECKSRC and LISTING together.  Rule W produces three singletons:
`[[CBACT04C], [CHECKSRC], [LISTING]]`.

**False negative:** the CHECKSRC–LISTING pair (FN = 1, recall = 0.0).

### Rule C (call link)

LISTING calls CHECKSRC.  However, `engine/decompose.py`'s static extractor
searches for `CALL 'name'` literals (single-quoted).  The LISTING source uses
the GnuCOBOL-specific intrinsic `CALL 'CBL_CHECK_FILE_EXIST'` and calls
CHECKSRC through a data-name reference, not a literal.  Because the call
appears as a data-name CALL rather than a literal, the static extractor does
not find it; both programs are assigned no callees, and Rule C also yields
three singletons.

**False negative:** the CHECKSRC–LISTING pair (FN = 1, recall = 0.0).

### Consequence for scoring

With three programs and only one reference pair (CHECKSRC–LISTING), both
rules produce precision = 1.0 (they make no wrong co-groupings) and
recall = 0.0 (they miss the one true pair).  F1 = 0.0 for both.

Rule C is kept by tie-break because it encodes an architectural signal (direct
call dependencies) rather than data ownership alone.  As the program inventory
grows, Rule C will distinguish more programs correctly.

---

## Implications for a real portfolio

In a production CardDemo portfolio (12 batch programs), the shared-writer and
call-link rules would both fire meaningfully.  For example:

- CBACT02C (statement generation) and CBACT04C (interest calculation) both
  write TRANSACT → Rule W puts them together.
- CBACT03C (interest posting) calls CBACT04C → Rule C puts them together.

Both rules should be run and their groupings intersected (a program pair must
satisfy at least one rule to share a service) or the stricter rule (requires
both) can be used depending on desired service granularity.
