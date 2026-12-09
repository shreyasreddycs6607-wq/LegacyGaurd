"""Run two public COBOL benchmarks through LegacyGuard's compiler setup.

    scripts/fetch_benchmarks.sh                      # once, needs network
    python eval/external.py --n 10                   # needs cobc 3.1.2 on PATH; offline after the fetch

For N tasks per benchmark it compiles the benchmark's reference COBOL with our flags
(cobc -std=ibm -fsign=EBCDIC), runs the benchmark's own tests and reports compiled / passed.

This compares our COMPILER SETUP on public tasks. It says nothing about test generation:
LegacyGuard's Generate step is not involved. Reference solutions are Apache-2.0 data
fetched into scripts/_fetched/ (git-ignored), never committed.
"""
from __future__ import annotations

import argparse
import ast
import json
import math
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "scripts" / "_fetched" / "benchmarks"
FLAGS = ["-w", "-std=ibm", "-fsign=EBCDIC"]


# ---------- pure helpers (unit-tested without cobc) ----------

def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(ln) for ln in path.read_text(encoding="utf8").splitlines() if ln.strip()]


def parse_value(kind, lines: list[str], n_expected: int = 1):
    """COBOL result-file lines -> Python value, by the benchmark's declared type."""
    def one(kind, s):
        s = s.strip()
        if kind == "Bool":
            return s == "1"
        if kind == "Int":
            return int(s)
        if kind == "Float":
            return float(s)
        if kind == "String":
            return s
        raise ValueError(f"unknown type {kind!r}")
    if isinstance(kind, dict):  # {"List": "Int"}
        inner = kind["List"]
        return [one(inner, x) for x in lines][:n_expected]
    return one(kind, lines[0])


def same(kind, got, want) -> bool:
    if isinstance(kind, dict):
        want = list(want)
        if kind["List"] == "Float":
            return len(got) == len(want) and all(math.isclose(g, w, abs_tol=0.001) for g, w in zip(got, want))
        return got == want
    if kind == "Float":
        return math.isclose(got, want, abs_tol=0.001)
    return got == want


def norm_text(s: str) -> str:
    return "\n".join(ln.rstrip() for ln in s.replace("\r\n", "\n").rstrip("\n").split("\n"))


def result_file(driver: str, entry_point: str) -> str:
    m = re.search(r'ASSIGN\s+TO\s+"([^"]+\.TXT)"', driver, re.I)
    return m.group(1) if m else entry_point.upper().replace("_", "-") + ".TXT"


def sh(cmd: list[str], cwd: Path, timeout: int = 60) -> tuple[bool, str]:
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, "timeout"
    return r.returncode == 0, (r.stderr or r.stdout)[-300:]


# ---------- the two benchmarks ----------

def run_javatrans(task: dict, run=sh) -> dict:
    """COBOL-JavaTrans: solution subprogram + one driver per test that writes a result file."""
    out = {"id": task["task_id"], "compiled": False, "passed": False, "tests": len(task["tests"]), "ok": 0, "note": ""}
    for t in task["tests"]:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / "sol.cbl").write_text(task["COBOL_canonical_solution"], encoding="latin-1")
            (d / "call.cbl").write_text(t["test"], encoding="latin-1")
            ok, err = run(["cobc", *FLAGS, "-x", "-o", "call", "call.cbl", "sol.cbl"], d)
            if not ok:
                out["note"] = "compile: " + err.strip().splitlines()[-1][:100] if err.strip() else "compile failed"
                continue
            out["compiled"] = True
            ok, err = run(["./call"], d)
            rf = d / result_file(t["test"], task["entry_point"])
            if not ok or not rf.exists():
                out["note"] = out["note"] or "run: no result file"
                continue
            kind = t["result"]["type_"]
            want = ast.literal_eval(t["result"]["value"])
            try:
                got = parse_value(kind, rf.read_text(encoding="latin-1").splitlines(),
                                  len(want) if isinstance(kind, dict) else 1)
                out["ok"] += same(kind, got, want)
            except (ValueError, IndexError) as e:
                out["note"] = out["note"] or f"parse: {e}"
    out["passed"] = out["compiled"] and out["ok"] == out["tests"]
    return out


def run_codebench(task: dict, run=sh) -> dict:
    """COBOLCodeBench: a file-in, file-out program; compare every expected output file."""
    out = {"id": task["program_name"], "compiled": False, "passed": False, "note": ""}
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        (d / "prog.cbl").write_text(task["canonical_solution"], encoding="latin-1")
        for name, text in json.loads(task["inputs"]).items():
            (d / name).write_text(text, encoding="latin-1")
        ok, err = run(["cobc", *FLAGS, "-x", "-o", "prog", "prog.cbl"], d)
        if not ok:
            out["note"] = "compile: " + (err.strip().splitlines()[-1][:100] if err.strip() else "failed")
            return out
        out["compiled"] = True
        ok, _ = run(["./prog"], d)
        want = json.loads(task["outputs"])
        got_ok = ok and all((d / n).exists() and norm_text((d / n).read_text(encoding="latin-1")) == norm_text(t)
                            for n, t in want.items())
        out["passed"] = got_ok
        out["note"] = "" if got_ok else "output differs or run failed"
    return out


def summarize(results: list[dict]) -> dict:
    return {"tasks": len(results), "compiled": sum(r["compiled"] for r in results), "passed": sum(r["passed"] for r in results)}


def to_markdown(report: dict) -> str:
    lines = ["# External benchmarks: compiler-setup check", "",
             "Compares LegacyGuard's compiler setup (`cobc -std=ibm -fsign=EBCDIC`) on public tasks. It does **not** measure test generation.", "",
             "| Benchmark | Tasks run | Compiled | Passed own tests |", "|---|---|---|---|"]
    for name, b in report.items():
        lines.append(f"| {name} | {b['summary']['tasks']} | {b['summary']['compiled']} | {b['summary']['passed']} |")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=10, help="tasks per benchmark (first N, deterministic)")
    ap.add_argument("--data", type=Path, default=DATA)
    ap.add_argument("--out", type=Path, default=ROOT / "eval")
    a = ap.parse_args(argv)
    if not shutil.which("cobc"):
        print("cobc not found on PATH: install GnuCOBOL 3.1.2 (sudo apt install gnucobol3 gcc).")
        return 2
    sources = [("COBOL-JavaTrans", "COBOL-JavaTrans.jsonl", run_javatrans), ("COBOLCodeBench", "CobolCodeBench_Dataset.jsonl", run_codebench)]
    report = {}
    for name, fname, fn in sources:
        p = a.data / fname
        if not p.exists():
            print(f"missing {p}: run scripts/fetch_benchmarks.sh first")
            return 2
        res = [fn(t) for t in load_jsonl(p)[: a.n]]
        report[name] = {"summary": summarize(res), "results": res}
    a.out.mkdir(exist_ok=True)
    (a.out / "external.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    (a.out / "external.md").write_text(to_markdown(report), encoding="utf8")
    print(to_markdown(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
