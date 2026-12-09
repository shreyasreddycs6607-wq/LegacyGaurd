"""Encode JSON field values into fixed-width records and back (EBCDIC overpunch signs)."""
from decimal import Decimal, InvalidOperation

POS = "{ABCDEFGHI"  # +0..+9
NEG = "}JKLMNOPQR"  # -0..-9


def _to_decimal(name, value) -> Decimal:
    if value is None or value == "":
        return Decimal(0)
    try:
        return Decimal(str(value).strip())
    except InvalidOperation:
        raise ValueError(f"{name}: {value!r} is not a number")


def encode(layout, values: dict) -> str:
    out = []
    for f in layout:
        v = values.get(f.name)
        if f.kind == "X":
            s = "" if v is None else str(v)
            if len(s) > f.length:
                raise ValueError(f"{f.name}: {s!r} is longer than {f.length} characters")
            out.append(s.ljust(f.length))
            continue
        d = _to_decimal(f.name, v)
        if f.kind == "9" and d < 0:
            raise ValueError(f"{f.name}: {v!r} is negative but the field is unsigned")
        scaled = d * (10 ** f.decimals)
        if scaled != scaled.to_integral_value():
            raise ValueError(f"{f.name}: {v!r} has more than {f.decimals} decimal places")
        digits = str(abs(int(scaled)))
        if len(digits) > f.length:
            raise ValueError(f"{f.name}: {v!r} does not fit in {f.length} digits")
        digits = digits.zfill(f.length)
        if f.kind == "S9":
            last = int(digits[-1])
            digits = digits[:-1] + (NEG[last] if d < 0 else POS[last])
        out.append(digits)
    return "".join(out)



def decode(layout, record: str) -> dict:
    record = record.ljust(sum(f.length for f in layout))
    vals = {}
    for f in layout:
        raw = record[f.offset:f.offset + f.length]
        if f.kind == "X":
            vals[f.name] = raw.rstrip()
            continue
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
