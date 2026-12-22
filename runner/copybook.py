"""Parse COBOL copybooks into flat field layouts.

Supported PIC/USAGE combinations
---------------------------------
DISPLAY (default):
  PIC X(n)              - alphanumeric
  PIC 9(n)              - unsigned decimal
  PIC S9(n)             - signed decimal (EBCDIC overpunch)
  PIC S9(n)V9(m)        - signed decimal with implied decimal point

COMP-3 (packed decimal):
  PIC 9(n)   COMP-3     - unsigned packed; byte length = ceil((n+1)/2)
  PIC S9(n)  COMP-3     - signed packed;   byte length = ceil((n+1)/2)
  PIC 9(n)V9(m) COMP-3  - unsigned packed with decimal digits
  PIC S9(n)V9(m) COMP-3 - signed packed with decimal digits

COMP / COMP-4 / BINARY:
  PIC 9(1..4)  COMP     - 2-byte unsigned binary (big-endian)
  PIC S9(1..4) COMP     - 2-byte signed binary
  PIC 9(5..9)  COMP     - 4-byte unsigned binary
  PIC S9(5..9) COMP     - 4-byte signed binary
  PIC 9(10..18) COMP    - 8-byte unsigned binary
  PIC S9(10..18) COMP   - 8-byte signed binary

REDEFINES:
  Silently skipped: a REDEFINES clause means the item occupies the same
  storage as an already-defined field. We do not emit a new Field for it
  because the bytes are accounted for by the original definition.

OCCURS (table):
  A field or group with OCCURS n TIMES expands into n copies, named
  FIELDNAME-1 through FIELDNAME-n.  Nested tables are not supported.

88-levels:
  Silently ignored: they are condition names (boolean aliases), not
  storage fields.

SIGN SEPARATE:
  Not present in any of the 12 CardDemo batch programs; raises
  Unsupported if encountered.

Nested groups (group items):
  Transparent: a group item with sub-fields is omitted from the flat
  layout; only elementary items (those with PIC) are emitted.

POINTER, INDEX, FLOAT, etc.:
  Raise Unsupported.
"""

import re
from dataclasses import dataclass
from functools import cache
from math import ceil

from runner.paths import CPY, FILES


class Unsupported(ValueError):
    pass


@dataclass(frozen=True)
class Field:
    name: str
    offset: int
    length: int
    kind: str   # "X", "9", "S9", "COMP3", "SCOMP3", "COMP", "SCOMP"
    decimals: int = 0


# ── PIC string parsers ────────────────────────────────────────────────────────

def _count9(s: str) -> int:
    """Count total digit positions in a '9(n)9(m)…' string.  '' -> 0."""
    return sum(int(n) if n else 1 for n in re.findall(r"9(?:\((\d+)\))?", s))


_PIC_ALPHANUM = re.compile(r"^X(?:\((\d+)\))?$", re.I)
_PIC_NUM = re.compile(
    r"^(S?)9(?:\((\d+)\))?((?:9)*)"       # integer part
    r"(?:V9(?:\((\d+)\))?((?:9)*))?$",    # optional decimal part
    re.I,
)


def _parse_pic(pic: str) -> tuple[str, int, int]:
    """Return (base_kind, total_display_length, decimal_digits).

    base_kind is "X", "9", or "S9" — USAGE is not factored in here.
    """
    pic = pic.upper().replace(" ", "")

    m = _PIC_ALPHANUM.fullmatch(pic)
    if m:
        return "X", int(m.group(1) or 1), 0

    m = _PIC_NUM.fullmatch(pic)
    if not m:
        raise Unsupported(f"unrecognised PIC {pic!r}")

    signed = bool(m.group(1))
    # Integer part: the leading "9" (always present), optional "(n)", optional trailing "9"s
    int_part = "9" + (f"({m.group(2)})" if m.group(2) else "") + (m.group(3) or "")
    # Decimal part: only present when "V" matched.  The regex literal "9" after "V"
    # is never captured, so we always prepend one "9", then add the optional "(n)"
    # or any trailing bare "9"s captured in group(5).
    has_decimal = m.group(4) is not None or m.group(5) is not None
    if has_decimal:
        # Group 4: digits in "(n)" form; group 5: trailing bare 9s after V9[...]
        if m.group(4):
            dec_str = f"9({m.group(4)})" + (m.group(5) or "")
        else:
            # V9 consumed the first digit; group5 holds any additional bare 9s
            dec_str = "9" + (m.group(5) or "")
    else:
        dec_str = ""
    ints = _count9(int_part)
    decs = _count9(dec_str)
    base = "S9" if signed else "9"
    return base, ints + decs, decs


# ── COMP/BINARY byte width ────────────────────────────────────────────────────

def _comp_bytes(digits: int) -> int:
    """Standard IBM COMP byte widths: 1-4 -> 2, 5-9 -> 4, 10-18 -> 8."""
    if digits <= 4:
        return 2
    if digits <= 9:
        return 4
    if digits <= 18:
        return 8
    raise Unsupported(f"COMP field too wide: {digits} digits")


# ── Tokeniser / statement splitter ────────────────────────────────────────────

_STMT_LINE = re.compile(r"^(.{0,6})(.{0,66})", re.M)   # columns 7-72


def _extract_code(text: str) -> str:
    """Strip sequence numbers (cols 1-6), comment lines, and trailing chars."""
    lines = []
    for raw in text.splitlines():
        line = raw.rstrip("\r")
        # Column 7 is the indicator column
        if len(line) > 6 and line[6] in "*/":
            continue          # comment or debug line
        body = line[7:72] if len(line) > 7 else ""
        lines.append(body)
    return " ".join(lines)


# ── Main parser ───────────────────────────────────────────────────────────────

_ITEM_RE = re.compile(
    r"(\d+)\s+"                                      # level
    r"([\w-]+)"                                      # name
    r"(?:\s+REDEFINES\s+[\w-]+)?"                   # optional REDEFINES clause
    r"(?:\s+PIC(?:TURE)?\s+(\S+))?"                 # optional PIC
    r"(?:\s+USAGE\s+IS\s+|\s+USAGE\s+)?"            # optional USAGE keyword
    r"(COMP-3|COMP-4|COMP|BINARY|DISPLAY)?"         # optional USAGE value
    r"(?:[^.]*?OCCURS\s+(\d+)\s+TIMES)?"            # optional OCCURS
    r"(?:[^.]*?SIGN\s+IS\s+SEPARATE)?"              # SIGN SEPARATE check
    ,
    re.I,
)


def _expand_group_occurs(stmts: list[str]) -> list[str]:
    """Repeat the items under a group with OCCURS n TIMES (and no PIC) n times, names suffixed -1..-n."""
    out, i = [], 0
    while i < len(stmts):
        st = stmts[i].strip()
        m = re.match(r"(\d+)\s+([\w-]+)", st)
        occ = re.search(r"\bOCCURS\s+(\d+)\s+TIMES\b", st, re.I)
        if not (m and occ and not re.search(r"\bPIC(?:TURE)?\b", st, re.I)):
            out.append(st)
            i += 1
            continue
        level, j = int(m.group(1)), i + 1
        while j < len(stmts):
            c = re.match(r"(\d+)\s", stmts[j].strip())
            if c and int(c.group(1)) != 88 and int(c.group(1)) <= level:
                break
            j += 1
        kids = _expand_group_occurs(stmts[i + 1:j])
        out.append(st[:occ.start()] + st[occ.end():])
        for k in range(1, int(occ.group(1)) + 1):
            out += [re.sub(r"^(\d+\s+)(?!FILLER\b)([\w-]+)", rf"\g<1>\g<2>-{k}", c, flags=re.I) for c in kids]
        i = j
    return out


def parse(text: str) -> list[Field]:
    return parse_code(_extract_code(text))


def parse_code(code: str) -> list[Field]:  # noqa: C901  (complexity OK here)
    """Fields of a data description whose columns are already stripped (see _extract_code)."""
    # Split on periods that act as statement terminators.
    # A period inside a VALUE literal is possible but not in PIC/USAGE clauses.
    stmts = _expand_group_occurs(code.split("."))
    fields: list[Field] = []
    offset = 0
    filler_n = 0
    # When we hit a REDEFINES group-item we record its level and skip all
    # subordinate items until we return to the same or higher level.
    redefines_level: int | None = None

    for stmt in stmts:
        stmt = stmt.strip()
        if not stmt:
            continue
        up = stmt.upper()

        # 88-level: condition name, skip
        if re.match(r"^88\s", up):
            continue

        # Detect SIGN SEPARATE
        if re.search(r"\bSIGN\s+IS\s+SEPARATE\b", up) or re.search(r"\bSIGN\s+SEPARATE\b", up):
            raise Unsupported(f"SIGN SEPARATE not supported: {stmt}")

        # Detect unsupported USAGE types
        for bad in ("POINTER", "INDEX", "FLOAT", "COMP-1", "COMP-2", "COMP-5"):
            if re.search(rf"\b{bad}\b", up):
                raise Unsupported(f"unsupported USAGE {bad} in: {stmt}")

        m = re.match(
            r"(\d+)\s+([\w-]+)"                              # level + name
            r"(\s+REDEFINES\s+[\w-]+)?"                      # REDEFINES
            r"(\s+PIC(?:TURE)?\s+(\S+))?"                    # PIC
            r"(\s+(?:USAGE\s+(?:IS\s+)?)?(COMP-3|COMP-4|COMP|BINARY|DISPLAY))?",  # USAGE
            stmt, re.I,
        )
        if not m:
            continue

        level = int(m.group(1))
        name = m.group(2).upper()
        is_redefines = bool(m.group(3))
        has_pic = bool(m.group(4))
        pic_str = m.group(5)
        usage_kw = (m.group(7) or "DISPLAY").upper().replace("-", "").replace(" ", "")

        # Normalise usage keyword
        if usage_kw in ("COMP4", "BINARY"):
            usage_kw = "COMP"

        # If we were inside a REDEFINES block, check if we have left it.
        # A new item at the same level (or higher in the hierarchy, i.e. lower
        # number) as the REDEFINES parent terminates the redefined block.
        if redefines_level is not None:
            if level <= redefines_level:
                redefines_level = None   # exited the redefined block
            else:
                continue                 # still inside: skip subordinate item

        # REDEFINES on this item: record level and skip the item itself.
        if is_redefines:
            redefines_level = level
            continue

        # Group item (no PIC): skip
        if not has_pic:
            continue

        # Resolve OCCURS multiplier
        occurs_m = re.search(r"\bOCCURS\s+(\d+)\s+TIMES\b", stmt, re.I)
        occurs = int(occurs_m.group(1)) if occurs_m else 1

        # Parse PIC
        try:
            base_kind, display_len, decs = _parse_pic(pic_str)
        except Unsupported:
            raise

        # Determine kind and byte length from USAGE
        if usage_kw == "COMP3":
            # Packed decimal: each nibble holds one digit, last nibble = sign
            total_nibbles = display_len + 1   # +1 for sign nibble
            byte_len = ceil(total_nibbles / 2)
            kind = "SCOMP3" if base_kind == "S9" else "COMP3"
        elif usage_kw == "COMP":
            if base_kind == "X":
                raise Unsupported("PIC X with COMP is not supported")
            byte_len = _comp_bytes(display_len)
            kind = "SCOMP" if base_kind == "S9" else "COMP"
        else:  # DISPLAY
            byte_len = display_len
            kind = base_kind

        # Emit one or more fields
        base_name = "FILLER" if name == "FILLER" else name
        for i in range(1, occurs + 1):
            if occurs > 1:
                emit_name = f"{base_name}-{i}"
            elif base_name == "FILLER":
                filler_n += 1
                emit_name = "FILLER" if filler_n == 1 else f"FILLER-{filler_n}"
            else:
                emit_name = base_name

            fields.append(Field(emit_name, offset, byte_len, kind, decs))
            offset += byte_len

    return fields


@cache
def layout(file_key: str) -> tuple[Field, ...]:
    copybook, reclen, _ = FILES[file_key]
    fields = parse((CPY / f"{copybook}.cpy").read_text())
    total = sum(f.length for f in fields)
    if total != reclen:
        raise Unsupported(f"{copybook} is {total} bytes, expected {reclen}")
    return tuple(fields)
