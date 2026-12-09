"""Parse simple copybooks (PIC X(n), 9(n), S9(n)V9(n), FILLER) into flat layouts."""
import re
from dataclasses import dataclass
from functools import cache

from runner.paths import CPY, FILES


class Unsupported(ValueError):
    pass


@dataclass(frozen=True)
class Field:
    name: str
    offset: int
    length: int
    kind: str  # "X", "9" or "S9"
    decimals: int = 0


PIC_RE = re.compile(r"^(S?)9(?:\((\d+)\))?((?:9)*)(?:V9(?:\((\d+)\))?((?:9)*))?$")


def _pic(pic: str) -> tuple[str, int, int]:
    pic = pic.upper()
    m = re.fullmatch(r"X(?:\((\d+)\))?", pic)
    if m:
        return "X", int(m.group(1) or 1), 0
    if not PIC_RE.fullmatch(pic):
        raise Unsupported(f"unsupported PIC {pic}")
    signed = pic.startswith("S")
    int_part, _, dec_part = pic.lstrip("S").partition("V")
    ints, decs = _count9(int_part), _count9(dec_part)
    return ("S9" if signed else "9"), ints + decs, decs


def _count9(s: str) -> int:
    """'9(9)' -> 9, '99' -> 2, '9(4)9' -> 5, '' -> 0."""
    return sum(int(n) if n else 1 for n in re.findall(r"9(?:\((\d+)\))?", s))


def parse(text: str) -> list[Field]:
    code = []
    for line in text.splitlines():
        line = line.rstrip("\r")
        if len(line) > 6 and line[6] in "*/":
            continue
        code.append(line[7:72] if len(line) > 7 else "")
    stmts = " ".join(code).split(".")
    fields, offset, fillers = [], 0, 0
    for s in stmts:
        s = s.strip()
        if not s:
            continue
        up = s.upper()
        for bad in ("COMP", "OCCURS", "REDEFINES", "BINARY", "PACKED"):
            if re.search(rf"\b{bad}", up):
                raise Unsupported(f"unsupported clause {bad} in: {s}")
        m = re.match(r"^\d+\s+([\w-]+)(?:\s+PIC(?:TURE)?\s+(\S+))?", s, re.I)
        if not m or not m.group(2):
            continue  # group item
        name = m.group(1).upper()
        if name == "FILLER":
            fillers += 1
            name = "FILLER" if fillers == 1 else f"FILLER-{fillers}"
        kind, length, decs = _pic(m.group(2))
        fields.append(Field(name, offset, length, kind, decs))
        offset += length
    return fields


@cache
def layout(file_key: str) -> tuple[Field, ...]:
    copybook, reclen, _ = FILES[file_key]
    fields = parse((CPY / f"{copybook}.cpy").read_text())
    total = sum(f.length for f in fields)
    if total != reclen:
        raise Unsupported(f"{copybook} is {total} bytes, expected {reclen}")
    return tuple(fields)
