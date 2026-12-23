"""What the original does when it is compiled for another kind of COBOL. A program moved to a new compiler can give other
results without a changed line and without an error. Here the original is compiled again with one setting changed, the
accepted tests run on it, and each output that differs is reported. No AI here."""
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from runner import genrun, programs
from runner.build import CompileError
from runner.mutate import PARALLEL
from runner.parity import NOTE, compare
from runner.run import run_test

IBM = {"std": "-std=ibm", "sign": "-fsign=EBCDIC", "fill": "-fdefaultbyte=32"}  # the first three of genrun.COB_FLAGS
SETTINGS = [
    ("Signs stored the PC way", "Minus signs in number fields follow ASCII, not the mainframe's EBCDIC.", {"sign": "-fsign=ASCII"}),
    ("Unset bytes are not spaces", "Bytes that the program never writes hold NUL instead of a space.", {"fill": "-fdefaultbyte=0"}),
    ("GnuCOBOL's own dialect", "The compiler's default rules instead of IBM's.", {"std": "-std=default"}),
    ("Micro Focus dialect", "The rules of Micro Focus COBOL instead of IBM's.", {"std": "-std=mf"}),
]


def drift(mid: str, cases: list[dict]) -> dict:
    """For each setting: which cases give another output, with one example."""
    out = []
    with tempfile.TemporaryDirectory(prefix="lg-drift-") as tmp, ThreadPoolExecutor(PARALLEL) as pool:
        for n, (name, what, change) in enumerate(SETTINGS):
            lib = Path(tmp) / str(n)
            row = {"name": name, "what": what, "flag": next(iter(change.values())), "tests": [], "example": None, "problem": None}
            out.append(row)
            try:
                genrun.compile_copy(mid, programs.patched_source(mid), lib, dialect=[*{**IBM, **change}.values()])
            except CompileError as e:
                row["problem"] = f"It does not compile: {str(e).splitlines()[0][:200]}"
                continue
            for case, diffs in zip(cases, pool.map(lambda c: _diffs(mid, c, lib), cases)):
                if diffs:
                    row["tests"].append(case["test_id"])
                    row["example"] = row["example"] or min(diffs, key=lambda d: len(str(d["expected"])) + len(str(d["actual"])))
    return {"module": mid, "tests": len(cases), "settings": out, "note": NOTE}


def _diffs(mid: str, case: dict, lib: Path) -> list[dict]:
    row = {"test_id": case["test_id"], "file": "program", "record": None, "field": "return code"}
    try:
        r = run_test(case["files"], module=mid, lib=lib)
    except subprocess.TimeoutExpired:
        return [{**row, "expected": str(case["golden"].get("rc", 0)), "actual": "did not finish"}]
    if r["rc"] != case["golden"].get("rc", 0):
        return [{**row, "expected": str(case["golden"].get("rc", 0)), "actual": str(r["rc"])}]
    return compare(case["test_id"], case["golden"], {**r, "stdout": r.get("sysout", "")}, module=mid)
