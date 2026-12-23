"""Test inputs from the record layouts alone, no Gemini: boundary values per PIC and a seeded random record.

For each input file, start from its first sample record (or a blank one) and set every non-key field to one
boundary at a time: zero/blank, the largest value the PIC holds, the most negative (signed fields), and a
seeded random value. Key fields are kept so lookups in the other files still line up."""
import random
from decimal import Decimal

from engine.online import online_tests
from runner import programs
from runner.codec import decode
from runner.copybook import layout as cb_layout
from runner.paths import INPUT_KEYS, sample_records as cb_samples

VARIANTS = ("zero", "max", "min", "random")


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
    return (online_tests(mid) if region else []) + tests[:limit]
