"""Extended codec tests: COMP-3, COMP/BINARY, REDEFINES, OCCURS, 88-levels.

Each test verifies both the byte layout (computed by hand) and round-trip
encode→decode→encode stability.
"""
from decimal import Decimal

import pytest

from runner.codec import decode, encode, _encode_comp3, _decode_comp3, _encode_comp, _decode_comp
from runner.copybook import Field, Unsupported, parse


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _field(**kw):
    defaults = dict(name="F", offset=0, length=1, kind="X", decimals=0)
    defaults.update(kw)
    return Field(**defaults)


# ─────────────────────────────────────────────────────────────────────────────
# COMP-3 (packed decimal) — byte-layout checks
# ─────────────────────────────────────────────────────────────────────────────

class TestComp3ByteLayout:
    """Hand-computed expected byte sequences for COMP-3 fields.

    COMP-3 layout:  each decimal digit occupies one nibble (4 bits), MSB-first.
    The last nibble is the sign: 0xC = positive/zero, 0xD = negative.
    Byte count = ceil((digit_count + 1) / 2).

    Examples:
      PIC 9(4) COMP-3   → 3 bytes (4 digit nibbles + 1 sign nibble = 5 nibbles → 3 bytes)
      Value 1234        → nibbles 1,2,3,4,C → 0x12 0x34 0xC_  → 0x12 0x34 0xC0 wrong
      Actually: 5 nibbles need 3 bytes.  Bytes: 0x12  0x34  0x4C  — wait, sign is last:
        nibbles [1,2,3,4, C] paired as (1,2),(3,4),(C,pad?)
      Correct layout per IBM: total nibbles = digits+1, packed left-to-right.
        For 4 digits: 5 nibbles → 3 bytes.
        nibbles: [d1,d2,d3,d4,sign] → byte0=(d1<<4|d2), byte1=(d3<<4|d4), byte2=(sign<<4|0)
      Value 1234, positive: nibbles [1,2,3,4,0xC]
        byte0 = 0x12, byte1 = 0x34, byte2 = 0xC0  ← but sign goes in LAST nibble!

    IBM COMP-3 sign is in the LAST (rightmost) nibble of the last byte.
    So for 4-digit field (3 bytes, 6 nibbles but we only use 5):
      Layout: [0, d1, d2, d3, d4, sign]  — leading zero pad to fill
      Actually: total_bytes = ceil((n+1)/2).
        For n=4: ceil(5/2)=3 bytes=6 nibbles.  Digits padded left: [0,1,2,3,4,C]
        byte0=0x01, byte1=0x23, byte2=0x4C
    For n=5: ceil(6/2)=3 bytes=6 nibbles.  No padding: [1,2,3,4,5,C]
        byte0=0x12, byte1=0x34, byte2=0x5C
    """

    def test_positive_integer(self):
        # PIC 9(4) COMP-3: 3 bytes.  Value 1234 → nibbles [0,1,2,3,4,F] (unsigned: sign F, as GnuCOBOL writes it)
        # → bytes 0x01, 0x23, 0x4F
        f = _field(name="A", length=3, kind="COMP3", decimals=0)
        b = _encode_comp3(f, 1234)
        assert b == bytes([0x01, 0x23, 0x4F]), f"got {b.hex()}"
        assert _decode_comp3(f, b) == 1234

    def test_zero(self):
        # Value 0 → nibbles [0,0,0,0,0,F] → 0x00 0x00 0x0F
        f = _field(name="A", length=3, kind="COMP3", decimals=0)
        b = _encode_comp3(f, 0)
        assert b == bytes([0x00, 0x00, 0x0F]), f"got {b.hex()}"
        assert _decode_comp3(f, b) == 0

    def test_negative_signed(self):
        # PIC S9(4) COMP-3: 3 bytes.  Value -1234 → nibbles [0,1,2,3,4,D]
        # → bytes 0x01, 0x23, 0x4D
        f = _field(name="A", length=3, kind="SCOMP3", decimals=0)
        b = _encode_comp3(f, -1234)
        assert b == bytes([0x01, 0x23, 0x4D]), f"got {b.hex()}"
        assert _decode_comp3(f, b) == -1234

    def test_decimal_digits(self):
        # PIC S9(9)V99 COMP-3: 11 total digits → ceil(12/2)=6 bytes.
        # Value 123456789.12 → int_scaled = 12345678912
        # nibbles: 11 digit nibbles + sign = 12 nibbles = 6 bytes
        # digits: 0,1,2,3,4,5,6,7,8,9,1,2 (zfill to 11) → then sign C
        # = [0,1,2,3,4,5,6,7,8,9,1,2,C] — 13 nibbles (11+1 sign=12 → 6 bytes=12 nibbles, so leading pad)
        # 11 digits + 1 sign = 12 nibbles exactly → no leading pad
        # Digits of 12345678912: 1,2,3,4,5,6,7,8,9,1,2  (11 digits) + C
        # byte0=0x12, byte1=0x34, byte2=0x56, byte3=0x78, byte4=0x91, byte5=0x2C
        f = _field(name="A", length=6, kind="SCOMP3", decimals=2)
        b = _encode_comp3(f, Decimal("123456789.12"))
        assert b == bytes([0x12, 0x34, 0x56, 0x78, 0x91, 0x2C]), f"got {b.hex()}"
        assert _decode_comp3(f, b) == Decimal("123456789.12")

    def test_negative_decimal(self):
        # PIC S9(9)V99: value -6.25 → int_scaled = 625
        # 11 digit positions, zfill to 11 → "00000000625"
        # nibbles: [0,0,0,0,0,0,0,0,6,2,5, D] = 12 nibbles = 6 bytes
        # paired: (0,0)=0x00, (0,0)=0x00, (0,0)=0x00, (0,0)=0x00, (6,2)=0x62, (5,D)=0x5D
        f = _field(name="A", length=6, kind="SCOMP3", decimals=2)
        b = _encode_comp3(f, Decimal("-6.25"))
        assert b == bytes([0x00, 0x00, 0x00, 0x00, 0x62, 0x5D]), f"got {b.hex()}"
        assert _decode_comp3(f, b) == Decimal("-6.25")

    def test_cbtrn03c_line_counter(self):
        # PIC 9(09) COMP-3 (from CBTRN03C WS-LINE-COUNTER): 9 digits
        # ceil(10/2)=5 bytes.  Value 42 → zfill 9 → "000000042", sign F (unsigned)
        # nibbles: [0,0,0,0,0,0,0,4,2,F] → 10 nibbles = 5 bytes
        # (0,0)=0x00,(0,0)=0x00,(0,0)=0x00,(4,2)=0x42,(C,0)? No: exactly 10 nibbles
        # bytes: 0x00,0x00,0x00,0x04,0x2F
        f = _field(name="WS-LINE-COUNTER", length=5, kind="COMP3", decimals=0)
        b = _encode_comp3(f, 42)
        assert b == bytes([0x00, 0x00, 0x00, 0x04, 0x2F]), f"got {b.hex()}"
        assert _decode_comp3(f, b) == 42

    def test_unsigned_rejects_negative(self):
        f = _field(name="A", length=3, kind="COMP3", decimals=0)
        with pytest.raises(ValueError, match="negative"):
            _encode_comp3(f, -1)

    def test_overflow_raises(self):
        # 3-byte COMP-3 holds 5 digit nibbles → max value is 99999
        f = _field(name="A", length=3, kind="COMP3", decimals=0)
        with pytest.raises(ValueError, match="does not fit"):
            _encode_comp3(f, 100000)   # one more than the 5-digit max

    def test_roundtrip_various(self):
        f = _field(name="A", length=5, kind="SCOMP3", decimals=2)
        for v in [Decimal("0"), Decimal("999.99"), Decimal("-999.99"),
                  Decimal("12.50"), Decimal("-6.25")]:
            b = _encode_comp3(f, v)
            assert _decode_comp3(f, b) == v, f"roundtrip failed for {v}"

    def test_f_sign_nibble_decoded_as_positive(self):
        # 0xF sign nibble (unsigned/zoned representation) decodes as positive
        f = _field(name="A", length=2, kind="COMP3", decimals=0)
        # 1 digit + sign = 2 nibbles = 1 byte.  0x5F
        raw = bytes([0x5F])
        f1 = _field(name="A", length=1, kind="COMP3", decimals=0)
        assert _decode_comp3(f1, raw) == 5


# ─────────────────────────────────────────────────────────────────────────────
# COMP / BINARY — byte-layout checks
# ─────────────────────────────────────────────────────────────────────────────

class TestCompBinaryByteLayout:
    """Hand-computed expected byte sequences for COMP/BINARY fields.

    IBM COMP is big-endian (most-significant byte first).
    Widths: PIC 9(1-4)→2 bytes, 9(5-9)→4 bytes, 9(10-18)→8 bytes.
    """

    def test_two_byte_unsigned(self):
        # PIC 9(4) COMP: 2 bytes.  Value 1000 = 0x03E8
        f = _field(name="A", length=2, kind="COMP", decimals=0)
        b = _encode_comp(f, 1000)
        assert b == bytes([0x03, 0xE8]), f"got {b.hex()}"
        assert _decode_comp(f, b) == 1000

    def test_two_byte_signed_positive(self):
        # PIC S9(4) COMP: 2 bytes.  Value +999 = 0x03E7
        f = _field(name="A", length=2, kind="SCOMP", decimals=0)
        b = _encode_comp(f, 999)
        assert b == bytes([0x03, 0xE7]), f"got {b.hex()}"
        assert _decode_comp(f, b) == 999

    def test_two_byte_signed_negative(self):
        # PIC S9(4) COMP: 2 bytes.  Value -1 = 0xFFFF (two's complement)
        f = _field(name="A", length=2, kind="SCOMP", decimals=0)
        b = _encode_comp(f, -1)
        assert b == bytes([0xFF, 0xFF]), f"got {b.hex()}"
        assert _decode_comp(f, b) == -1

    def test_four_byte_unsigned(self):
        # PIC 9(9) COMP: 4 bytes.  Value 999 = 0x000003E7
        f = _field(name="A", length=4, kind="COMP", decimals=0)
        b = _encode_comp(f, 999)
        assert b == bytes([0x00, 0x00, 0x03, 0xE7]), f"got {b.hex()}"
        assert _decode_comp(f, b) == 999

    def test_four_byte_signed_negative(self):
        # PIC S9(9) COMP: 4 bytes.  Value -999 = two's complement
        f = _field(name="A", length=4, kind="SCOMP", decimals=0)
        b = _encode_comp(f, -999)
        assert b == ((-999).to_bytes(4, "big", signed=True)), f"got {b.hex()}"
        assert _decode_comp(f, b) == -999

    def test_zero(self):
        f = _field(name="A", length=2, kind="SCOMP", decimals=0)
        b = _encode_comp(f, 0)
        assert b == bytes([0x00, 0x00])
        assert _decode_comp(f, b) == 0

    def test_unsigned_rejects_negative(self):
        f = _field(name="A", length=2, kind="COMP", decimals=0)
        with pytest.raises(ValueError, match="negative"):
            _encode_comp(f, -5)

    def test_cbact04c_parm_length(self):
        # PARM-LENGTH PIC S9(04) COMP in CBACT04C LINKAGE SECTION → 2-byte SCOMP
        # Value 10 (length of date string) = 0x000A
        f = _field(name="PARM-LENGTH", length=2, kind="SCOMP", decimals=0)
        b = _encode_comp(f, 10)
        assert b == bytes([0x00, 0x0A])
        assert _decode_comp(f, b) == 10

    def test_roundtrip_various(self):
        f = _field(name="A", length=4, kind="SCOMP", decimals=0)
        for v in [0, 1, -1, 32767, -32768, 1000000, -1000000]:
            b = _encode_comp(f, v)
            assert _decode_comp(f, b) == v, f"roundtrip failed for {v}"


# ─────────────────────────────────────────────────────────────────────────────
# Full encode/decode round-trips through the high-level API
# ─────────────────────────────────────────────────────────────────────────────

class TestEncodeDecodeRoundTrip:
    def _make_layout(self, fields):
        return tuple(fields)

    def test_comp3_in_layout(self):
        layout = (
            _field(name="ID",  offset=0, length=4, kind="9",      decimals=0),
            _field(name="BAL", offset=4, length=6, kind="SCOMP3", decimals=2),
        )
        values = {"ID": 1001, "BAL": Decimal("12345.67")}
        rec = encode(layout, values)
        assert len(rec) == 10
        back = decode(layout, rec)
        assert back["ID"] == 1001
        assert back["BAL"] == Decimal("12345.67")

    def test_comp_in_layout(self):
        layout = (
            _field(name="RESULT", offset=0, length=4, kind="SCOMP", decimals=0),
            _field(name="NAME",   offset=4, length=10, kind="X",    decimals=0),
        )
        values = {"RESULT": -42, "NAME": "ACCT"}
        rec = encode(layout, values)
        assert len(rec) == 14
        back = decode(layout, rec)
        assert back["RESULT"] == -42
        assert back["NAME"] == "ACCT"

    def test_mixed_kinds_roundtrip(self):
        layout = (
            _field(name="A", offset=0,  length=2,  kind="SCOMP",  decimals=0),
            _field(name="B", offset=2,  length=3,  kind="SCOMP3", decimals=1),
            _field(name="C", offset=5,  length=5,  kind="S9",     decimals=2),
            _field(name="D", offset=10, length=10, kind="X",      decimals=0),
        )
        values = {"A": -100, "B": Decimal("12.3"), "C": Decimal("-9.99"), "D": "hello"}
        rec = encode(layout, values)
        back = decode(layout, rec)
        assert back["A"] == -100
        assert back["B"] == Decimal("12.3")
        assert back["C"] == Decimal("-9.99")
        assert back["D"] == "hello"
        # Second round-trip
        assert encode(layout, back) == rec

    def test_comp3_zero_roundtrip(self):
        layout = (
            _field(name="V", offset=0, length=5, kind="SCOMP3", decimals=2),
        )
        for v in [Decimal("0"), Decimal("0.00")]:
            rec = encode(layout, {"V": v})
            back = decode(layout, rec)
            assert back["V"] == Decimal("0")

    def test_display_fields_unchanged(self):
        """Verify that the existing DISPLAY encode/decode is unaffected."""
        from runner.copybook import layout as cpy_layout
        L = cpy_layout("ACCTFILE")
        values = {"ACCT-ID": 42, "ACCT-CURR-BAL": Decimal("-1000.50"),
                  "ACCT-GROUP-ID": "GOLD"}
        rec = encode(L, values)
        back = decode(L, rec)
        assert back["ACCT-ID"] == 42
        assert back["ACCT-CURR-BAL"] == Decimal("-1000.50")
        assert back["ACCT-GROUP-ID"] == "GOLD"
        # Full round-trip
        assert encode(L, decode(L, rec)) == rec


# ─────────────────────────────────────────────────────────────────────────────
# Copybook parser — COMP-3, COMP, REDEFINES, OCCURS, 88-levels, nested groups
# ─────────────────────────────────────────────────────────────────────────────

class TestCopybookParser:

    def _p(self, text):
        return parse(text)

    # ── COMP-3 ────────────────────────────────────────────────────────────────

    def test_comp3_unsigned(self):
        src = """\
       01  R.
           05  CNT  PIC 9(09) COMP-3.
"""
        fields = self._p(src)
        assert len(fields) == 1
        f = fields[0]
        assert f.name == "CNT"
        assert f.kind == "COMP3"
        # 9 digits: ceil(10/2) = 5 bytes
        assert f.length == 5
        assert f.decimals == 0

    def test_comp3_signed_decimal(self):
        src = """\
       01  R.
           05  AMT  PIC S9(09)V99 COMP-3.
"""
        fields = self._p(src)
        assert len(fields) == 1
        f = fields[0]
        assert f.name == "AMT"
        assert f.kind == "SCOMP3"
        # 11 digits: ceil(12/2) = 6 bytes
        assert f.length == 6
        assert f.decimals == 2

    def test_comp3_usage_is_form(self):
        src = """\
       01  R.
           05  X  PIC S9(4) USAGE IS COMP-3.
"""
        fields = self._p(src)
        assert fields[0].kind == "SCOMP3"
        # 4 digits: ceil(5/2) = 3 bytes
        assert fields[0].length == 3

    def test_comp3_group_level(self):
        # 01-level group that declares COMP-3 applies to children
        src = """\
       01  VARS COMP-3.
           05  WS-TOTAL  PIC S9(9)V99.
"""
        # The group level (no PIC) is skipped; only the child with PIC is emitted.
        # Group-level USAGE inheritance is NOT implemented; child must declare USAGE.
        # This just verifies no crash for a bare group.
        fields = self._p(src)
        assert len(fields) == 1  # the child WS-TOTAL (DISPLAY since no USAGE on it)

    # ── COMP / BINARY ────────────────────────────────────────────────────────

    def test_comp_unsigned_2byte(self):
        src = """\
       01  R.
           05  A  PIC 9(4) COMP.
"""
        fields = self._p(src)
        assert fields[0].kind == "COMP"
        assert fields[0].length == 2

    def test_comp_signed_4byte(self):
        src = """\
       01  R.
           05  A  PIC S9(9) COMP.
"""
        fields = self._p(src)
        assert fields[0].kind == "SCOMP"
        assert fields[0].length == 4

    def test_binary_synonym(self):
        # BINARY is a synonym for COMP-4 / COMP in GnuCOBOL IBM mode
        src = """\
       01  R.
           05  B  PIC 9(4) BINARY.
"""
        fields = self._p(src)
        assert fields[0].kind == "COMP"
        assert fields[0].length == 2

    def test_cbact04c_appl_result(self):
        # Exact text from every CardDemo batch program
        src = """\
       01  APPL-RESULT             PIC S9(9)   COMP.
           88  APPL-AOK            VALUE 0.
           88  APPL-EOF            VALUE 16.
"""
        fields = self._p(src)
        assert len(fields) == 1
        f = fields[0]
        assert f.name == "APPL-RESULT"
        assert f.kind == "SCOMP"
        assert f.length == 4   # S9(9) → 4 bytes

    # ── 88-levels ────────────────────────────────────────────────────────────

    def test_88_levels_skipped(self):
        src = """\
       01  FLAG.
           05  FLG  PIC X.
               88  FLG-ON   VALUE 'Y'.
               88  FLG-OFF  VALUE 'N'.
"""
        fields = self._p(src)
        assert len(fields) == 1
        assert fields[0].name == "FLG"
        assert fields[0].kind == "X"

    def test_88_on_comp_field(self):
        src = """\
       01  APPL-RESULT PIC S9(9) COMP.
           88 APPL-AOK VALUE 0.
           88 APPL-EOF VALUE 16.
"""
        fields = self._p(src)
        assert len(fields) == 1
        assert fields[0].name == "APPL-RESULT"

    # ── REDEFINES ────────────────────────────────────────────────────────────

    def test_redefines_skipped(self):
        # TWO-BYTES-ALPHA REDEFINES TWO-BYTES-BINARY — present in every program
        src = """\
       01  TWO-BYTES-BINARY        PIC 9(4) BINARY.
       01  TWO-BYTES-ALPHA         REDEFINES TWO-BYTES-BINARY.
           05  TWO-BYTES-LEFT      PIC X.
           05  TWO-BYTES-RIGHT     PIC X.
"""
        fields = self._p(src)
        # Only TWO-BYTES-BINARY should appear; the REDEFINES block is skipped
        assert len(fields) == 1
        assert fields[0].name == "TWO-BYTES-BINARY"
        assert fields[0].length == 2
        assert fields[0].kind == "COMP"

    def test_filler_redefines_skipped(self):
        # FILLER REDEFINES DB2-FORMAT-TS — from CBACT04C / CBTRN02C
        src = """\
       01  DB2-FORMAT-TS           PIC X(26).
       01  FILLER REDEFINES DB2-FORMAT-TS.
           05  DB2-YYYY            PIC X(4).
           05  DB2-REST            PIC X(22).
"""
        fields = self._p(src)
        assert len(fields) == 1
        assert fields[0].name == "DB2-FORMAT-TS"
        assert fields[0].length == 26

    # ── OCCURS (table expansion) ──────────────────────────────────────────────

    def test_occurs_simple(self):
        src = """\
       01  R.
           05  ITEM  PIC 9(4) OCCURS 3 TIMES.
"""
        fields = self._p(src)
        assert len(fields) == 3
        assert [f.name for f in fields] == ["ITEM-1", "ITEM-2", "ITEM-3"]
        assert all(f.length == 4 for f in fields)
        assert fields[0].offset == 0
        assert fields[1].offset == 4
        assert fields[2].offset == 8

    def test_occurs_one_time_no_suffix(self):
        # OCCURS 1 TIMES is legal; a single occurrence keeps the original name
        # (no -1 suffix — only multiple-occurrence fields get suffixed).
        src = """\
       01  R.
           05  ITEM  PIC X(5) OCCURS 1 TIMES.
"""
        fields = self._p(src)
        assert len(fields) == 1
        assert fields[0].name == "ITEM"
        assert fields[0].length == 5

    def test_occurs_comp3(self):
        # From CBSTM03A: WS-TRCT PIC S9(4) COMP  (OCCURS 51 TIMES simplified here)
        src = """\
       01  R.
           05  CNT  PIC S9(4) COMP OCCURS 3 TIMES.
"""
        fields = self._p(src)
        assert len(fields) == 3
        assert all(f.kind == "SCOMP" for f in fields)
        assert all(f.length == 2 for f in fields)
        assert fields[0].offset == 0
        assert fields[1].offset == 2
        assert fields[2].offset == 4

    # ── Nested groups ────────────────────────────────────────────────────────

    def test_nested_group_flat(self):
        # Group items have no PIC; only elementary items are emitted.
        src = """\
       01  TRAN-CAT-BAL-RECORD.
           05  TRAN-CAT-KEY.
              10  ACCT-ID   PIC 9(11).
              10  TYPE-CD   PIC X(02).
           05  TRAN-CAT-BAL  PIC S9(09)V99.
"""
        fields = self._p(src)
        assert len(fields) == 3
        names = [f.name for f in fields]
        assert names == ["ACCT-ID", "TYPE-CD", "TRAN-CAT-BAL"]

    def test_cbstm03a_comp_group(self):
        # Exact text from CBSTM03A WORKING-STORAGE
        src = """\
       01  COMP-VARIABLES          COMP.
           05  CR-CNT              PIC S9(4) VALUE 0.
           05  TR-CNT              PIC S9(4) VALUE 0.
       01  COMP3-VARIABLES         COMP-3.
           05  WS-TOTAL-AMT        PIC S9(9)V99 VALUE 0.
"""
        # Group-level USAGE is NOT inherited in our parser; each child is DISPLAY.
        # This is intentional: the parser is used for file I/O records, not WS.
        # Verify no crash and elementary fields are emitted.
        fields = self._p(src)
        # CR-CNT, TR-CNT, WS-TOTAL-AMT
        assert len(fields) == 3
        names = [f.name for f in fields]
        assert "CR-CNT" in names
        assert "WS-TOTAL-AMT" in names

    # ── SIGN SEPARATE ────────────────────────────────────────────────────────

    def test_sign_separate_raises(self):
        with pytest.raises(Unsupported, match="SIGN SEPARATE"):
            parse("       01 R.\n           05 A PIC S9(5) SIGN IS SEPARATE.\n")

    def test_sign_separate_no_is_raises(self):
        with pytest.raises(Unsupported, match="SIGN SEPARATE"):
            parse("       01 R.\n           05 A PIC S9(5) SIGN SEPARATE.\n")

    # ── POINTER ──────────────────────────────────────────────────────────────

    def test_pointer_raises(self):
        with pytest.raises(Unsupported, match="POINTER"):
            parse("       01  PTR POINTER.\n")

    # ── PIC parsing edge cases ───────────────────────────────────────────────

    def test_pic_v9_single(self):
        # PIC S9(4)V9 — one decimal digit
        src = "       01 R.\n           05 A PIC S9(4)V9.\n"
        fields = self._p(src)
        assert fields[0].decimals == 1
        assert fields[0].length == 5

    def test_pic_v99_two_decimals(self):
        # PIC S9(9)V99 — two decimal digits (most common in CardDemo)
        src = "       01 R.\n           05 A PIC S9(9)V99.\n"
        fields = self._p(src)
        assert fields[0].decimals == 2
        assert fields[0].length == 11

    def test_pic_v9_paren(self):
        # PIC 9(9)V9(2) — explicit parens on decimal part
        src = "       01 R.\n           05 A PIC 9(9)V9(2).\n"
        fields = self._p(src)
        assert fields[0].decimals == 2
        assert fields[0].length == 11

    def test_comp3_field_length_formula(self):
        # ceil((digits+1)/2)
        cases = [
            # (n_digits, expected_bytes)
            (1, 1),   # ceil(2/2)=1
            (2, 2),   # ceil(3/2)=2
            (3, 2),   # ceil(4/2)=2
            (4, 3),   # ceil(5/2)=3
            (5, 3),   # ceil(6/2)=3
            (9, 5),   # ceil(10/2)=5
            (11, 6),  # ceil(12/2)=6
            (15, 8),  # ceil(16/2)=8
            (18, 10), # ceil(19/2)=10
        ]
        for n, expected in cases:
            src = f"       01 R.\n           05 A PIC 9({n}) COMP-3.\n"
            fields = self._p(src)
            assert fields[0].length == expected, \
                f"PIC 9({n}) COMP-3: expected {expected} bytes, got {fields[0].length}"

    def test_comp_field_length_formula(self):
        # IBM COMP widths: 1-4→2, 5-9→4, 10-18→8
        cases = [
            (1, 2), (4, 2), (5, 4), (9, 4), (10, 8), (18, 8),
        ]
        for n, expected in cases:
            src = f"       01 R.\n           05 A PIC 9({n}) COMP.\n"
            fields = self._p(src)
            assert fields[0].length == expected, \
                f"PIC 9({n}) COMP: expected {expected} bytes, got {fields[0].length}"


# ─────────────────────────────────────────────────────────────────────────────
# Error handling
# ─────────────────────────────────────────────────────────────────────────────

class TestErrorHandling:

    def test_comp3_too_many_decimal_places(self):
        f = _field(name="A", length=3, kind="SCOMP3", decimals=1)
        with pytest.raises(ValueError):
            _encode_comp3(f, Decimal("1.23"))   # 2 dp but field has 1

    def test_comp_field_with_decimals_round_trips(self):
        f = _field(name="A", length=4, kind="SCOMP", decimals=2)
        assert _encode_comp(f, Decimal("-1.23")) == (-123).to_bytes(4, "big", signed=True)
        assert _decode_comp(f, _encode_comp(f, Decimal("-1.23"))) == Decimal("-1.23")
        with pytest.raises(ValueError):
            _encode_comp(f, Decimal("1.234"))

    def test_comp3_bad_sign_nibble(self):
        f = _field(name="A", length=1, kind="SCOMP3", decimals=0)
        with pytest.raises(ValueError, match="sign nibble"):
            _decode_comp3(f, bytes([0x1A]))   # 0xA is not a valid sign nibble

    def test_comp3_bad_digit_nibble(self):
        f = _field(name="A", length=1, kind="COMP3", decimals=0)
        with pytest.raises(ValueError, match="digit nibble"):
            _decode_comp3(f, bytes([0xAC]))   # 0xA in digit position
