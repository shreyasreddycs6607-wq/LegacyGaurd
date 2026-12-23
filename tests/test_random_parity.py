"""Every checked translation against GnuCOBOL on random records whose field values are valid for their PIC.
Hand-picked cases missed three mistakes that this found. LG_RANDOM_RUNS=70 for a longer run."""
import os
import random
import shutil

import pytest

from engine.fresh import random_files
from engine.loop import raw_outputs
from runner.parity import TRANSLATIONS, check
from runner.run import run_test

pytestmark = pytest.mark.skipif(shutil.which("cobc") is None, reason="needs GnuCOBOL")
RUNS = int(os.getenv("LG_RANDOM_RUNS", "12"))


@pytest.mark.parametrize("mid", sorted(TRANSLATIONS))
def test_translation_matches_gnucobol_on_random_valid_records(mid):
    r = random.Random(5)
    for n in range(RUNS):
        files = random_files(r, mid)
        got = run_test(files, module=mid)
        case = {"test_id": f"run {n}", "files": files, "golden": {**raw_outputs(got, mid), "rc": got["rc"]}}
        assert check("correct", [case], mod=mid)["diffs"][:3] == []
