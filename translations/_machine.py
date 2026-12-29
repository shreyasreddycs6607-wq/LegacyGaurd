"""What the translations made by runner/cobol2py.py share: COBOL's storage, moves, comparisons and calls, in Python.

A translated program keeps its records as bytes, laid out as in the original, because COBOL programs rename and overlay
the same bytes. w["WS-OPTION"] is one field of them; it compares and calculates the way GnuCOBOL does, which was tested
statement by statement (runner/cobol2py_check.py compares whole programs). CICS, DB2, IMS and MQ commands go to runner/region.py, the same stand-in
the original runs on: parity compares the programs, not the stand-in. No AI here.
"""
import datetime
import importlib
import re
from decimal import ROUND_DOWN, Decimal, localcontext, ROUND_HALF_UP
from functools import lru_cache

NEG = {c: i for i, c in enumerate(b"}JKLMNOPQR")}
POS = {c: i for i, c in enumerate(b"{ABCDEFGHI")}
SIGNS = {*NEG, *POS}
TODAY = datetime.date(2022, 7, 18)  # the date every run is pinned to
MAX_STEPS = 3_000_000               # fields looked up before a program counts as never ending


class GoTo(Exception):
    """GO TO a paragraph."""
    def __init__(self, to):
        self.to = to


class GoBack(Exception):
    """The program gives control back to its caller."""


class Fig:
    """A figurative constant: as many of its characters as the other side needs."""
    def __init__(self, text: str):
        self.raw = text.encode("latin-1")

    def fill(self, n: int) -> bytes:
        return (self.raw * (n // len(self.raw) + 1))[:n]

    def __eq__(self, other): return compare(self, other) == 0
    def __ne__(self, other): return compare(self, other) != 0
    __hash__ = None


SPACES, ZEROS, LOW_VALUES, HIGH_VALUES, QUOTES = Fig(" "), Fig("0"), Fig("\0"), Fig("\xff"), Fig('"')


class Num(int):
    """A numeric literal written with leading zeros, which count when it is used as text."""
    def __new__(cls, text: str):
        n = super().__new__(cls, text)
        n.text = text
        return n


# ── the data division ─────────────────────────────────────────────────────────

class Item:
    """One data item. kind: G group, X text, E edited, 9 display digits, B binary, N native binary, P packed."""
    __slots__ = ("name", "level", "kind", "size", "digits", "scale", "signed", "pic", "value", "children", "parent", "offset",
                 "times", "depends", "redefines", "just", "record", "external", "conditions", "strides", "section", "blank_zero")

    def __init__(self, level: int, name: str, parent, section: str):
        self.level, self.name, self.parent, self.section = level, name, parent, section
        self.kind, self.size, self.digits, self.scale, self.signed, self.pic = "G", 0, 0, 0, False, ""
        self.value, self.children, self.offset, self.times, self.depends = None, [], 0, 1, None
        self.redefines, self.just, self.external, self.conditions, self.strides = None, False, False, {}, ()
        self.record, self.blank_zero = self, False

    @property
    def numeric(self) -> bool:
        return self.kind in "9BNP"

    @property
    def tail(self) -> "Item | None":
        """The table at the end of this group whose number of rows, and so the size of the group, depends on a field."""
        last = self
        while last.kind == "G" and last.children:
            last = last.children[-1]
            if last.depends:
                return last
        return None


TOKEN = re.compile(r"""[XxGg]?'(?:[^']|'')*'|[Xx]?"(?:[^"]|"")*"|[^\s'"]+""")
USAGES = {"COMP": "B", "BINARY": "B", "COMP-4": "B", "COMP-5": "N", "COMP-3": "P", "PACKED-DECIMAL": "P", "DISPLAY": "", "POINTER": "N"}
FIGURATIVE = {"SPACE": SPACES, "SPACES": SPACES, "ZERO": ZEROS, "ZEROS": ZEROS, "ZEROES": ZEROS, "LOW-VALUE": LOW_VALUES,
              "LOW-VALUES": LOW_VALUES, "HIGH-VALUE": HIGH_VALUES, "HIGH-VALUES": HIGH_VALUES, "QUOTE": QUOTES, "QUOTES": QUOTES}


def literal(tok: str):
    if tok.upper() in FIGURATIVE:
        return FIGURATIVE[tok.upper()]
    if tok[0] in "Xx" and tok[1:2] in ("'", '"'):
        return bytes.fromhex(tok[2:-1]).decode("latin-1")
    if tok[0] in "'\"":
        return tok[1:-1].replace(tok[0] * 2, tok[0])
    return Decimal(tok) if "." in tok else int(tok) if len(tok.lstrip("+-")) == 1 or tok.lstrip("+-")[0] != "0" else Num(tok)


def _picture(item: Item, pic: str) -> None:
    full = re.sub(r"(.)\((\d+)\)", lambda m: m[1] * int(m[2]), pic.upper())
    item.pic = full
    if re.fullmatch(r"S?9*V?9*", full):
        body = full.lstrip("S").replace("V", "")
        item.kind, item.signed, item.digits, item.size = "9", full[0] == "S", len(body), len(body)
        item.scale = len(full.split("V")[1]) if "V" in full else 0
    elif re.fullmatch(r"[XA9]+", full):
        item.kind, item.size = "X", len(full)
    else:
        item.kind, item.size = "E", len(full.replace("V", ""))
        body = full[:-1] if _trailing_sign(full) else full
        item.scale = len(re.sub(r"[^9Z*+\-]", "", re.split(r"[.V]", body)[1])) if re.search(r"[.V]", body) else 0


def _trailing_sign(pic: str) -> bool:
    """One sign, at the end of the picture."""
    return pic[-1] in "+-" and len(re.findall(r"[+-]", pic)) == 1


class Layout:
    """The items of a DATA DIVISION, written as in COBOL: one item a line, after the name of its section."""

    def __init__(self, text: str):
        self.records: list[Item] = []
        self.names: dict[str, list[Item]] = {}
        self.conditions: dict[str, list[Item]] = {}
        self.indexes: dict[str, str] = {}
        section, last, stack = "", None, []
        for line in text.strip().split("\n"):
            line = line.strip()
            if line.endswith(":"):
                section, stack = line[:-1], []
                continue
            toks = TOKEN.findall(line)
            level = int(toks[0])
            if level == 88:
                self._condition(last, toks)
                continue
            while stack and stack[-1].level >= level:
                stack.pop()
            last = self._item(level, toks[1:], stack[-1] if stack and level not in (1, 77) else None, section)
            stack.append(last)
        for r in self.records:
            r.size = self._place(r, 0, r, ())
        for name in self.indexes:
            it = Item(77, name, None, "WORKING")
            it.kind, it.size, it.digits, it.signed, it.value = "N", 4, 9, True, 1
            self.records.append(it)
            self.names.setdefault(name, []).append(it)

    def _condition(self, item: Item, toks: list[str]) -> None:
        values, words = [], [t for t in toks[2:] if t.upper() not in ("VALUE", "VALUES", "IS", "ARE", ",")]
        i = 0
        while i < len(words):
            if words[i].upper() in ("THRU", "THROUGH"):
                values[-1] = (values[-1][0], literal(words[i + 1]))
                i += 1
            else:
                values.append((literal(words[i].rstrip(",")), None))
            i += 1
        item.conditions[toks[1].upper()] = values
        self.conditions.setdefault(toks[1].upper(), []).append(item)

    def _item(self, level: int, toks: list[str], parent, section: str) -> Item:
        named = toks and toks[0].upper() not in ("PIC", "PICTURE", "REDEFINES", "VALUE", "OCCURS", "FILLER")
        if toks and toks[0].upper() == "FILLER":
            toks = toks[1:]
        it = Item(level, toks.pop(0).upper() if named else "", parent, section)
        usage, i = None, 0
        while i < len(toks):
            t = toks[i].upper()
            nxt = lambda skip=(): next(j for j in range(i + 1, len(toks)) if toks[j].upper() not in skip)
            if t in ("PIC", "PICTURE"):
                i = nxt(("IS",))
                _picture(it, toks[i])
            elif t == "REDEFINES":
                i += 1
                it.redefines = toks[i].upper()
            elif t in USAGES:
                usage = USAGES[t]
                if t == "POINTER":
                    it.kind, it.digits = "9", 18
            elif t == "VALUE":
                i = nxt(("IS", "ALL"))
                it.value = Fig(literal(toks[i])) if "ALL" in map(str.upper, toks[:i]) and toks[i][0] in "'\"" else literal(toks[i])
            elif t == "OCCURS":
                i += 1
                it.times = int(toks[i])
                if i + 1 < len(toks) and toks[i + 1].upper() == "TO":
                    i += 2
                    it.times = int(toks[i])
            elif t == "DEPENDING":
                i = nxt(("ON",))
                it.depends = toks[i].upper()
                while i + 2 < len(toks) and toks[i + 1].upper() in ("OF", "IN"):
                    it.depends += f" OF {toks[i + 2].upper()}"
                    i += 2
            elif t == "INDEXED":
                i = nxt(("BY",))
                self.indexes[toks[i].upper()] = it.name
            elif t in ("JUST", "JUSTIFIED"):
                it.just = True
            elif t == "EXTERNAL":
                it.external = True
            i += 1
        if usage and it.kind == "9":
            it.kind = usage
            it.size = it.digits // 2 + 1 if usage == "P" else 2 if it.digits <= 4 else 4 if it.digits <= 9 else 8
        if parent:
            parent.children.append(it)
        else:
            self.records.append(it)
        if it.name:
            self.names.setdefault(it.name, []).append(it)
        return it

    def _place(self, it: Item, at: int, record: Item, strides: tuple) -> int:
        """Give the item and those inside it their offsets; returns the size of all its occurrences."""
        it.offset, it.record = at, record
        here = [it] if it.times > 1 or it.depends else []
        it.strides = (*strides, *here)
        if it.kind == "G":
            pos, starts = at, {}
            for c in it.children:
                start = starts[c.redefines] if c.redefines else pos
                starts[c.name] = start
                pos = max(pos, start + self._place(c, start, record, it.strides))
            it.size = pos - at
        return it.size * it.times

    def find(self, path: str, conditions: bool = False) -> Item:
        """The item called "A OF B OF C"."""
        names = path.upper().split(" OF ")
        found = [i for i in (self.conditions if conditions else self.names).get(names[0], ()) if self._inside(i, names[1:], conditions)]
        if not found:
            raise KeyError(path)
        return found[0]

    @staticmethod
    def _inside(it: Item, groups: list[str], itself: bool) -> bool:
        up = it if itself else it.parent
        for g in groups:
            while up and up.name != g:
                up = up.parent
            if not up:
                return False
            up = up.parent
        return True


@lru_cache(maxsize=64)
def layout(text: str) -> Layout:
    return Layout(text)


# ── one field ─────────────────────────────────────────────────────────────────

class Ref:
    """A field in storage. It compares, and takes part in arithmetic, like the COBOL item it is."""
    __slots__ = ("buf", "at", "size", "item")

    def __init__(self, buf: bytearray, at: int, size: int, item: Item | None):
        self.buf, self.at, self.size, self.item = buf, at, size, item  # item None: a part of a field, always text

    @property
    def kind(self) -> str:
        return self.item.kind if self.item else "X"

    @property
    def numeric(self) -> bool:
        return self.item is not None and self.item.numeric

    @property
    def raw(self) -> bytes:
        return bytes(self.buf[self.at:self.at + self.size])

    @raw.setter
    def raw(self, value: bytes) -> None:
        self.buf[self.at:self.at + self.size] = value[:self.size].ljust(self.size)

    def part(self, start, length=None) -> "Ref":
        """Reference modification, X(start:length). Positions count from 1."""
        start = int(number(start))
        return Ref(self.buf, self.at + start - 1, max(0, self.size - start + 1 if length is None else int(number(length))), None)

    # numbers
    @property
    def unscaled(self) -> int:
        raw, it = self.raw, self.item
        if it.kind in "BN":
            return int.from_bytes(raw, "big" if it.kind == "B" else "little", signed=it.signed)
        if it.kind == "P":
            nibbles = [n for b in raw for n in (b >> 4, b & 15)]
            n = 0
            for d in nibbles[:-1]:
                n = n * 10 + d
            return -n if nibbles[-1] == 13 else n
        n = 0
        for b in self.chars:
            n = n * 10 + b - 48
        return -n if self.negative else n

    @property
    def negative(self) -> bool:
        """Whether a DISPLAY or packed number carries a minus sign, whatever its other bytes are."""
        if self.item.kind == "P":
            return self.buf[self.at + self.size - 1] & 15 == 13
        return self.item.signed and self.buf[self.at + self.size - 1] in NEG

    @property
    def chars(self) -> bytes:
        """The digits of a DISPLAY or packed number without its sign, whatever its bytes are. A last DISPLAY byte that is
        no sign counts as the digit in its low half, or 0; a space stays one."""
        raw = self.raw
        if self.item.kind == "P":
            return bytes(48 + n for b in raw for n in (b >> 4, b & 15))[:-1][-self.item.digits:]
        if not self.item.signed or raw[-1] == 32:
            return raw
        low = raw[-1] & 15 if raw[-1] & 15 < 10 else 0
        return raw[:-1] + bytes([48 + NEG.get(raw[-1], POS.get(raw[-1], low))])

    def settle(self) -> None:
        """GnuCOBOL takes the sign out of a DISPLAY number to read it and puts it back after: a byte that was no sign is one
        from then on. Comparing two numbers, IS NUMERIC and a move to a field of the same shape leave it alone."""
        if self.kind == "9" and self.item.signed and self.buf[self.at + self.size - 1] not in SIGNS:
            digit = self.chars[-1]
            self.buf[self.at + self.size - 1] = b"{ABCDEFGHI"[digit - 48 if digit != 32 else 0]

    @property
    def calculated(self) -> int:
        """The number as arithmetic sees it. Bytes that are not digits can take it below zero, and 64 bits then wrap around.
        The spare half byte in front of a packed number with an even number of digits does not count."""
        if self.item.kind == "P" and self.item.digits % 2 == 0:
            n = self.unscaled
            pad = (self.buf[self.at] >> 4) * 10 ** self.item.digits
            return n + pad if self.negative else n - pad
        if self.item.kind != "9":
            return self.unscaled
        n = 0
        for b in self.chars.lstrip(b" 0") or self.chars[-1:]:
            n = n * 10 + b - 48
        self.settle()
        n = n % (1 << 64) if n < 0 else n
        return -n if self.negative else n

    def store_unscaled(self, n: int, negative: bool | None = None) -> None:
        it = self.item
        negative = n < 0 if negative is None else negative
        n = abs(n)
        if it.kind in "BN":  # a number too long for the field keeps its low bits, as with -std=ibm
            bits = 8 * self.size
            n = (-n if negative and it.signed else n) % (1 << bits)
            self.raw = n.to_bytes(self.size, "big" if it.kind == "B" else "little")
            return
        text = str(n % 10 ** it.digits).rjust(it.digits, "0")
        if it.kind == "P":
            code = "D" if negative and it.signed else "C" if it.signed else "F"
            self.raw = bytes.fromhex((text + code).rjust(2 * self.size, "0"))
            return
        out = bytearray(text.encode())
        if it.signed:
            out[-1] = (b"}JKLMNOPQR" if negative else b"{ABCDEFGHI")[out[-1] - 48]
        self.raw = bytes(out)

    @property
    def text(self) -> bytes:
        """The bytes of the field when it is used as text: the digits of a number, without its sign."""
        if not self.numeric:
            return self.raw
        it = self.item
        if it.kind in "9P":
            text = self.chars
            self.settle()
            return text
        return str(abs(self.unscaled) % 10 ** it.digits).rjust(it.digits, "0").encode()

    def shown(self) -> str:
        """The field as DISPLAY prints it."""
        it = self.item
        if not self.numeric:
            return self.raw.decode("latin-1")
        if it.kind == "9":
            return self.text.decode("latin-1") + (("-" if self.raw[-1] in NEG else "+") if it.signed else "")
        n = self.unscaled
        width = it.digits if it.kind == "P" else {2: 5, 4: 10, 8: 19}[self.size]
        return (("-" if n < 0 else "+") if it.signed else "") + str(abs(n)).rjust(width, "0")

    # tests
    def is_numeric(self) -> bool:
        raw, it = self.raw, self.item
        if it is None or not it.numeric:
            return raw.isdigit()
        if it.kind == "9":
            return (raw[:-1].isdigit() or self.size == 1) and (raw[-1:].isdigit() or (it.signed and (raw[-1] in NEG or raw[-1] in POS)))
        if it.kind == "P":
            digits = raw.hex()
            return digits[:-1].isdigit() and digits[-1] in ("cd" if it.signed else "f")
        return True

    def is_alphabetic(self) -> bool:
        return all(chr(b).isalpha() and b < 128 or b == 32 for b in self.raw)

    def __str__(self): return self.raw.decode("latin-1")
    def __eq__(self, other): return compare(self, other) == 0
    def __ne__(self, other): return compare(self, other) != 0
    def __lt__(self, other): return compare(self, other) < 0
    def __le__(self, other): return compare(self, other) <= 0
    def __gt__(self, other): return compare(self, other) > 0
    def __ge__(self, other): return compare(self, other) >= 0
    def __add__(self, other): return number(self) + number(other)
    def __sub__(self, other): return number(self) - number(other)
    def __mul__(self, other): return number(self) * number(other)
    def __radd__(self, other): return number(other) + number(self)
    def __rsub__(self, other): return number(other) - number(self)
    def __rmul__(self, other): return number(other) * number(self)
    def __neg__(self): return -number(self)
    __hash__ = None


def number(x):
    if isinstance(x, Ref):
        if not x.numeric:
            return _text_number(x.raw)
        return Decimal(x.calculated).scaleb(-x.item.scale) if x.item.scale else x.calculated
    return 0 if isinstance(x, Fig) else x


def value_of(x):
    """The whole number a comparison and ADD see: every half byte as it is, where a calculation differs (Ref.calculated)."""
    return x.unscaled if isinstance(x, Ref) and x.numeric and not x.item.scale else number(x)


def _scale(x) -> int:
    return x.item.scale if isinstance(x, Ref) else 0


def _is_number(x) -> bool:
    return x.numeric if isinstance(x, Ref) else isinstance(x, (int, Decimal))


def _bytes(x) -> bytes:
    if isinstance(x, Ref):
        return x.text
    if isinstance(x, (int, Decimal)):
        return getattr(x, "text", str(abs(x)).replace(".", "")).lstrip("+-").encode()
    return x if isinstance(x, bytes) else x.encode("latin-1")


def compare(a, b) -> int:
    """-1, 0 or 1. Two numbers compare by value; anything else as text, the shorter side filled up with spaces."""
    if isinstance(a, Fig) and not isinstance(b, Fig):
        return -compare(b, a)
    if isinstance(b, Fig):
        if b is ZEROS and _is_number(a):
            a, b = value_of(a), 0
        else:
            a = a.raw if isinstance(a, Fig) or (isinstance(a, Ref) and a.kind != "9") else _bytes(a)
            b = b.fill(len(a))
    elif _is_number(a) and _is_number(b):
        a, b = (value_of(a), value_of(b)) if not _scale(a) and not _scale(b) else (number(a), number(b))
    else:
        a, b = _bytes(a), _bytes(b)
        n = max(len(a), len(b))
        a, b = a.ljust(n), b.ljust(n)
    return (a > b) - (a < b)


# ── MOVE and the statements that store ────────────────────────────────────────

def _digits(raw: bytes, digits: int, scale: int) -> tuple[int, bool]:
    """(unscaled number, negative) of text moved to a number, the way cob_move does it. Text that is not one gives 0, but
    only the part it reads counts: it skips to the digits that fit, and stops as soon as the number is full."""
    s = raw.decode("latin-1").lstrip(" \t\n\r\f\v")
    negative = s[:1] == "-"
    s = s[1:] if s[:1] in ("+", "-") else s
    whole, fraction, dots = "", "", 0
    before = sum("0" <= c <= "9" for c in s.split(".")[0])
    skip = max(0, before - (digits - scale))
    before -= skip
    for c in s:
        if len(whole) >= before and len(fraction) >= scale:
            break
        if skip:
            skip -= "0" <= c <= "9"
        elif "0" <= c <= "9":
            if dots:
                fraction += c
            else:
                whole += c
        elif c == ".":
            dots += 1
            if dots > 1:
                return 0, False
        elif c not in " \t\n\r\f\v,":
            return 0, False
    return int((whole + fraction[:scale].ljust(scale, "0")) or 0), negative


def _text_number(raw: bytes) -> Decimal | int:
    """Text used as a number anywhere but in a DISPLAY field: GnuCOBOL reads it into 38 digits, half of them decimals."""
    n, negative = _digits(raw, 38, 19)
    n = Decimal(-n if negative else n).scaleb(-19)
    return int(n) if n == int(n) else n


def _edit(value, item: Item) -> bytes:
    """A number through an edited picture: Z, 9, floating + and -, a fixed sign, comma and point."""
    pic, scale = item.pic, item.scale
    signs = [c for c in pic if c in "+-"]
    trailing = _trailing_sign(pic)
    pic = pic[:-1] if trailing else pic
    floating = len(signs) > 1
    places = sum(c in "9Z*+-" for c in pic)  # the place of the sign takes a digit too, which is not shown
    if isinstance(value, Ref) and value.numeric and value.kind in "9P":  # character by character, whatever the bytes are
        text, shift, negative = value.text.decode("latin-1"), scale - value.item.scale, value.negative
        text = (text + "0" * shift if shift >= 0 else text[:shift]).rjust(places, "0")[-places:]
    else:
        value = number(value)
        text = str(int(abs(Decimal(value)).scaleb(scale).to_integral_value(ROUND_DOWN)) % 10 ** places).rjust(places, "0")
        negative = value < 0
    negative = negative and text.strip("0") != ""
    sign = "-" if negative else "+" if "+" in signs else " "
    out, i, started, seen_sign = [], 0, False, False
    for c in pic:
        if c in "+-":
            d, i = text[i], i + 1
            started = started or d != "0"
            out.append(d if started and seen_sign else " " if floating else sign)
            seen_sign = True
        elif c in "Z9*":
            d, i = text[i], i + 1
            started = started or d != "0" or c == "9"
            out.append(d if started else " ")
        elif c == ",":
            out.append("," if started else " ")
        elif c == ".":
            started = True
            out.append(".")
        else:
            out.append(" " if c == "B" else c)
    if "." in pic:
        point = pic.index(".") + 1
        out[point:] = ["0" if c in " ." or c > "9" else c for c in out[point:]]
    if floating:
        out[max(i for i, c in enumerate(out) if c == " ")] = sign
    if trailing:
        out.append(sign)
    return "".join(out).encode("latin-1")


def _put(ref: Ref, raw: bytes) -> None:
    just = ref.item is not None and ref.item.just
    ref.raw = raw[-ref.size:].rjust(ref.size) if just and ref.size else raw


def move(value, *targets: Ref) -> None:
    """MOVE value TO targets."""
    for t in targets:
        if isinstance(value, Fig):
            if value is ZEROS and t.numeric:
                t.store_unscaled(0)
            elif value is ZEROS and t.kind == "E":
                t.raw = _edit(0, t.item)
            else:
                t.raw = value.fill(t.size)
        elif t.kind == "G" or (isinstance(value, Ref) and value.kind == "G"):
            _put(t, value.raw if isinstance(value, Ref) else _bytes(value))
        elif t.numeric:
            store_moved(value, t)
        elif t.kind == "E":
            if not _is_number(value):
                value = _text_number(_bytes(value))
            t.raw = _edit(value, t.item)
        else:
            _put(t, _bytes(value))


def store_moved(value, t: Ref) -> None:
    it = t.item
    kind = value.kind if isinstance(value, Ref) and value.numeric else ""
    same = kind and (it.digits, it.scale, it.signed) == (value.item.digits, value.item.scale, value.item.signed)
    if same and kind == it.kind:
        t.raw = value.raw
    elif kind and kind in "9P" and it.kind == "9":  # digit for digit, whatever the bytes are
        text, shift = value.text, it.scale - value.item.scale
        text = text + b"0" * shift if shift >= 0 else text[:shift]
        text = text[-it.digits:].rjust(it.digits, b"0")
        text, negative = text.replace(b" ", b"0"), value.negative
        if it.signed:
            digit = text[-1] - 48 if 48 <= text[-1] < 58 else 0
            text = text[:-1] + bytes([(b"}JKLMNOPQR" if negative else b"{ABCDEFGHI")[digit]])
        t.raw = text
    elif kind == "9" and it.kind == "P":
        text, shift = value.text, it.scale - value.item.scale
        text = (text + b"0" * shift if shift >= 0 else text[:shift])[-it.digits:].rjust(it.digits, b"0")
        out, at = bytearray(t.size), 2 * t.size - 1 - it.digits
        for i, c in enumerate(text, at):  # a byte that is no digit spills into the half beside it
            d = 0 if c == 32 else c - 48
            out[i // 2] |= d & 255 if i % 2 else d << 4 & 255
        out[-1] = out[-1] & 240 | (13 if value.negative and it.signed else 12 if it.signed else 15)
        t.raw = bytes(out)
    elif kind == "9" and it.kind in "BN":
        n, shift = 0, it.scale - value.item.scale
        text = value.text
        text = text + b"0" * shift if shift >= 0 else text[:shift]
        for c in text:
            n = n * 10 + c - 48
        n = -n if value.negative and it.signed else n
        t.raw = (n % (1 << 8 * t.size)).to_bytes(t.size, "big" if it.kind == "B" else "little")
    elif _is_number(value):
        store(value, t)
    elif it.kind != "9":
        store(_text_number(_bytes(value)), t)
    else:
        n, negative = _digits(_bytes(value), it.digits, it.scale)
        t.store_unscaled(n, negative)


def store(value, *targets: Ref) -> None:
    """Keep the result of a calculation. No ROUNDED: decimals that do not fit are cut off, and so are high digits."""
    n = number(value)
    n = Decimal(n) if isinstance(n, float) else n  # a division of two whole numbers
    for t in targets:
        if t.numeric:
            t.store_unscaled(int(Decimal(n).scaleb(t.item.scale).to_integral_value(ROUND_DOWN)) if t.item.scale or isinstance(n, Decimal) else n)
        else:
            move(n, t)


def rounded(value, *targets: Ref) -> None:
    """ROUNDED: the first digit that does not fit rounds the one before it, away from zero from 5 up."""
    n = number(value)
    for t in targets:
        store(Decimal(str(n)).quantize(Decimal(1).scaleb(-t.item.scale), ROUND_HALF_UP), t)


def quotient(value, by, *targets: Ref, rounded_up: bool = False) -> None:
    """DIVIDE without a remainder. A division by zero leaves the targets as they are."""
    a, b = number(value), number(by)
    if b:
        (rounded if rounded_up else store)(Decimal(str(a)) / Decimal(str(b)), *targets)


def add(value, *targets: Ref) -> None:
    for t in targets:
        store((value_of(t) if t.kind == "P" else number(t)) + value_of(value), t)


def subtract(value, *targets: Ref) -> None:
    for t in targets:
        store((value_of(t) if t.kind == "P" else number(t)) - value_of(value), t)


def divide(value, by, quotient: Ref, remainder: Ref) -> None:
    """DIVIDE value BY by GIVING quotient REMAINDER remainder."""
    a, b = number(value), number(by)
    if not b:
        return
    q = (Decimal(a) / Decimal(b)).quantize(Decimal(1).scaleb(-quotient.item.scale), ROUND_DOWN)
    store(q, quotient)
    store(a - q * b, remainder)


def initialize(*targets: Ref, only: str = "") -> None:
    """INITIALIZE: numbers become zero and text spaces. FILLER and items that REDEFINE others are left alone.
    only="NUMERIC": REPLACING NUMERIC BY ZEROES, which changes nothing else."""
    for t in targets:
        if t.item is None:
            t.raw = b""
        else:
            _initialize(t.buf, t.at, t.item, only)


def _initialize(buf: bytearray, at: int, it: Item, only: str) -> None:
    if it.kind != "G":
        ref = Ref(buf, at, it.size, it)
        if it.numeric or not only:
            move(ZEROS if it.numeric or it.kind == "E" else SPACES, ref)
        return
    for c in it.children:
        if c.redefines or (not c.name and c.kind != "G"):
            continue
        for k in range(c.times):
            _initialize(buf, at + c.offset - it.offset + k * c.size, c, only)


# ── STRING, UNSTRING, INSPECT and the functions ───────────────────────────────

def string_into(target: Ref, *parts, pointer: Ref | None = None) -> None:
    """STRING: each part is a value, or (value, what it stops at). The rest of the target keeps what it held."""
    at = int(number(pointer)) - 1 if pointer is not None else 0
    for p in parts:
        value, stop = p if isinstance(p, tuple) else (p, None)
        raw = value.raw if isinstance(value, (Ref, Fig)) else _bytes(value)
        if stop is not None:
            raw = raw.split(stop.raw if isinstance(stop, (Ref, Fig)) else _bytes(stop))[0]
        room = target.size - at
        if room <= 0 and raw:
            break
        raw = raw[:room]
        target.buf[target.at + at:target.at + at + len(raw)] = raw
        at += len(raw)
    if pointer is not None:
        store(at + 1, pointer)


def unstring(source: Ref, delimiter: str, *targets: Ref) -> None:
    """UNSTRING source DELIMITED BY delimiter INTO targets. Targets with nothing left for them keep their value."""
    rest, delim = source.raw, _bytes(delimiter)
    if not rest:
        return
    for t in targets:
        piece, found, rest = rest.partition(delim)
        move(piece.decode("latin-1"), t)
        if not found or not rest:
            break


def replace(target: Ref, *pairs, others=None) -> None:
    """INSPECT target REPLACING ALL a BY b ..., and CHARACTERS BY others."""
    raw, out, i = target.raw, bytearray(), 0
    pairs = [(a.raw if isinstance(a, Fig) else _bytes(a), b) for a, b in pairs]
    pairs = [(a, b.fill(len(a)) if isinstance(b, Fig) else _bytes(b)) for a, b in pairs]
    while i < len(raw):
        for a, b in pairs:
            if raw.startswith(a, i):
                out += b
                i += len(a)
                break
        else:
            out += _bytes(others) if others is not None else raw[i:i + 1]
            i += 1
    target.raw = bytes(out)


def convert(target: Ref, old, new) -> None:
    """INSPECT target CONVERTING old TO new, character for character."""
    old = _bytes(old)
    table = dict(reversed(list(zip(old, new.fill(len(old)) if isinstance(new, Fig) else _bytes(new)))))
    target.raw = bytes(table.get(b, b) for b in target.raw)


def tally(source: Ref, *counts) -> None:
    """INSPECT source TALLYING counter FOR ALL values: each character counts once, for the first counter that wants it."""
    wants = [(c, [v.raw if isinstance(v, Fig) else _bytes(v) for v in values]) for c, values in counts]
    raw, i = source.raw, 0
    while i < len(raw):
        for counter, values in wants:
            hit = next((v for v in values if raw.startswith(v, i)), None)
            if hit:
                add(1, counter)
                i += len(hit)
                break
        else:
            i += 1


def trim(x) -> str:
    return _bytes(x).decode("latin-1").strip(" ")


def upper(x) -> str:
    return re.sub("[a-z]+", lambda m: m[0].upper(), _bytes(x).decode("latin-1"))


def lower(x) -> str:
    return re.sub("[A-Z]+", lambda m: m[0].lower(), _bytes(x).decode("latin-1"))


def part(text: str, start, length) -> str:
    """Reference modification of what a function gives."""
    return text[int(number(start)) - 1:][:int(number(length))]


def mod(a, b) -> int:
    return int(number(a)) % int(number(b))


def length(x) -> int:
    return x.size if isinstance(x, Ref) else len(_bytes(x))


def current_date() -> str:
    """The run starts at midnight of the pinned day. The hundredths of a second are the machine's own clock."""
    return f"{TODAY:%Y%m%d}000000{datetime.datetime.now().microsecond // 10000:02}+0000"


def _numval(x, money: bool) -> Decimal | None:
    s = _bytes(x).decode("latin-1").strip(" ")
    sign = r"([+-])? *" + (r"\$? *" if money else "")
    m = re.fullmatch(sign + (r"([\d,]*)(\.\d*)?" if money else r"(\d*)(\.\d*)?") + r" *([+-]|CR|DB)?", s, re.I)
    if not m or not re.search(r"\d", s) or (m[1] and m[4]):
        return None
    n = Decimal((m[2].replace(",", "") or "0") + (m[3] or "").rstrip("."))
    return -n if "-" in (m[1], m[4]) or (m[4] or "").upper() in ("CR", "DB") else n


def numval(x): return _numval(x, False) or Decimal(0)
def numval_c(x): return _numval(x, True) or Decimal(0)
def test_numval(x) -> int: return 0 if _numval(x, False) is not None else 1
def test_numval_c(x) -> int: return 0 if _numval(x, True) is not None else 1


def integer_of_date(x) -> int:
    n = int(number(x))
    try:
        return (datetime.date(n // 10000, n // 100 % 100, n % 100) - datetime.date(1600, 12, 31)).days
    except ValueError:
        return 0


def date_of_integer(n) -> int:
    return int(f"{datetime.date(1600, 12, 31) + datetime.timedelta(days=int(number(n))):%Y%m%d}")


# ── a program and its run ─────────────────────────────────────────────────────

class Program:
    def __init__(self, name: str, data: str, paragraphs: list, using: tuple = (), files: dict | None = None):
        """using: the records its caller hands over. files: FD name -> (DD name, record, status field, the key it is read by
        when it is not read in order, the field with a record's length when that varies)."""
        self.name, self.data, self.paragraphs, self.using = name, data, paragraphs, using
        self.files = {fd: (*f, "", "")[:5] for fd, f in (files or {}).items()}
        self.order = {p: i for i, p in enumerate(paragraphs)}


SPECIAL = "WORKING:\n01 RETURN-CODE PIC S9(9) COMP-5 VALUE 0 EXTERNAL"


class Machine:
    """One program in storage. w["A OF B", i] is a field, w.on("X") and w.set("X") are its condition names."""

    def __init__(self, program: Program, session: "Session"):
        self.program, self.session = program, session
        self.layout = layout(program.data)
        self.records: dict[int, tuple[bytearray, int]] = {}
        self.known: dict[str, Item] = {}
        for r in self.layout.records:
            if r.section == "LINKAGE":
                continue
            if r.redefines:
                base = next(x for x in self.layout.records if x.name == r.redefines)
                self.records[id(r)] = self.records[id(base)]
                continue
            shared = session.external.get(r.name) if r.external else None
            buf = shared if shared is not None else bytearray((b"\0" if r.section == "FILE" else b" ") * max(r.size * r.times, 1))
            if r.external:
                session.external[r.name] = buf
            self.records[id(r)] = (buf, 0)
            if shared is None:
                self._values(buf, r, 0)

    def _values(self, buf: bytearray, it: Item, shift: int) -> None:
        for k in range(it.times):
            if it.value is not None:
                move(it.value, Ref(buf, it.offset + shift + k * it.size, it.size, it))
            else:
                for c in it.children:
                    if not c.redefines:
                        self._values(buf, c, shift + k * it.size)

    # fields
    def __getitem__(self, key) -> Ref:
        name, subs = (key[0], key[1:]) if isinstance(key, tuple) else (key, ())
        self.session.step()
        it = self.known.get(name)
        if it is None:
            it = self.known[name] = SPECIAL_ITEM if name == "RETURN-CODE" else self.layout.find(name)
        if it.record is SPECIAL_ITEM:
            return Ref(self.session.external["RETURN-CODE"], 0, 4, it)
        return self._ref(it, subs)

    def _ref(self, it: Item, subs) -> Ref:
        buf, base = self.records[id(it.record)]
        at = base + it.offset
        for s, table in zip(subs, it.strides):
            at += (int(number(s)) - 1) * table.size
        size = it.size
        if last := it.tail:
            size = last.offset - it.offset + last.size * int(number(self[last.depends]))
        return Ref(buf, at, size, it)

    def on(self, condition: str, *subs) -> bool:
        """Is this condition name (88 level) true?"""
        it = self.layout.find(condition, conditions=True)
        self.session.step()
        ref = self._ref(it, subs)
        return any(ref == low if high is None else ref >= low and ref <= high for low, high in it.conditions[condition.split(" OF ")[0]])

    def set(self, condition: str, *subs) -> None:
        """SET condition TO TRUE."""
        it = self.layout.find(condition, conditions=True)
        move(it.conditions[condition.split(" OF ")[0]][0][0], self._ref(it, subs))

    # control
    def perform(self, first, last=None) -> None:
        """PERFORM first THRU last. A GO TO inside goes on from that paragraph, until last ends."""
        order, paragraphs = self.program.order, self.program.paragraphs
        i, end = order[first], order[last or first]
        while True:
            self.session.step()
            try:
                paragraphs[i](self)
                if i == end:
                    return
                i += 1
            except GoTo as g:
                i = order[g.to]
            if i >= len(paragraphs):
                raise GoBack

    def start(self, args: list[Ref]) -> None:
        """Run the program from its first paragraph, with the records its caller gives it."""
        for name, a in zip(self.program.using, args):
            self.records[id(self.layout.find(name))] = (a.buf, a.at)
        try:
            self.perform(self.program.paragraphs[0], self.program.paragraphs[-1])
        except GoBack:
            pass

    def call(self, name, *args) -> None:
        self.session.call(str(name).strip(), list(args), None)

    def exec(self, command: str, *args) -> None:
        """An EXEC CICS, SQL or DLI command, by the program and line it is on. LG-ACT says what comes next."""
        self.session.call("LGEXEC", [command, *args], self["LG-ACT"])

    def display(self, *values) -> None:
        self.session.lines.append("".join(v.shown() if isinstance(v, Ref) else v.raw.decode("latin-1") if isinstance(v, Fig)
                                          else getattr(v, "text", str(v)) for v in values))

    def accept(self, target: Ref, source: str) -> None:
        if source == "SYSIN":
            move(self.session.sysin.pop(0) if self.session.sysin else "", target)
        else:
            move(today(source), target)

    def abend(self, *code) -> None:
        """CEE3ABD, as runner/harness/CEE3ABD.cob stands in for it. The program ends."""
        self.display("CEE3ABD: ABEND CODE " + f"{code[0].unscaled:+010}" if code else "CEE3ABD: ABEND (NO CODE GIVEN)")
        move(16, self["RETURN-CODE"])
        raise GoBack

    # files
    def _file(self, fd: str, status: str) -> None:
        name = self.program.files[fd][2]
        if name:
            move(status, self[name])

    def open(self, fd: str, mode: str) -> None:
        self._file(fd, self.session.open(self.program.files[fd][0], mode))

    def read(self, fd: str, into: Ref | None = None) -> bool:
        """True when there was a record."""
        return self._got(fd, *self.session.read(self.program.files[fd][0]), into)

    def find(self, fd: str, into: Ref | None = None) -> bool:
        """READ by key. True when there was such a record."""
        dd, _, _, key, _ = self.program.files[fd]
        return self._got(fd, *self.session.find(dd, self[key].raw), into)

    def _got(self, fd: str, status: str, row, into: Ref | None) -> bool:
        record = self.program.files[fd][1]
        if row is not None:
            self[record].raw = row
            if into is not None:
                move(self[record], into)
        self._file(fd, status)
        return row is not None

    def write(self, fd: str) -> bool:
        dd, record, _, _, size = self.program.files[fd]
        status = self.session.write(dd, self[record].raw[:int(number(self[size]))] if size else self[record].raw)
        self._file(fd, status)
        return status == "00"

    def rewrite(self, fd: str) -> bool:
        dd, record, _, _, _ = self.program.files[fd]
        status = self.session.rewrite(dd, self[record].raw)
        self._file(fd, status)
        return status == "00"

    def close(self, fd: str) -> None:
        self._file(fd, self.session.close(self.program.files[fd][0]))


SPECIAL_ITEM = layout(SPECIAL).records[0]


# LGDRV.cob, the driver the original runs under, in the same words
DRIVER = """WORKING:
01 LG-VERB PIC X(5) VALUE 'START'
01 LG-PGM PIC X(8)
01 LG-NEXT PIC S9(9) COMP VALUE 0
01 LG-RC PIC S9(9) COMP VALUE 0
01 LG-AREA PIC X(32767)
01 LG-PCB1 PIC X(400)
01 LG-PCB2 PIC X(400)
01 LG-PCB3 PIC X(400)
01 DFHEIBLK EXTERNAL
05 EIBTIME PIC S9(7) COMP-3
05 EIBDATE PIC S9(7) COMP-3
05 EIBTRNID PIC X(4)
05 EIBCALEN PIC S9(4) COMP
05 EIBAID PIC X
05 EIBRESP PIC S9(8) COMP
05 EIBRESP2 PIC S9(8) COMP
05 DIBSTAT PIC X(2)
05 LG-ACT PIC S9(9) COMP"""
KIND = {"9": 0x10, "B": 0x11, "N": 0x1B, "P": 0x12, "E": 0x24, "G": 0x01, "X": 0x21}


class Session:
    """One test: the stand-in's data, the files, and what the programs of the run share."""

    def __init__(self, program: Program, files: dict):
        from runner import programs, region
        from runner.paths import MISSING
        self.program, self.p = program, programs.spec(program.name)
        files, self.MISSING = files or {}, MISSING
        given = lambda k: files[k] if files.get(k) is not None else programs.sample_records(program.name, k)
        held = [f for f in self.p.files if f.org in region.ORGS]
        keys = [f.key for f in held if f.is_input or files.get(f.key) == MISSING] + [x for x in self.p.extras if x != "SYSIN"]
        self.region = region.Region(self.p, {k: given(k) for k in keys}) if self.p.entry == "region" else None
        self.external = {"RETURN-CODE": bytearray(4)}
        self.steps, self.lines, self.loaded = 0, [], {}
        sysin = given("SYSIN") if "SYSIN" in self.p.extras else []
        self.sysin = [] if sysin == MISSING else list(sysin)
        self.absent = {f.key for f in self.p.files if files.get(f.key) == MISSING}
        ours = [f for f in self.p.files if f not in held and f.key not in self.absent]
        self.data = {f.key: [r.ljust(f.reclen)[:f.reclen].encode("latin-1") for r in given(f.key)] for f in ours if f.is_input}
        self.keys = {f.key: slice(f.key_span[0], sum(f.key_span)) for f in ours if f.org == "INDEXED" and f.key_span}
        self.indexed: dict[str, dict] = {dd: {} for dd in self.keys}  # key -> record; the first record with a key counts
        for dd, rows in self.indexed.items():
            for r in self.data.get(dd, []):
                rows.setdefault(r[self.keys[dd]], r)
        self.written = {f.key: [] for f in ours if f.is_output}
        self.calls = given("CALLS") if "CALLS" in self.p.extras else []
        self.results: list[str] = []
        self.reading: dict[str, list | None] = {}

    def step(self) -> None:
        self.steps += 1
        if self.steps > MAX_STEPS:
            raise TimeoutError("The program does not end.")

    # files
    def open(self, dd: str, mode: str) -> str:
        if dd in self.absent:
            return "30" if mode == "OUTPUT" else "35"
        rows = self.indexed.get(dd)
        self.reading[dd] = None if mode == "OUTPUT" else [rows[k] for k in sorted(rows)] if rows is not None else list(self.data[dd])
        return "00"

    def find(self, dd: str, key: bytes):
        if dd not in self.reading:
            return "47", None
        row = self.indexed[dd].get(key)
        return ("23", None) if row is None else ("00", row)

    def read(self, dd: str):
        if dd not in self.reading:
            return "47", None
        rows = self.reading[dd]
        return ("00", rows.pop(0)) if rows else ("10", None)

    def write(self, dd: str, raw: bytes) -> str:
        if dd not in self.reading:
            return "48"
        if dd in self.keys:
            if raw[self.keys[dd]] in self.indexed[dd]:
                return "22"
            self.indexed[dd][raw[self.keys[dd]]] = raw
        else:
            self.written[dd].append(raw.decode("latin-1"))
        return "00"

    def rewrite(self, dd: str, raw: bytes) -> str:
        if dd not in self.reading:
            return "49"
        if raw[self.keys[dd]] not in self.indexed[dd]:
            return "23"
        self.indexed[dd][raw[self.keys[dd]]] = raw
        return "00"

    def called(self, code: int, result: str) -> None:
        """One call of a program that is called for each line of CALLS (runner/harness/DRVDTC.cob)."""
        self.lines.append(f"{self.program.name} RC {code:+010}: {result}")
        self.results.append(result)

    def result(self, code: int) -> dict:
        """What the test gives, when the run ended with this return code."""
        if self.p.entry == "call":
            missing = self.calls == self.MISSING
            return {"rc": 12, "stdout": "DRVDTC: CANNOT OPEN CALLS, STATUS 35", "RESULTS": []} if missing else \
                {"rc": 0, "stdout": "\n".join(self.lines), "RESULTS": self.results}
        return {"rc": code & 255, "stdout": "\n".join(self.lines), **self.outputs()}

    def outputs(self) -> dict[str, list[str]]:
        rows = {dd: [self.indexed[dd][k].decode("latin-1") for k in sorted(self.indexed[dd])] for dd in self.keys if dd in self.written}
        return {**self.written, **rows, **(self.region.outputs() if self.region else {})}

    def close(self, dd: str) -> str:
        return "00" if self.reading.pop(dd, 0) != 0 else "42"

    # calls
    def machine(self, name: str) -> Machine:
        """A called program keeps its storage from one call to the next."""
        if name not in self.loaded:
            from runner.programs import SUBROUTINE_OF
            folder = "by_rule." if name in SUBROUTINE_OF else ""
            self.loaded[name] = Machine(importlib.import_module(f"translations.{folder}{name.lower()}").PROGRAM, self)
        return self.loaded[name]

    def call(self, name: str, args: list, returning: Ref | None) -> None:
        if name == "CSUTLDTC":
            return self._date_check(*args)
        if name in SERVICES:
            for n, raw in SERVICES[name](*[a.raw for a in args]).items():
                args[n - 1].buf[args[n - 1].at:args[n - 1].at + len(raw)] = raw
            return None
        if name not in ("LGEXEC", "CBLTDLI", "DSNTIAC", "MQOPEN", "MQGET", "MQPUT", "MQPUT1", "MQCLOSE"):
            return self.machine(name).start(args)
        act, put = self.region.answer(name, [_param(a) for a in args])
        for n, value in put.items():
            a = args[n - 1]
            if not isinstance(a, Ref):
                continue
            if isinstance(value, int):
                a.store_unscaled(value) if a.numeric else move(value, a)
            else:
                raw = value if isinstance(value, bytes) else value.encode("latin-1")
                a.buf[a.at:a.at + min(len(raw), a.size)] = raw[:a.size]
        if returning is not None:
            store(act, returning)

    def _date_check(self, date: Ref, mask: Ref, result: Ref) -> None:
        from translations import csutldtc
        r = csutldtc.run({"CALLS": [str(date)[:10].ljust(10) + str(mask)[:10].ljust(10)]})
        Ref(result.buf, result.at, 80, None).raw = r["RESULTS"][0].encode("latin-1")
        self.external["RETURN-CODE"][:] = int(r["RESULTS"][0][:4]).to_bytes(4, "little")


def today(source: str) -> str:
    """ACCEPT FROM DATE, DAY, DATE YYYYMMDD and TIME. The run starts at midnight of the pinned day."""
    return {"DATE": f"{TODAY:%y%m%d}", "DATE YYYYMMDD": f"{TODAY:%Y%m%d}", "TIME": "00000000"}.get(source, f"{TODAY:%y%j}")


def _reformat_date(record: bytes) -> dict[int, bytes]:
    """COBDATFT, as runner/harness/COBDATFT.cob stands in for it."""
    kind, date, wanted = record[:1], record[1:21], record[21:22]
    if kind not in b"12" or not kind.strip():
        return {1: record[:22] + b" " * 20 + b"INVALID INPUT DATE TYPE".ljust(38)}
    y, m, d = (date[:4], date[4:6], date[6:8]) if kind == b"1" else (date[:4], date[5:7], date[8:10])
    out = {b"1": b"-".join((y, m, d)), b"2": y + m + d}.get(wanted)
    return {1: record[:22] + (out or b"").ljust(20) + (b"" if out else b"INVALID OUTPUT DATE TYPE").ljust(38)}


def _check_date(date: bytes, picture: bytes, _day: bytes, _code: bytes) -> dict[int, bytes]:
    """CEEDAYS, as runner/harness/CEEDAYS.c stands in for it. CSUTLDTC does not use the day number."""
    from translations.csutldtc import ceedays
    text = lambda v: v[2:2 + int.from_bytes(v[:2], "big")].decode("latin-1")
    n = ceedays(text(date), text(picture))
    return {4: (b"\0\3" + n.to_bytes(2, "big") + b"\x59\xc3\xc5\xc5" if n else bytes(8)) + bytes(4)}


SERVICES = {"COBDATFT": _reformat_date, "CEEDAYS": _check_date}


def _param(a):
    from runner.region import Param
    if not isinstance(a, Ref):
        return Param(0x21, 0, 0, _bytes(a))
    return Param(KIND[a.kind], a.item.scale if a.item else 0, a.unscaled if a.numeric else 0, a.raw)


def play(program: Program, files: dict) -> dict:
    """The program under the driver the original runs under: called once for each screen the test fills in."""
    with localcontext() as ctx:
        ctx.prec = 60
        s = Session(program, files)
        if s.p.entry != "region":
            return _batch(program, s)
        d = Machine(Program("LGDRV", DRIVER, []), s)
        ask = ["LG-VERB", "LG-PGM", "LG-AREA", "EIBCALEN", "EIBAID", "EIBTRNID", "EIBDATE", "EIBTIME", "LG-RC", "LG-PCB1", "LG-PCB2", "LG-PCB3"]
        next_call = lambda: s.call("LGEXEC", [d[n] for n in ask], d["LG-NEXT"])
        next_call()
        while d["LG-NEXT"] != 9:
            w = Machine(program, s)  # fresh WORKING-STORAGE for every screen, as in CICS
            if d["LG-NEXT"] == 5:
                w.start([d["LG-PCB1"], d["LG-PCB2"], d["LG-PCB3"]])
                move(w["RETURN-CODE"], d["LG-RC"])
            else:
                w.start([d["LG-AREA"]])
            move("NEXT", d["LG-VERB"])
            next_call()
        return s.result(int(number(d["LG-RC"])))


def _batch(program: Program, s: Session) -> dict:
    """A program that runs on its own, or one that is called once for each line of CALLS."""
    w = Machine(program, s)
    if s.p.entry != "call":
        w.start([])
    for c in s.calls if s.calls != s.MISSING else []:
        buf = bytearray(c.ljust(20)[:20].encode("latin-1") + b" " * 80)
        w.start([Ref(buf, at, size, None) for at, size in ((0, 10), (10, 10), (20, 80))])
        s.called(int(number(w["RETURN-CODE"])), buf[20:].decode("latin-1"))
    return s.result(int(number(w["RETURN-CODE"])))
