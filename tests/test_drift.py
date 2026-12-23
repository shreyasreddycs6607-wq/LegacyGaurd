"""The original compiled for another kind of COBOL (runner/drift.py)."""
import shutil

import pytest

from engine.loop import raw_outputs
from runner import drift as d
from runner.genrun import COB_FLAGS
from runner.run import run_test
from tests.helpers import starter_tcat


def test_each_setting_changes_one_of_the_usual_ones():
    assert [*d.IBM.values()] == COB_FLAGS[:COB_FLAGS.index("-g")]
    assert all(len(change) == 1 and change.items().isdisjoint(d.IBM.items()) for _, _, change in d.SETTINGS)


@pytest.mark.skipif(shutil.which("cobc") is None, reason="needs GnuCOBOL")
def test_a_compiler_that_reads_signs_its_own_way_is_noticed():
    files = {"TCATBALF": starter_tcat()}  # 1000.40, -500.00 and 1234.56
    r = run_test(files)
    case = {"test_id": "T1", "files": files, "golden": {**raw_outputs(r, "CBACT04C"), "rc": r["rc"]}}
    out = d.drift("CBACT04C", [case])
    signs = out["settings"][0]
    assert out["tests"] == 1 and signs["tests"] == ["T1"] and signs["example"]["expected"] != signs["example"]["actual"]
    assert all(s["problem"] is None for s in out["settings"])
