"""Building and running a program (runner/genrun.py)."""
import shutil

import pytest

from runner import genrun


@pytest.mark.skipif(shutil.which("cobc") is None, reason="needs GnuCOBOL")
def test_first_runs_at_the_same_time_do_not_build_an_empty_program():
    from concurrent.futures import ThreadPoolExecutor
    for f in genrun.BUILD.glob("CBTRN01C.*"):
        f.unlink()
    with ThreadPoolExecutor(6) as pool:
        got = list(pool.map(lambda _: genrun.run("CBTRN01C")["sysout"], range(6)))
    assert got[0].startswith("START OF EXECUTION OF PROGRAM CBTRN01C") and len(set(got)) == 1
