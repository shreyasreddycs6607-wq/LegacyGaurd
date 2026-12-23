"""The test pack: a zip whose tests run without the app (runner/pack.py)."""
import io
import json
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile

import pytest

from engine.loop import raw_outputs
from runner.pack import make
from runner.paths import IO_FAULT, MISSING
from runner.run import run_test
from tests.helpers import starter_tcat

pytestmark = pytest.mark.skipif(shutil.which("cobc") is None, reason="needs GnuCOBOL")

# A stand-in for a new program in any language: it knows nothing but the two folders.
NEW = """import os, sys
from pathlib import Path
sys.path.insert(0, os.getcwd())
from translations import {module} as t
files = {{p.stem: p.read_text(encoding="latin-1").split("\\n")[:-1] for p in Path(os.environ["LG_IN"]).glob("*.txt")}}
r = t.run({{k: "missing" for k in ("TCATBALF", "XREFFILE", "DISCGRP", "ACCTFILE")}} | files)
for k in ("TRANSACT", "ACCTFILE"):
    Path(os.environ["LG_OUT"], k + ".txt").write_text("".join(x.rstrip() + "\\n" for x in r[k]), encoding="latin-1")
sys.exit(r["rc"])
"""


def _cases(mid, inputs):
    out = []
    for i, files in enumerate(inputs, 1):
        r = run_test(files, module=mid)
        out.append({"test_id": f"T{i:03}", "files": files, "golden": {**raw_outputs(r, mid), "rc": r["rc"]}})
    return out


def _unpack(data, tmp_path):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        z.extractall(tmp_path)
    return next(tmp_path.glob("legacyguard-*"))


def _verify(root, *args):
    p = subprocess.run([sys.executable, "verify.py", *args], cwd=root, capture_output=True, text=True, timeout=150)
    return p.returncode, p.stdout + p.stderr


def test_a_pack_runs_on_its_own_and_notices_a_wrong_translation_and_a_changed_test(tmp_path):
    cases = _cases("CBACT04C", [{"TCATBALF": starter_tcat()}, {"ACCTFILE": MISSING}, {IO_FAULT: "ACCTFILE REWRITE 30"}])
    data = make("CBACT04C", cases, {"T001": "Interest is cut off"})
    assert data == make("CBACT04C", cases, {"T001": "Interest is cut off"})  # the same tests give the same bytes
    names = zipfile.ZipFile(io.BytesIO(data)).namelist()
    assert not [n for n in names if ".env" in n or n.endswith((".db", ".pyc"))]
    root = _unpack(data, tmp_path)
    assert _verify(root) == (0, "CBACT04C on GnuCOBOL: 3 of 3 tests match. Evidence within the tested inputs. Inputs outside them were not checked.\n")
    code, text = _verify(root, "--translation", "translations.cbact04c")
    assert code == 0 and "2 of 2 tests match, 1 about file errors left out" in text
    code, text = _verify(root, "--translation", "translations.cbact04c_bug", "--junit", "r.xml")
    assert code == 1 and "TRAN-AMT: expected '12.50', got '12.51'" in text and "Interest is cut off" in text
    suite = ET.parse(root / "r.xml").getroot()
    assert (suite.get("tests"), suite.get("failures"), suite.get("skipped")) == ("3", "1", "1")
    (root / "new.py").write_text(NEW.format(module="cbact04c_bug"))
    code, text = _verify(root, "--command", f"{sys.executable} new.py")
    assert code == 1 and "T001" in text and "1 of 2 tests match" in text
    amount = root / "tests" / "T001" / "expected" / "TRANSACT.txt"
    amount.write_text(amount.read_text().replace("125{", "125A"))
    code, text = _verify(root)
    assert code == 2 and "tests/T001/expected/TRANSACT.txt" in text


@pytest.mark.parametrize("mid, inputs", [
    ("COUSR01C", {"SCREEN": ["ENTER".ljust(400), "PF3".ljust(400)]}),
    ("CBEXPORT", {}),  # packed and binary numbers in its records
])
def test_other_programs_are_packed_too(tmp_path, mid, inputs):
    root = _unpack(make(mid, _cases(mid, [inputs]), {}), tmp_path)
    code, text = _verify(root)
    assert code == 0 and "1 of 1 tests match" in text
    workflow = (root / ".github/workflows/legacyguard.yml").read_text()
    assert ("--translation" in workflow) == (mid == "CBEXPORT") and json.loads((root / "manifest.json").read_text())["program"] == mid
    if mid == "CBEXPORT":
        assert _verify(root, "--translation", "translations.cbexport")[0] == 0
