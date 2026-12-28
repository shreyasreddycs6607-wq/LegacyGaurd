"""How the translations made by runner/cobol2py.py do against GnuCOBOL, before they are added to runner/parity.py.

    python -m runner.cobol2py_check                 all 30 programs, about a minute
    python -m runner.cobol2py_check COTRTLIC        one

Each program gets LegacyGuard's written candidates and 30 random inputs (seeded). The original decides what is right.
"""
import collections
import random
import subprocess
import sys
import tempfile
import types
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

from runner import cobol2py, genrun, mainframe, parity, programs
from runner.run import run_test


def golden(mid: str, randoms: int = 30) -> list[dict]:
    """Inputs with what the original gave for each, in the shape of accepted cases."""
    from engine.fresh import few_changes, random_files
    from engine.generate import encode_inputs
    from engine.layout_inputs import layout_tests
    from engine.loop import raw_outputs
    r = random.Random(11)
    inputs = [(t["rationale"][:80], encode_inputs(t["inputs"], mid)) for t in layout_tests(mid)]
    known = [None, *(f for _, f in inputs)]
    inputs += [(f"random {i}", r.choice([random_files, few_changes])(r, mid, r.choice(known))) for i in range(randoms)]

    def one(item: tuple[str, dict]) -> dict | None:
        try:
            got = run_test(item[1], module=mid, lib=lib, timeout=10)
        except subprocess.TimeoutExpired:
            return None
        return {"test_id": item[0], "files": item[1], "golden": {**raw_outputs(got, mid), "rc": got["rc"]}}

    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(4) as pool:
        lib = Path(tmp) / "same"
        genrun.compile_copy(mid, programs.patched_source(mid), lib)
        return parity.comparable([c for c in pool.map(one, inputs) if c])


def compare(mid: str, cases: list[dict]) -> tuple[int, collections.Counter]:
    """(cases that match, first difference of each of the others)."""
    mod = types.ModuleType(mid.lower())
    exec(compile(cobol2py.convert(mid), f"translations/{mid.lower()}.py", "exec"), mod.__dict__)
    ok, why = 0, collections.Counter()
    for c in cases:
        try:
            diffs = parity.check("correct", [c], mod=mid, pymod=mod)["diffs"]
        except Exception as e:  # a statement the runtime cannot do: report it, and go on with the next case
            why[f"{type(e).__name__}: {e}"[:150]] += 1
            continue
        if diffs:
            d = diffs[0]
            why[f"{d['file']} {d['field']}: original {d['expected']!r}, translation {d['actual']!r}"[:150]] += 1
        ok += not diffs
    return ok, why


def report(mid: str) -> str:
    cases = golden(mid)
    ok, why = compare(mid, cases)
    return "\n".join([f"{mid:9} {ok}/{len(cases)} match", *(f"          {n:4} x {w}" for w, n in why.most_common(4))])


if __name__ == "__main__":
    mids = [m.upper() for m in sys.argv[1:]] or cobol2py.converted()
    mainframe.write_copybooks()
    for m in mids:  # one at a time: they share the build folder, and some call each other
        genrun.build(m)
    with ProcessPoolExecutor(4) as jobs:
        for line in jobs.map(report, mids):
            print(line, flush=True)
