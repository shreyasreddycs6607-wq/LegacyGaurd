"""How the translations made by runner/cobol2py.py do against GnuCOBOL, before they are added to runner/parity.py.

    python -m runner.cobol2py_check                 all 42 programs, about a minute
    python -m runner.cobol2py_check COTRTLIC        one
    python -m runner.cobol2py_check --languages     also in every other language (runner/polyglot.py), about five minutes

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

from runner import cobol2py, genrun, languages, mainframe, parity, programs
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


def report(mid: str, others: bool = False) -> str:
    cases = golden(mid)
    ok, why = compare(mid, cases)
    out = [f"{mid:9} {ok}/{len(cases)} match", *(f"          {n:4} x {w}" for w, n in why.most_common(4))]
    for lang in languages.LANGS if others else []:
        good, bad = (parity.check(f"{lang}:{w}", cases, mod=mid)["tests_passed"] for w in ("correct", "bug"))
        out.append(f"          {lang:10} {good}/{len(cases)} match, planted bug found by {len(cases) - bad}")
    return "\n".join(out)


if __name__ == "__main__":
    others = "--languages" in sys.argv
    mids = [m.upper() for m in sys.argv[1:] if m != "--languages"] or [m for m in (*cobol2py.converted(), *cobol2py.batch()) if m in programs.BATCH]
    for lang in languages.LANGS if others else []:
        languages.build_programs(lang)
    mainframe.write_copybooks()
    for m in mids:  # one at a time: they share the build folder, and some call each other
        genrun.build(m)
        genrun.run(m)  # makes the loaders of its indexed files, which the jobs below share
    with ProcessPoolExecutor(6) as jobs:
        for line in jobs.map(report, mids, [others] * len(mids)):
            print(line, flush=True)
