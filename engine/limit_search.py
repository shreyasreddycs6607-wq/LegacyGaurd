"""Find the exact input at which a condition of the program changes its mind, by running the program.

layout_inputs.limit_tests reads limits off the source, but most business limits are computed ("credit limit >= balance
so far plus this transaction"), so no field equals a value that is written anywhere. Here one numeric input field at a
time is set to a low and a high value. Where that sends an IF with < or > the other way, the range is halved with
GnuCOBOL until two neighbouring values disagree. Only a test on those two values can tell > from >=. No AI here."""
import re
import time
from decimal import Decimal

from engine.generate import encode_inputs
from engine.layout_inputs import _inputs, digits
from engine.online import situations
from runner import programs
from runner.branches import branches
from runner.codec import decode
from runner.run import run_test

NEAR = re.compile(r"[<>]|\bGREATER\b|\bLESS\b", re.I)


def flip(low: int, high: int, side) -> tuple[int, int]:
    """Two neighbours between low and high whose side() differs, given that it differs at the ends."""
    first = side(low)
    while high - low > 1:
        mid = (low + high) // 2
        if side(mid) == first:
            low = mid
        else:
            high = mid
    return low, high


def limit_pairs(mid: str, budget: float = 20) -> list[tuple[dict, dict]]:
    """[(test, its GnuCOBOL result)]: for each such IF that one field can turn, the last value on one side and the
    first on the other. Stops when the time budget (seconds) is spent."""
    until = time.monotonic() + budget
    ifs = [b for b in branches(programs.patched_source(mid)) if b["kind"] == "IF" and NEAR.search(b["condition"] or "") and len(b["arms"]) == 2]
    region = programs.BATCH.get(mid) == "region"
    talks = [i for what, i in situations(mid) if ": " not in what][:5] if region else [{}]
    rows, fields = {}, []
    for key, lay, samples, span in _inputs(mid) if ifs else []:
        try:
            rows[key] = [{k: str(v) for k, v in decode(lay, r).items()} for r in samples]
        except ValueError:
            continue
        if key == "SCREEN" or not rows[key]:
            continue
        if not span:  # read from top to bottom: one record, so that the IF is decided once
            rows[key] = rows[key][:1]
        fields += [(key, f, bool(span) and span[0] <= f.offset < span[0] + span[1])
                   for f in lay if f.kind != "X" and not f.name.startswith("FILLER")]
    fields.sort(key=lambda x: x[2])  # part of a key last: other files may look it up, but a date can sit in one too
    one = {} if region else {k: r for k, r in rows.items() if len(r) == 1}
    keyed = {key for key, _, _, span in _inputs(mid) if span} | {"SCREEN"}
    out, found, used = [], set(), set()
    for talk in talks:
        talk = {k: v if k in keyed else v[:1] for k, v in talk.items()}  # one request at a time, for the same reason
        for key, f, in_key in fields:
            step, top = Decimal(1).scaleb(-f.decimals), 10 ** digits(f) - 1
            base, ran = {**one, **talk}, {}
            if key in talk and key != "COMMAREA":
                continue  # the situation needs its own records there
            records = (talk.get(key) or rows[key])[:1 if in_key else None]  # one record: a key is there once

            def run(v: int) -> tuple[dict, dict]:
                if v not in ran:
                    inputs = {**base, key: [{**r, f.name: str(v * step)} for r in records]}
                    ran[v] = inputs, run_test(encode_inputs(inputs, mid), module=mid)
                return ran[v]

            def arms(b: dict, v: int) -> list[str]:
                return [a["id"] for a in b["arms"] if a["id"] in run(v)[1]["arms_hit"]]

            todo = [b for b in ifs if b["id"] not in found]
            if not todo or time.monotonic() > until:
                return out
            try:
                ends = sorted({-top if f.kind.startswith("S") else 0, 0, top})
                for b in todo:
                    pair = next(((a, z) for a, z in zip(ends, ends[1:])
                                 if len(arms(b, a)) == len(arms(b, z)) == 1 and arms(b, a) != arms(b, z)), None)
                    if not pair:
                        continue
                    low, high = flip(*pair, lambda v: arms(b, v))
                    crossed = [a for a in arms(b, high) if a not in arms(b, low)]
                    if not crossed:  # the program never got to the IF there
                        continue
                    found.add(b["id"])
                    for v, side, arm in ((low, "last", arms(b, low)[0]), (high, "first", crossed[0])):
                        inputs, r = run(v)
                        if repr(inputs) in used:  # the same two values turn another IF as well
                            continue
                        used.add(repr(inputs))
                        out.append(({"target_arm": arm, "inputs": inputs, "rationale":
                                     f"{f.name} is {v * step}, the {side} value {'before' if v == low else 'after'} line {b['line']} changes its answer: {' '.join(b['condition'].split())} "
                                     f"(found by LegacyGuard by running the program {len(ran)} times, not Gemini)."}, r))
            except ValueError:  # the field cannot hold a value it was given
                continue
    return out
