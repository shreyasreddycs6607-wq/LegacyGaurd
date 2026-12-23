"""Inputs the accepted tests never used: random changes to the sample data and to the accepted tests, with field values
their PIC allows. The original decides what is right on each. A translation, or a suggested fix, can match every accepted
test and still be wrong here."""
import random
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path

from engine.loop import raw_outputs
from runner import genrun, programs
from runner.cobol_mutate import workers
from runner.codec import encode
from runner.parity import NOTE, _layout, check, comparable
from runner.paths import MISSING
from runner.run import run_test


def value(r: random.Random, f):
    if f.kind == "X":
        return "".join(r.choice("ABKMXZ 0159-.abc") for _ in range(r.randint(0, f.length))).strip()
    digits = {"COMP3": f.length * 2 - 1, "COMP": {2: 4, 4: 9, 8: 18}.get(f.length)}.get(f.kind.lstrip("S"), f.length)
    n = r.choice([0, 1, 10 ** digits - 1, r.randrange(10 ** digits), r.randrange(10 ** r.randint(1, digits))])
    return Decimal(-n if f.kind.startswith("S") and r.random() < .4 else n).scaleb(-f.decimals)


def few_changes(r: random.Random, mid: str, base: dict | None = None) -> dict:
    """The input with one to three values changed. Most lookups still work, so the run gets past them."""
    files = {k: list(v) if isinstance(v := (base or {}).get(k) or programs.sample_records(mid, k), list) else v
             for k in programs.spec(mid).inputs}
    held = [k for k, v in files.items() if v and v != MISSING]
    for _ in range(r.randint(1, 3) if held else 0):
        key = r.choice(held)
        n = r.randrange(min(len(files[key]), 6))
        f = r.choice([f for f in _layout(key, mid) if not f.name.startswith("FILLER")])
        rec = files[key][n]
        files[key][n] = rec[:f.offset] + encode([f], {f.name: value(r, f)}) + rec[f.offset + f.length:]
    return files


def random_files(r: random.Random, mid: str, base: dict | None = None) -> dict:
    files: dict = {}
    for key in programs.spec(mid).inputs:
        recs = (base or {}).get(key) or programs.sample_records(mid, key)
        if recs == MISSING:
            files[key] = recs
            continue
        recs = recs[:r.choice([1, 3, 6, 60])]
        for j, rec in enumerate(recs):
            for f in _layout(key, mid):
                # rarely the first field: it is usually the key that other files look up
                if not f.name.startswith("FILLER") and r.random() < (.04 if f.offset == 0 else .2):
                    rec = rec[:f.offset] + encode([f], {f.name: value(r, f)}) + rec[f.offset + f.length:]
            recs[j] = rec
        files[key] = recs
    return files


def fresh_cases(mid: str, known: list[dict], n: int = 40, seed: int = 0, budget: float = 25) -> list[dict]:
    """Up to n new inputs with what the original gave for each, in the shape of accepted cases."""
    r, until = random.Random(seed), time.monotonic() + budget
    bases = [None, *(c["files"] for c in comparable(known))]
    inputs = [r.choice([random_files, few_changes])(r, mid, r.choice(bases)) for _ in range(n)]

    def one(item: tuple[int, dict], lib: Path) -> dict | None:
        i, files = item
        if time.monotonic() > until:
            return None
        try:
            got = run_test(files, module=mid, lib=lib)
        except subprocess.TimeoutExpired:  # the original does not finish on it, so it says nothing
            return None
        return {"test_id": f"new {i + 1}", "files": files, "golden": {**raw_outputs(got, mid), "rc": got["rc"]}}

    with tempfile.TemporaryDirectory(prefix="lg-new-") as tmp, ThreadPoolExecutor(workers()) as pool:
        lib = Path(tmp) / "same"
        genrun.compile_copy(mid, programs.patched_source(mid), lib)  # without coverage, so that runs are quick and side by side
        return [c for c in pool.map(lambda i: one(i, lib), enumerate(inputs)) if c]


def fresh(mid: str, translation: str, known: list[dict], n: int = 40, seed: int | None = None) -> dict:
    """How a translation does on inputs no accepted test holds, with the first difference made as small as time allows."""
    from runner.shrink import smallest
    seed = random.SystemRandom().randrange(10 ** 6) if seed is None else seed
    cases = fresh_cases(mid, known, n, seed)
    res = check(translation, cases, mod=mid)
    small = smallest(mid, translation, cases, budget=25) if res["diffs"] else None
    return {"module": mid, "translation": translation, "tests_run": res["tests_run"], "tests_passed": res["tests_passed"],
            "seed": seed, "diffs": res["diffs"][:30], "smallest": small, "note": NOTE}
