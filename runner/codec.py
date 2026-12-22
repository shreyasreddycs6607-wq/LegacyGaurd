"""Encode/decode fixed-width COBOL records.

Supported field kinds (set by runner/copybook.py)
---------------------------------------------------
X       - alphanumeric (space-padded, left-aligned)
9       - unsigned DISPLAY decimal (zero-padded, right-aligned)
S9      - signed DISPLAY decimal (EBCDIC overpunch on last digit)
COMP3   - unsigned packed decimal (BCD nibbles, sign nibble = 0xF)
SCOMP3  - signed packed decimal (sign nibble: 0xC = +, 0xD = -)
COMP    - unsigned COMP/BINARY (big-endian)
SCOMP   - signed COMP/BINARY (big-endian, two's-complement)

EBCDIC overpunch (SIGN DISPLAY):
  Positive last digit: { A B C D E F G H I  for 0-9
  Negative last digit: } J K L M N O P Q R  for 0-9
"""

from decimal import Decimal, InvalidOperation

# ── DISPLAY / EBCDIC overpunch ────────────────────────────────────────────────
POS = "{ABCDEFGHI"   # +0..+9
NEG = "}JKLMNOPQR"   # -0..-9


# ── helpers ───────────────────────────────────────────────────────────────────

def _to_decimal(name: str, value) -> Decimal:
    if value is None or value == "":
        return Decimal(0)
    try:
        return Decimal(str(value).strip())
    except InvalidOperation:
        raise ValueError(f"{name}: {value!r} is not a number")


def _scale(d: Decimal, decimals: int) -> int:
    """Return the integer obtained by shifting d left by `decimals` places.

    Raises ValueError if d has more fractional digits than `decimals`.
    """
    scaled = d * (10 ** decimals)
    if scaled != scaled.to_integral_value():
        raise ValueError(
            f"value {d} has more than {decimals} decimal places"
        )
    return int(abs(scaled))


# ── COMP-3 (packed decimal) ───────────────────────────────────────────────────

def _encode_comp3(field, value) -> bytes:
    """Pack a numeric value into COMP-3 (BCD) bytes.

    Layout: each decimal digit occupies one nibble (4 bits), most-significant
    first.  The last nibble is the sign: 0xC for positive/zero, 0xD for
    negative, 0xF for an unsigned field.  Example: -1234 with PIC S9(4) -> bytes 0x01 0x23 0x4D.
    """
    d = _to_decimal(field.name, value)
    if field.kind == "COMP3" and d < 0:
        raise ValueError(f"{field.name}: {value!r} is negative but field is unsigned")

    # Number of display digits (integer + fractional)
    n_digits = field.length * 2 - 1   # total nibbles minus the sign nibble

    int_val = _scale(d, field.decimals)
    if int_val >= 10 ** n_digits:
        raise ValueError(
            f"{field.name}: {value!r} does not fit in {n_digits} digits"
        )

    # Build nibble list: digits MSB-first, then sign nibble
    digit_str = str(int_val).zfill(n_digits)
    # Unsigned fields carry 0xF, as GnuCOBOL and IBM write them (FICO 274 in PIC 9(3) COMP-3 is 27 4F)
    sign_nibble = 0xF if field.kind == "COMP3" else 0xC if d >= 0 else 0xD

    nibbles = [int(c) for c in digit_str] + [sign_nibble]
    # Pack pairs of nibbles into bytes
    result = bytes(
        (nibbles[i] << 4) | nibbles[i + 1]
        for i in range(0, len(nibbles) - 1, 2)
    )
    return result


def _decode_comp3(field, raw: bytes):
    """Unpack COMP-3 bytes back to a Decimal."""
    nibbles = []
    for byte in raw:
        nibbles.append(byte >> 4)
        nibbles.append(byte & 0x0F)

    sign_nibble = nibbles[-1]
    digit_nibbles = nibbles[:-1]

    # Validate sign nibble
    if sign_nibble == 0xD:
        negative = True
    elif sign_nibble in (0xC, 0xF):
        negative = False
    else:
        raise ValueError(
            f"{field.name}: invalid COMP-3 sign nibble 0x{sign_nibble:X} "
            f"in {raw.hex()}"
        )

    # Validate digit nibbles
    for n in digit_nibbles:
        if n > 9:
            raise ValueError(
                f"{field.name}: invalid COMP-3 digit nibble 0x{n:X} in {raw.hex()}"
            )

    int_val = int("".join(str(n) for n in digit_nibbles))
    val = Decimal(int_val).scaleb(-field.decimals) if field.decimals else int_val
    return -val if negative else val


# ── COMP / BINARY ─────────────────────────────────────────────────────────────

def _encode_comp(field, value) -> bytes:
    """Encode a numeric value into big-endian COMP/BINARY bytes."""
    d = _to_decimal(field.name, value)
    if field.kind == "COMP" and d < 0:
        raise ValueError(f"{field.name}: {value!r} is negative but field is unsigned")
    int_val = int(d) if not field.decimals else _scale(d, field.decimals) * (-1 if d < 0 else 1)
    n = field.length
    if field.kind == "SCOMP":
        limit = 2 ** (n * 8 - 1)
        if not (-limit <= int_val < limit):
            raise ValueError(f"{field.name}: {value!r} out of range for {n}-byte signed COMP")
        return int_val.to_bytes(n, "big", signed=True)
    else:
        limit = 2 ** (n * 8)
        if not (0 <= int_val < limit):
            raise ValueError(f"{field.name}: {value!r} out of range for {n}-byte unsigned COMP")
        return int_val.to_bytes(n, "big", signed=False)


def _decode_comp(field, raw: bytes):
    """Decode big-endian COMP/BINARY bytes: an int, or a Decimal when the PIC has decimals (12550 in V99 is 125.50)."""
    n = int.from_bytes(raw, "big", signed=field.kind == "SCOMP")
    return Decimal(n).scaleb(-field.decimals) if field.decimals else n


# ── Public API ────────────────────────────────────────────────────────────────

def encode(layout, values: dict) -> str:
    """Encode a dict of field values into a fixed-width record string.

    For COMP-3 and COMP fields the bytes are stored as Latin-1 characters so
    that the record string is a 1-byte-per-character representation suitable
    for writing to file or comparing byte-by-byte.
    """
    out = []
    for f in layout:
        v = values.get(f.name)

        if f.kind == "X":
            s = "" if v is None else str(v)
            if len(s) > f.length:
                raise ValueError(
                    f"{f.name}: {s!r} is longer than {f.length} characters"
                )
            out.append(s.ljust(f.length))
            continue

        if f.kind in ("COMP3", "SCOMP3"):
            b = _encode_comp3(f, v)
            out.append(b.decode("latin-1"))
            continue

        if f.kind in ("COMP", "SCOMP"):
            b = _encode_comp(f, v)
            out.append(b.decode("latin-1"))
            continue

        # DISPLAY: "9" or "S9"
        d = _to_decimal(f.name, v)
        if f.kind == "9" and d < 0:
            raise ValueError(f"{f.name}: {v!r} is negative but the field is unsigned")
        scaled = d * (10 ** f.decimals)
        if scaled != scaled.to_integral_value():
            raise ValueError(
                f"{f.name}: {v!r} has more than {f.decimals} decimal places"
            )
        digits = str(abs(int(scaled)))
        if len(digits) > f.length:
            raise ValueError(
                f"{f.name}: {v!r} does not fit in {f.length} digits"
            )
        digits = digits.zfill(f.length)
        if f.kind == "S9":
            last = int(digits[-1])
            digits = digits[:-1] + (NEG[last] if d < 0 else POS[last])
        out.append(digits)

    return "".join(out)


def decode(layout, record: str) -> dict:
    """Decode a fixed-width record string into a dict of field values."""
    total = sum(f.length for f in layout)
    # Pad with spaces if the record is short (tolerates truncated samples)
    record = record.ljust(total)

    vals = {}
    for f in layout:
        raw = record[f.offset: f.offset + f.length]

        if f.kind == "X":
            vals[f.name] = raw.rstrip()
            continue

        if f.kind in ("COMP3", "SCOMP3"):
            raw_bytes = raw.encode("latin-1")
            vals[f.name] = _decode_comp3(f, raw_bytes)
            continue

        if f.kind in ("COMP", "SCOMP"):
            raw_bytes = raw.encode("latin-1")
            vals[f.name] = _decode_comp(f, raw_bytes)
            continue

        # DISPLAY
        neg = False
        if f.kind == "S9":
            c = raw[-1]
            if c in POS:
                raw = raw[:-1] + str(POS.index(c))
            elif c in NEG:
                raw, neg = raw[:-1] + str(NEG.index(c)), True
        if not raw.isdigit():
            raise ValueError(f"{f.name}: {raw!r} is not numeric")
        n = int(raw)
        val = Decimal(n).scaleb(-f.decimals) if f.decimals else n
        vals[f.name] = -val if neg else val

    return vals


def fmt(field, value) -> str:
    """Human/JSON string for a decoded value: 12.50, -6.25, 42, text."""
    if field.kind != "X" and field.decimals:
        return f"{Decimal(value):.{field.decimals}f}"
    return str(value)


def fmt_display(field, value) -> str:
    """Text as COBOL DISPLAY prints it: unsigned integer fields keep their leading zeros (9(11) -> 00000000007)."""
    if field.kind == "9" and not field.decimals:
        return str(int(value)).zfill(field.length)
    return fmt(field, value)
