# Codec support: COBOL data clauses in CardDemo batch programs

Surveyed 12 batch programs: CBACT01C, CBACT02C, CBACT03C, CBACT04C, CBCUS01C,
CBTRN01C, CBTRN02C, CBTRN03C, CBSTM03A, CBSTM03B, and the two programs listed
in the task spec as CBEXPORT and CBIMPORT (not found in the upstream
aws-mainframe-modernization-carddemo repository as of December 2026; treated as
absent, not unsupported).

Survey covered every `.cbl` source and every copybook those sources reference.
Results reflect what `runner/copybook.py` and `runner/codec.py` now handle.

---

## Clause summary table

| Clause | Where found | Supported | Notes |
|---|---|---|---|
| `PIC X(n)` DISPLAY | All 12 programs / all 5 file copybooks | ✅ | Alphanumeric, space-padded |
| `PIC 9(n)` DISPLAY | All 12 programs / all 5 file copybooks | ✅ | Unsigned decimal, zero-padded |
| `PIC S9(n)` DISPLAY | All 12 programs / all 5 file copybooks | ✅ | Signed decimal, EBCDIC overpunch |
| `PIC S9(n)V9(m)` DISPLAY | All 12 programs / all 5 file copybooks | ✅ | Signed with implied decimal point |
| `PIC 9(n)V9(m)` DISPLAY | CVTRA02Y, CVTRA05Y, CVTRA06Y | ✅ | Unsigned with implied decimal point |
| `COMP-3` / packed decimal | CBACT01C (FD), CBSTM03A, CBTRN03C | ✅ | BCD nibble encoding; see below |
| `COMP` / `COMP-4` / `BINARY` | All 12 programs (working-storage), CBACT04C (LINKAGE) | ✅ | Big-endian binary; see below |
| `REDEFINES` | All 12 programs (working-storage `TWO-BYTES-ALPHA` etc.) | ✅ | Redefined block silently skipped |
| `OCCURS n TIMES` | CBACT01C (FD `ARR-ACCT-BAL`), CBSTM03A | ✅ | Expands to `NAME-1`…`NAME-n` |
| `88`-level (condition name) | All 12 programs | ✅ | Silently ignored (not a storage field) |
| Nested group items | All 12 programs / all copybooks | ✅ | Group items (no PIC) are transparent |
| `SIGN IS SEPARATE` | Not present in any of the 12 programs | ❌ | Raises `Unsupported` if encountered |
| `POINTER` | CBSTM03A (`PSAPTR POINTER`, linkage section) | ❌ | Raises `Unsupported`; not a file-I/O clause |
| `INDEX` | Not present in any of the 12 programs | ❌ | Raises `Unsupported` if encountered |
| `FLOAT` / `COMP-1` / `COMP-2` | Not present in any of the 12 programs | ❌ | Raises `Unsupported` if encountered |
| `COMP-5` (native binary) | Not present in any of the 12 programs | ❌ | Raises `Unsupported` if encountered |
| `RECORDING MODE IS V` (variable-length) | CBACT01C (`VBRC-FILE`) | ❌ | Not a fixed-width record; not supported by the codec (codec only handles fixed-width copybooks) |
| Group-level USAGE inheritance | CBSTM03A (`01 COMP-VARIABLES COMP.`) | ⚠️ | Children default to DISPLAY; child must declare its own USAGE. Only working-storage variables use this pattern, not file I/O copybooks. |

---

## Clause details

### COMP-3 (packed decimal)

**Format:** Each decimal digit occupies one nibble (4 bits), most-significant
first. The last nibble is the sign: `0xC` = positive or zero, `0xD` = negative,
`0xF` = unsigned (decoded as positive).

**Byte width:** `ceil((digit_count + 1) / 2)` where `digit_count` is the total
number of digits (integer + fractional) declared in the PIC clause.

| PIC | Digits | Bytes |
|---|---|---|
| `9(1)` | 1 | 1 |
| `9(3)` | 3 | 2 |
| `9(4)` | 4 | 3 |
| `9(9)` | 9 | 5 |
| `S9(9)V99` | 11 | 6 |
| `S9(15)` | 15 | 8 |

**Programs / locations:**
- `CBACT01C` — `OUT-ACCT-CURR-CYC-DEBIT PIC S9(10)V99 USAGE IS COMP-3` (FD output record) and `ARR-ACCT-CURR-CYC-DEBIT PIC S9(10)V99 USAGE IS COMP-3` (array FD)
- `CBSTM03A` — `01 COMP3-VARIABLES COMP-3. 05 WS-TOTAL-AMT PIC S9(9)V99` (working-storage group)
- `CBTRN03C` — `WS-LINE-COUNTER PIC 9(09) COMP-3`, `WS-PAGE-SIZE PIC 9(03) COMP-3` (working-storage)

**Note:** The five file-I/O copybooks used by CBACT04C (`CVTRA01Y`, `CVACT03Y`,
`CVTRA02Y`, `CVACT01Y`, `CVTRA05Y`) contain only DISPLAY fields. COMP-3 appears
in working-storage and in the non-standard FD records of CBACT01C, which define
output files rather than the input files handled by the existing codec.

---

### COMP / COMP-4 / BINARY (binary integer)

**Format:** Big-endian (most-significant byte first), two's-complement for signed.

**Byte width:**

| PIC digit count | Bytes |
|---|---|
| 1–4 | 2 |
| 5–9 | 4 |
| 10–18 | 8 |

**Programs / locations (all in working-storage):**
- All 12 programs — `APPL-RESULT PIC S9(9) COMP` (4 bytes)
- All 12 programs — `ABCODE PIC S9(9) BINARY`, `TIMING PIC S9(9) BINARY`
- All 12 programs — `TWO-BYTES-BINARY PIC 9(4) BINARY` (2 bytes, used with `REDEFINES`)
- `CBACT04C` LINKAGE — `PARM-LENGTH PIC S9(04) COMP` (2 bytes)
- `CBSTM03A` — `COMP-VARIABLES COMP` group: `CR-CNT`, `TR-CNT`, `CR-JMP`, `TR-JMP PIC S9(4)` (2 bytes each)
- `CBSTM03A` — `WS-M03B-KEY-LN PIC S9(4)` (2 bytes), `WS-TRCT PIC S9(4) COMP OCCURS 51 TIMES`
- `CBSTM03A` LINKAGE — `ALIGN-PSA PIC 9(16) BINARY` (8 bytes), `BUMP-TIOT PIC S9(08) BINARY` (4 bytes)

**Limitation:** COMP/BINARY fields with an implied decimal point (`V`) are not
supported by the codec (they do not appear in any CardDemo file-I/O copybook).

---

### REDEFINES

**Behaviour:** When the parser encounters `01 NAME REDEFINES OTHER-NAME.` (or any
level), it records the level number and skips the item and all its subordinates.
No new storage is allocated; the bytes belong to the original definition.

**Programs:** All 12 programs define `TWO-BYTES-ALPHA REDEFINES TWO-BYTES-BINARY`
in working-storage. `CBACT04C` and `CBTRN02C` define `FILLER REDEFINES
DB2-FORMAT-TS` in working-storage. None of the five file-I/O copybooks for
CBACT04C contain REDEFINES.

---

### OCCURS

**Behaviour:** `OCCURS n TIMES` on a field expands it to `n` copies named
`FIELDNAME-1` through `FIELDNAME-n`, each at successive offsets.

**Programs:**
- `CBACT01C` FD `ARRY-FILE` — `ARR-ACCT-BAL OCCURS 5 TIMES` with two sub-fields
  (`ARR-ACCT-CURR-BAL PIC S9(10)V99` and `ARR-ACCT-CURR-CYC-DEBIT PIC S9(10)V99 COMP-3`)
- `CBSTM03A` — `WS-CARD-TBL OCCURS 51 TIMES` with nested `WS-TRAN-TBL OCCURS 10 TIMES`

**Limitation:** Nested OCCURS (a table inside a table) is not supported. This
does not affect any of the five file-I/O copybooks.

---

### 88-level condition names

Present in all 12 programs (`APPL-AOK VALUE 0`, `APPL-EOF VALUE 16`, etc.) and
in `CBSTM03A`'s control-block area. These are boolean aliases for a parent field,
not storage fields; the parser silently skips them.

---

### Nested group items

All five file-I/O copybooks contain group items (e.g. `05 TRAN-CAT-KEY.`
containing `10 TRANCAT-ACCT-ID PIC 9(11)` and `10 TRANCAT-TYPE-CD PIC X(02)`).
The parser is transparent to group levels: only elementary items (those with PIC)
are emitted as `Field` objects. Offsets are computed from the actual byte widths
of elementary items in declaration order.

---

### Not found / not supported

| Clause | Verdict |
|---|---|
| `SIGN IS SEPARATE` | Not present in any of the 12 programs. Raises `Unsupported`. |
| `POINTER` | Present only in `CBSTM03A` LINKAGE section (control-block addressing, not file I/O). Raises `Unsupported`. |
| `COMP-1` (single-precision float) | Not present. Raises `Unsupported`. |
| `COMP-2` (double-precision float) | Not present. Raises `Unsupported`. |
| `COMP-5` (native binary) | Not present. Raises `Unsupported`. |
| `INDEX` | Not present. Raises `Unsupported`. |
| Variable-length records (`RECORDING MODE IS V`) | Present in `CBACT01C` `VBRC-FILE`. The codec handles fixed-width records only; this file type is out of scope. |
| CBEXPORT | No such program in the CardDemo repository (checked December 2026). |
| CBIMPORT | No such program in the CardDemo repository (checked December 2026). |

---

## File-I/O copybooks: clause inventory

The five copybooks wired into the CBACT04C pipeline contain only DISPLAY fields:

| Copybook | Record length | Clauses used |
|---|---|---|
| `CVTRA01Y` | 50 | `PIC 9(n)`, `PIC X(n)`, `PIC S9(n)V99` DISPLAY, nested group |
| `CVACT03Y` | 50 | `PIC X(n)`, `PIC 9(n)` DISPLAY |
| `CVTRA02Y` | 50 | `PIC X(n)`, `PIC 9(n)`, `PIC S9(n)V99` DISPLAY, nested group |
| `CVACT01Y` | 300 | `PIC 9(n)`, `PIC X(n)`, `PIC S9(n)V99` DISPLAY |
| `CVTRA05Y` | 350 | `PIC X(n)`, `PIC 9(n)`, `PIC S9(n)V99` DISPLAY |

Additional copybooks used by the other 10 programs:

| Copybook | Used by | Clauses |
|---|---|---|
| `CVACT02Y` | CBACT02C, CBTRN01C | `PIC X(n)`, `PIC 9(n)` DISPLAY |
| `CVCUS01Y` | CBCUS01C, CBTRN01C, CBTRN02C | `PIC 9(n)`, `PIC X(n)` DISPLAY |
| `CVTRA06Y` | CBTRN01C, CBTRN02C | `PIC X(n)`, `PIC 9(n)`, `PIC S9(n)V99` DISPLAY |
| `CVTRA03Y` | CBTRN03C | `PIC X(n)`, `PIC 9(n)` DISPLAY |
| `CVTRA04Y` | CBTRN03C | `PIC X(n)`, `PIC 9(n)` DISPLAY, nested group |
| `CVTRA07Y` | CBTRN03C | `PIC X(n)`, `PIC 9(n)`, `PIC -ZZZ,ZZZ,ZZZ.ZZ` (edit, display only) DISPLAY |
| `CUSTREC` | CBSTM03A | `PIC 9(n)`, `PIC X(n)` DISPLAY |
| `COSTM01` | CBSTM03A | Report line layouts, `PIC X(n)` DISPLAY |

All additional copybooks contain only DISPLAY fields; the new COMP-3 and COMP
implementations are needed for working-storage and FD records defined inline in
the COBOL source, not for the shared copybooks.
