"""Every checked translation against GnuCOBOL on random records whose field values are valid for their PIC.
Hand-picked cases missed three mistakes that this found. LG_RANDOM_RUNS=70 for a longer run."""
import os
import random
import shutil
from decimal import Decimal

import pytest

from engine.loop import raw_outputs
from runner import programs
from runner.codec import encode
from runner.parity import TRANSLATIONS, check
from runner.run import run_test

pytestmark = pytest.mark.skipif(shutil.which("cobc") is None, reason="needs GnuCOBOL")
RUNS = int(os.getenv("LG_RANDOM_RUNS", "12"))


def value(r: random.Random, f):
    if f.kind == "X":
        return "".join(r.choice("ABKMXZ 0159-.abc") for _ in range(r.randint(0, f.length))).strip()
    digits = {"COMP3": f.length * 2 - 1, "COMP": {2: 4, 4: 9, 8: 18}.get(f.length)}.get(f.kind.lstrip("S"), f.length)
    n = r.choice([0, 1, 10 ** digits - 1, r.randrange(10 ** digits), r.randrange(10 ** min(digits, 4))])
    return Decimal(-n if f.kind.startswith("S") and r.random() < .4 else n).scaleb(-f.decimals)


def random_files(r: random.Random, mid: str) -> dict:
    p, files = programs.spec(mid), {}
    for key in p.inputs:
        recs = programs.sample_records(mid, key)[:r.choice([1, 3, 6, 60])]
        for j, rec in enumerate(recs):
            for f in p.layout(key):
                # rarely the first field: it is usually the key that other files look up
                if not f.name.startswith("FILLER") and r.random() < (.04 if f.offset == 0 else .2):
                    rec = rec[:f.offset] + encode([f], {f.name: value(r, f)}) + rec[f.offset + f.length:]
            recs[j] = rec
        files[key] = recs
    return files


@pytest.mark.parametrize("mid", sorted(TRANSLATIONS))
def test_translation_matches_gnucobol_on_random_valid_records(mid):
    r = random.Random(5)
    for n in range(RUNS):
        files = random_files(r, mid)
        got = run_test(files, module=mid)
        case = {"test_id": f"run {n}", "files": files, "golden": {**raw_outputs(got, mid), "rc": got["rc"]}}
        assert check("correct", [case], mod=mid)["diffs"][:3] == []
