import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts import register_third_party as rt  # noqa: E402

needs_cobc = pytest.mark.skipif(shutil.which("cobc") is None, reason="cobc (GnuCOBOL) not on PATH")


def test_collections_found():
    cols = [c.name for c in rt.third_party_collections()]
    assert "gnucobol-samples" in cols


def test_programs_listed():
    prog = {p.name for c in rt.third_party_collections() for p in rt.programs_in(c)}
    assert "CHECKSRC.cbl" in prog
    assert "LISTING.cbl" in prog


def test_copybooks_none_for_gnucobol():
    c = next(c for c in rt.third_party_collections() if c.name == "gnucobol-samples")
    assert rt.copybooks_in(c) == {}


@needs_cobc
def test_register_checksrc_and_listing():
    """Full registration through engine.modules (needs cobc).

    The harness generator (runner/gen_harness.py) has not landed on main yet, so the
    expected status today is 'unsupported' with the no-harness reason; if it has
    landed, 'ready' is also acceptable. Must never be 'failed' without a reason.
    """
    import importlib.util
    from engine import modules

    rows = rt.register_all()
    by_id = {r["id"]: r for r in rows}
    assert "CHECKSRC" in by_id and "LISTING" in by_id
    for mid in ("CHECKSRC", "LISTING"):
        row = by_id[mid]
        assert row["status"] in ("ready", "unsupported"), row
        if row["status"] == "unsupported":
            assert "harness" in row["reason"].lower(), row
        else:
            assert importlib.util.find_spec("runner.gen_harness") is not None
    # classification of the source text itself must pass (no CICS/SQL)
    assert modules.classify((ROOT / "samples/third-party/gnucobol-samples/CHECKSRC.cbl").read_text())[0] == "ok"


def test_classify_rejects_cics():
    from engine.modules import classify
    status, reason = classify("PROCEDURE DIVISION.\nEXEC CICS SEND MAP END-EXEC.")
    assert status == "unsupported" and "CICS" in reason


def test_program_id_extraction():
    from engine.modules import program_id
    assert program_id("       PROGRAM-ID.  LISTING.\n") == "LISTING"
