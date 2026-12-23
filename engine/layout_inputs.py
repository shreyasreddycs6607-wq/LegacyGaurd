"""Test inputs from the record layouts alone, no Gemini: boundary values per PIC and a seeded random record.

For each input file, start from its first sample record (or a blank one) and set every non-key field to one
boundary at a time: zero/blank, the largest value the PIC holds, the most negative (signed fields), and a
seeded random value. Key fields are kept so lookups in the other files still line up."""
import random
import re
from decimal import Decimal

from engine.online import online_tests, situations
from runner import programs
from runner.branches import branches, code_lines
from runner.codec import decode
from runner.copybook import layout as cb_layout
from runner.paths import INPUT_KEYS, sample_records as cb_samples

VARIANTS = ("zero", "max", "min", "random")
NAME = r"[A-Z][A-Z0-9-]*"
COMPARED = re.compile(rf"({NAME})(?:\s*\(\s*\d+\s*:\s*\d+\s*\))?\s+(?:IS\s+)?(?:NOT\s+)?"
                      r"(?:>=|<=|=|>|<|(?:EQUAL|GREATER|LESS)(?:\s+(?:TO|THAN)\b)*)\s*"
                      rf"('[^']*'|[+-]?\d+(?:\.\d+)?|{NAME})(?:\s*\(\s*1\s*:\s*(\d+)\s*\))?")


def digits(f) -> int:
    if f.kind in ("COMP3", "SCOMP3"):
        return 2 * f.length - 1
    if f.kind in ("COMP", "SCOMP"):
        return {2: 4, 4: 9, 8: 18}.get(f.length, 2 * f.length)
    return f.length


def boundary(f, variant: str, rng: random.Random):
    """The value of one field for one variant, as JSON-safe text the codec accepts."""
    if f.kind == "X":
        return {"zero": "", "max": "Z" * f.length, "min": "0" * f.length,
                "random": "".join(rng.choice("ABCXYZ0123456789 ") for _ in range(f.length)).rstrip()}[variant]
    n = digits(f)
    top = 10 ** n - 1
    v = {"zero": 0, "max": top, "min": -top if f.kind.startswith("S") else 0,
         "random": rng.randint(-top if f.kind.startswith("S") else 0, top)}[variant]
    return str(Decimal(v).scaleb(-f.decimals)) if f.decimals else str(v)


def _inputs(mid: str) -> list[tuple[str, list, list[str], tuple | None]]:
    """(key, layout, sample records, key span) for each input file the program reads."""
    if mid == "CBACT04C":
        spans = {"TCATBALF": (0, 17), "XREFFILE": (0, 16), "DISCGRP": (0, 16), "ACCTFILE": (0, 11)}
        return [(k, cb_layout(k), cb_samples(k), spans.get(k)) for k in INPUT_KEYS]
    p = programs.spec(mid)
    return [(k, list(p.layout(k)), programs.sample_records(mid, k), p.file(k).key_span if p.file(k) else None)
            for k in p.inputs]


def _around(f, limit: str) -> list[tuple[str, str]]:
    """[(where, value)] just below, on and just above a limit, for one field. Empty if the field cannot hold the limit."""
    if f.kind == "X":
        if not limit or len(limit) > f.length:
            return []
        near = [("just below", chr(ord(limit[-1]) - 1)), ("exactly on", limit[-1]), ("just above", chr(ord(limit[-1]) + 1))]
        return [(where, limit[:-1] + c) for where, c in near if c.isalnum()]
    try:
        v = Decimal(limit)
    except ArithmeticError:
        return []
    step, top = Decimal(1).scaleb(-f.decimals), Decimal(10 ** digits(f) - 1).scaleb(-f.decimals)
    low = -top if f.kind.startswith("S") else 0
    return [(where, str(x.quantize(step))) for where, x in (("just below", v - step), ("exactly on", v), ("just above", v + step))
            if low <= x <= top and x == x.quantize(step)]


def limit_tests(mid: str) -> list[dict]:
    """Records on both sides of, and exactly on, each limit the program itself compares an input field with: a number
    or text in the condition, or another input field. A mistake such as > for >= shows only exactly on the limit."""
    where, rows = {}, {}
    for key, lay, samples, span in _inputs(mid):
        try:
            rows[key] = [{k: str(v) for k, v in decode(lay, r).items()} for r in samples]
        except ValueError:
            continue
        for f in lay:
            if not (span and span[0] <= f.offset < span[0] + span[1]):
                where.setdefault(f.name, (key, f))
    # An online program only meets the record in a conversation, so each of its first few is tried around it.
    around = [i for what, i in situations(mid) if ": " not in what][:4] if programs.BATCH.get(mid) == "region" else [{}]
    out = {}
    for b in branches(programs.patched_source(mid)):
        for m in COMPARED.finditer((b["condition"] or "").upper()):
            for name, other in ((m[1], m[2]), (m[2], m[1])):
                key, f = where.get(name, (None, None))
                if not key or not rows[key]:
                    continue
                also = {}
                if other in where:  # the other side's first record, alone, so that it is the one compared
                    k2 = where[other][0]
                    if k2 == key or not rows[k2]:
                        continue
                    limit, also = rows[k2][0][other][:int(m[3]) if m[3] and other == m[2] else None], {k2: rows[k2][:1]}
                elif other in ("ZERO", "ZEROS", "ZEROES"):
                    limit = "0"
                elif re.match(r"['+\d-]", other):
                    limit = other.strip("'")
                else:
                    continue
                for side, value in _around(f, limit):
                    changed = {**also, key: [{**r, name: value} for r in rows[key]]}
                    for t in ({**talk, **changed} for talk in around):
                        out.setdefault(repr(t), {"target_arm": "", "inputs": t, "rationale":
                                                 f"{name} is {value}, {side} the limit in line {b['line']}: {' '.join(m[0].split())} "
                                                 "(written by LegacyGuard from the program's own condition, not Gemini)."})
    return list(out.values())


def kind_tests(mid: str) -> list[dict]:
    """Two sample records for each value of a short code the program looks at, such as a record type. The variants below
    keep to the first records of a file, which can all be of one type. Two, because after one record an unsigned counter
    holds 1 whether 1 was added or subtracted. The last two hold a code that does not exist."""
    code, out = " ".join(c for _, c in code_lines(programs.patched_source(mid))).upper().split("PROCEDURE DIVISION", 1)[-1], []
    for key, lay, samples, span in _inputs(mid):
        for f in lay:
            if f.kind != "X" or f.length > 2 or f.name.startswith("FILLER") or not re.search(rf"(?<![\w-]){re.escape(f.name)}(?![\w-])", code):
                continue
            first: dict[str, list[str]] = {}
            for r in samples:
                first.setdefault(r[f.offset:f.offset + f.length], []).append(r)
            if not 1 < len(first) <= 12 or len({r[f.offset:f.offset + f.length] for r in samples[:3]}) == len(first):
                continue
            spare = [r for rs in first.values() for r in rs[2:4]][:2]  # with keys of their own, or they would not load
            try:
                rows = [{k: str(v) for k, v in decode(lay, r).items()} for rs in first.values() for r in rs[:2]]
                rows += [{k: str(v) for k, v in decode(lay, r).items()} | {f.name: "?" * f.length} for r in spare]
            except ValueError:
                continue
            out.append({"target_arm": "", "inputs": {key: rows}, "rationale":
                        f"{key}: two records for each {f.name} ({', '.join(first)}) and two of an unknown one (chosen by LegacyGuard, not Gemini)."})
    return out


DATES = ["1900-02-29", "2000-02-29", "2023-02-29", "2024-02-29", "2022-12-31", "2022-04-31"]  # leap years by all three rules, a year's end, a day too many
DATE = re.compile(r"\d{4}-\d\d-\d\d")


def date_tests(mid: str) -> list[dict]:
    """The dates that calendar code gets wrong, in every field that holds a date in the sample data or on a screen."""
    out, about = [], f"holds dates that calendar code gets wrong ({', '.join(DATES)}) (written by LegacyGuard, not Gemini)."
    for key, lay, samples, span in _inputs(mid) if programs.BATCH.get(mid) != "region" else []:
        for f in lay:
            if f.kind != "X" or f.length != 10 or not samples or not DATE.fullmatch(samples[0][f.offset:f.offset + 10]):
                continue
            recs = samples[:len(DATES)] if span else samples[:1] * len(DATES)  # with keys of their own where there is a key
            if span and span[0] <= f.offset < span[0] + span[1]:
                continue
            try:
                rows = [{k: str(v) for k, v in decode(lay, r).items()} | {f.name: d} for r, d in zip(recs, DATES)]
            except ValueError:
                continue
            out.append({"target_arm": "", "inputs": {key: rows}, "rationale": f"{key}: {f.name} {about}"})
    for what, inputs in situations(mid) if programs.BATCH.get(mid) == "region" else []:
        if ": " in what:  # a variation of a conversation, not one of its own
            continue
        steps = inputs.get("SCREEN", [])
        for name in dict.fromkeys(k for s in steps for k, v in s.items() if DATE.fullmatch(str(v))):
            out += [{"target_arm": "", "inputs": {**inputs, "SCREEN": [{**s, name: d} if name in s else s for s in steps]},
                     "rationale": f"{what}, with {name} {d}, a date that calendar code gets wrong (written by LegacyGuard, not Gemini)."} for d in DATES]
    return out[:60]


def table_tests(mid: str) -> list[dict]:
    """One record more than each table of the program holds. COBOL does not stop at the end of a table unless it was
    compiled to check: it writes over whatever comes next, and a list in Python grows instead."""
    if programs.BATCH.get(mid) == "region":
        return []
    sizes = sorted({int(n) for _, c in code_lines(programs.patched_source(mid)) for n in re.findall(r"\bOCCURS\s+(\d+)\s+TIMES", c, re.I)})
    out = []
    for key, lay, samples, span in _inputs(mid):
        keys = [f for f in lay if span and span[0] <= f.offset < span[0] + span[1]]
        if len(keys) < 2 or not samples:
            continue
        group, last = lambda r: r[keys[0].offset:keys[0].offset + keys[0].length], keys[-1]
        low = min(samples, key=group)
        # The next group comes after the full one: it is what the extra record is written over.
        after = next((r for r in sorted(samples, key=group) if group(r) > group(low)), None)
        if last.length < 3 or not after:
            continue
        try:
            row, then = ({k: str(v) for k, v in decode(lay, r).items()} for r in (low, after))
        except ValueError:
            continue
        for n in (n for n in sizes if 2 <= n <= 100):
            rows = [{**row, last.name: str(k + 1).zfill(last.length)} for k in range(n + 1)] + [then]
            out.append({"target_arm": "", "inputs": {key: rows}, "rationale":
                        f"{key}: {n + 1} records for one {keys[0].name}, one more than the table of {n} in the program holds, "
                        "then one for the next (written by LegacyGuard, not Gemini)."})
    return out


def layout_tests(mid: str, seed: int = 7, limit: int = 24) -> list[dict]:
    """Candidate tests (target_arm left empty; the caller keeps those that reach new code)."""
    rng = random.Random(seed)
    region = programs.BATCH.get(mid) == "region"
    tests = []
    for key, lay, samples, span in _inputs(mid):
        if len(lay) == 1 and lay[0].name == "RECORD":  # no field layout: nothing to set per field
            continue
        if region and key == "SCREEN":  # a screen needs a conversation, not a boundary record: engine/online.py
            continue
        try:
            base = decode(lay, samples[0]) if samples else {}
        except ValueError:
            base = {}
        rest = []
        for r in samples[1:3]:
            try:
                rest.append({k: str(v) for k, v in decode(lay, r).items()})
            except ValueError:
                pass
        for variant in VARIANTS:
            row = {k: str(v) for k, v in base.items()}
            for f in lay:
                in_key = span and span[0] <= f.offset < span[0] + span[1]
                if f.name.startswith("FILLER") or (in_key and samples):
                    continue
                row[f.name] = boundary(f, variant, rng)
            tests.append({"target_arm": "", "inputs": {key: [row, *rest]},
                          "rationale": f"{key}: every non-key field set to its {variant} value for its PIC "
                                       f"(written by LegacyGuard from the record layout, not Gemini)."})
    return (online_tests(mid) if region else kind_tests(mid)) + tests[:limit] + date_tests(mid) + table_tests(mid) + limit_tests(mid)
