"""Find inputs that make the original lose digits (runner/lost_digits.py), by running it with each numeric field, and
each file's numeric fields together, at the largest value the field holds. A translation has to do the same there, and
an engineer should know that the original does. No AI here."""
import time
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

from engine.generate import encode_inputs
from engine.layout_inputs import _inputs, digits, layout_tests
from engine.online import situations
from runner import lost_digits, programs
from runner.cobol_mutate import workers
from runner.codec import decode


def candidates(mid: str) -> list[dict]:
    """Inputs with one numeric field, or all of one or two files', at an end of its range. The simplest come first."""
    region = programs.BATCH.get(mid) == "region"
    talks = [i for what, i in situations(mid) if ": " not in what][:5] if region else [{}]
    rows, tops = {}, {}
    for key, lay, samples, span in _inputs(mid):
        try:
            rows[key] = [{k: str(v) for k, v in decode(lay, r).items()} for r in samples]
        except ValueError:
            continue
        tops[key] = {f.name: str(Decimal(10 ** digits(f) - 1).scaleb(-f.decimals)) for f in lay
                     if f.kind != "X" and not f.name.startswith("FILLER") and not (span and span[0] <= f.offset < span[0] + span[1])}
        if key == "SCREEN" or not rows[key] or not tops[key]:
            del rows[key]
    signed = {(key, f.name) for key, lay, _, _ in _inputs(mid) for f in lay if f.kind.startswith("S")}
    one, all_, both = [], [], []
    for talk in talks:
        put = lambda key, new: {**talk, key: [{**r, **new} for r in talk.get(key) or rows[key]]}
        for key in rows:
            if key in talk and key != "COMMAREA":
                continue  # the situation needs its own records there
            top = tops[key]
            low = {n: "-" + v for n, v in top.items() if (key, n) in signed}
            one += [put(key, {n: v}) for ends in (top, low) for n, v in ends.items()]
            all_ += [put(key, top)] + [put(key, {**top, n: "0"}) for n in top if len(top) < 12] + ([put(key, {**top, **low})] if low else [])
            for other in rows:
                if other > key and other not in talk:
                    both += [{**put(key, top), **put(other, tops[other])}] + [{**put(key, top), **put(other, {n: v})} for n, v in tops[other].items()]
    return one + all_ + both


def overflow_tests(mid: str, budget: float = 20) -> list[tuple[dict, list[int]]]:
    """[(test, the lines at which it makes the original lose digits)], each with a line no earlier test has."""
    until = time.monotonic() + budget
    lib, stmts = lost_digits.prepare(mid)
    code = {s["first"]: s["code"] for s in stmts}
    tried = candidates(mid) + [t["inputs"] for t in layout_tests(mid)]

    def lost(inputs: dict) -> set[int]:
        if time.monotonic() > until:
            return set()
        try:
            return lost_digits.lines_lost(mid, encode_inputs(inputs, mid), lib)[0]
        except ValueError:  # a field cannot hold a value it was given
            return set()

    with ThreadPoolExecutor(workers()) as pool:
        found = list(pool.map(lost, tried))
    out, seen = [], set()
    for inputs, lines in zip(tried, found):
        new = sorted(lines - seen)
        if new:
            seen |= lines
            more = f" and {len(new) - 1} more" if len(new) > 1 else ""
            out.append(({"target_arm": "", "inputs": inputs, "rationale":
                         f"The original loses the leading digits of a result here: line {new[0]}, {code[new[0]]}{more}. "
                         "(found by LegacyGuard by running the program with fields at their largest values, not Gemini)."}, new))
    return out
