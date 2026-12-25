"""External-benchmark check: compile the *canonical* COBOL of two public
benchmark suites with the LegacyGuard compiler setup and run each benchmark's
own tests against it.

This is deliberately NOT a test of LegacyGuard's test generation: it measures
how many of the public tasks the LegacyGuard toolchain (GnuCOBOL, cobc with
-std=ibm -fsign=EBCDIC) can compile and run, with the benchmark's own expected
outputs deciding pass/fail. Results go to eval/external.json and eval/external.md.

Usage (Linux/WSL with cobc on PATH):

    python3 eval/external.py                # all tasks, fetches data if missing
    python3 eval/external.py --n 20        # random sample of N tasks per suite
"""
import argparse
import ast
import json
import math
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "cache" / "benchmarks"

LEGACY_FLAGS = ["-std=ibm", "-fsign=EBCDIC"]  # the LegacyGuard compile setup
BENCH_FLAGS = ["-w", "-fformat=variable"]      # the benchmark's own flags

JAVATRANS = "COBOL-JavaTrans.jsonl"
CCB = "CobolCodeBench_Dataset.jsonl"


# ---------------------------------------------------------------- data loading
def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def fetch_if_missing() -> None:
    if (CACHE / JAVATRANS).exists() and (CACHE / CCB).exists():
        return
    if shutil.which("bash"):
        subprocess.run(["bash", str(ROOT / "scripts" / "fetch_benchmarks.sh")], check=True)
    else:
        raise SystemExit("benchmark data missing and no bash to fetch it; run scripts/fetch_benchmarks.sh")


# ---------------------------------------------------------------- value parsing
def parse_value(text: str, type_: str):
    """Parse one line of a COBOL output record the way the benchmark's own
    evaluator does (Bool 1/0, Int, Float with p/y = minus, String)."""
    s = text.strip()
    neg = s.startswith("p") or s.startswith("y")
    if neg:
        s = s[1:]
    if type_ == "Bool":
        return s == "1"
    if type_ == "Int":
        return -int(s) if neg else int(s)
    if type_ == "Float":
        return -float(s) if neg else float(s)
    if type_ == "String":
        return s
    raise ValueError(f"unsupported type {type_}")


def expected_value(result: dict):
    """The benchmark stores the expected value as a Python literal string."""
    v = ast.literal_eval(result["value"])
    return list(v) if isinstance(v, tuple) else v


def values_equal(type_: str, got, exp) -> bool:
    if type_ == "Float" and isinstance(got, float):
        return math.isclose(got, exp, abs_tol=0.001)
    if type_ == "List" and isinstance(got, list):
        return len(got) == len(exp) and all(
            values_equal("Float" if isinstance(e, float) else "i", g, e) for g, e in zip(got, exp))
    return got == exp


# ---------------------------------------------------------------- execution
def run_cmd(cmd: list[str], cwd: Path, timeout: int = 60) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)


def result_file_name(entry_point: str) -> str:
    return entry_point.upper().replace("_", "-") + ".TXT"


def output_type_of(result: dict) -> str:
    t = result["type_"]
    return "List" if isinstance(t, dict) else t


def run_javatrans_task(task: dict) -> dict:
    """Compile the canonical COBOL solution + each test driver; run; compare."""
    name = task["entry_point"]
    res_path = result_file_name(name)
    out = {"task": name, "tests_total": len(task["tests"]), "compiled_legacy": 0,
           "compiled_any": 0, "tests_passed": 0, "first_error": ""}
    with tempfile.TemporaryDirectory() as w:
        wd = Path(w)
        (wd / "sol.cbl").write_text(task["COBOL_canonical_solution"])
        for t in task["tests"]:
            (wd / "caller.cbl").write_text(t["test"])
            exe = wd / "call"
            # LegacyGuard flags first; fall back to the benchmark's own flags
            p = run_cmd(["cobc", "-w", *LEGACY_FLAGS, "-x", "caller.cbl", "sol.cbl", "-o", "call"], wd)
            if p.returncode == 0:
                out["compiled_legacy"] = 1
                out["compiled_any"] = 1
            else:
                p = run_cmd(["cobc", *BENCH_FLAGS, "-x", "caller.cbl", "sol.cbl", "-o", "call"], wd)
                if p.returncode != 0:
                    if not out["first_error"]:
                        out["first_error"] = (p.stderr or "").strip().splitlines()[-1:] or [""]
                        out["first_error"] = out["first_error"][0][:200]
                    continue
                out["compiled_any"] = 1
            r = run_cmd([str(exe)], wd)
            f = wd / res_path
            if r.returncode != 0 or not f.exists():
                continue
            lines = f.read_text().splitlines()
            exp = expected_value(t["result"])
            type_ = output_type_of(t["result"])
            try:
                if type_ == "List":
                    got = [parse_value(x, _elem_type(t["result"]["type_"])) for x in lines]
                    got = got[: len(exp)]
                    ok = values_equal("List", got, exp)
                else:
                    ok = lines and values_equal(type_, parse_value(lines[0], type_), exp)
            except Exception:
                ok = False
            out["tests_passed"] += 1 if ok else 0
    return out


def _elem_type(type_dict: dict) -> str:
    v = type_dict.get("type_", type_dict.get("List", "String"))
    return {"Int": "Int", "Float": "Float"}.get(v, "String")


def run_ccb_task(task: dict) -> dict:
    """CobolCodeBench: standalone program with named input/output files."""
    out = {"task": task["program_name"], "tests_total": 1, "compiled_legacy": 0,
           "compiled_any": 0, "tests_passed": 0, "first_error": ""}
    with tempfile.TemporaryDirectory() as w:
        wd = Path(w)
        (wd / "sol.cbl").write_text(task["canonical_solution"])
        for fn, content in json.loads(task["inputs"]).items():
            (wd / fn).write_text(content)
        p = run_cmd(["cobc", "-x", *LEGACY_FLAGS, "sol.cbl", "-o", "prog"], wd)
        if p.returncode != 0:
            p2 = run_cmd(["cobc", "-w", "-fformat=variable", "-x", "sol.cbl", "-o", "prog"], wd)
            if p2.returncode != 0:
                err = (p.stderr or p2.stderr or "").strip().splitlines()
                out["first_error"] = (err[-1] if err else "")[:200]
                return out
            out["compiled_any"] = 1
        else:
            out["compiled_legacy"] = 1
            out["compiled_any"] = 1
        run_cmd(["./prog"], wd)
        exp = json.loads(task["outputs"])
        ok = True
        for fn, content in exp.items():
            f = wd / fn
            got = f.read_text() if f.exists() else None
            if got is None or got.rstrip("\n") != content.rstrip("\n"):
                ok = False
        out["tests_passed"] = 1 if ok else 0
    return out


# ---------------------------------------------------------------- reporting
def summarize(results: list[dict], suite: str) -> dict:
    n = len(results)
    compiled = sum(r["compiled_legacy"] for r in results)
    compiled_any = sum(r.get("compiled_any", r["compiled_legacy"]) for r in results)
    passed_tasks = sum(1 for r in results if r["tests_passed"] == r["tests_total"] and r["tests_total"])
    tests = sum(r["tests_total"] for r in results)
    passed = sum(r["tests_passed"] for r in results)
    return {"suite": suite, "tasks": n, "compiled_with_legacy_flags": compiled,
            "compiled_with_any_flags": compiled_any,
            "tasks_fully_passed": passed_tasks, "tests_total": tests, "tests_passed": passed}


def write_reports(all_results: dict, note: str) -> None:
    outdir = ROOT / "eval"
    outdir.mkdir(exist_ok=True)
    summaries = {suite: summarize(results, suite)
                 for suite, results in all_results["suites"].items()}
    all_results = dict(all_results, summaries=summaries)
    (outdir / "external.json").write_text(json.dumps(all_results, indent=2) + "\n", encoding="utf-8")
    lines = ["# External benchmark check", "",
             note, "",
             "Compares the LegacyGuard compiler setup (GnuCOBOL `cobc -std=ibm -fsign=EBCDIC`)",
             "on public tasks: the canonical COBOL is compiled and the benchmark's own tests are",
             "run against it. This is not a measure of LegacyGuard's test generation.", ""]
    for suite, results in all_results["suites"].items():
        s = summarize(results, suite)
        lines += [f"## {suite}", "",
                  f"- tasks: {s['tasks']}",
                  f"- compiled with LegacyGuard flags: {s['compiled_with_legacy_flags']}",
                  f"- tasks fully passed (benchmark's own tests): {s['tasks_fully_passed']}",
                  f"- individual tests passed: {s['tests_passed']} of {s['tests_total']}", ""]
        lines += ["| task | tests | compiled | passed |", "| --- | --- | --- | --- |"]
        for r in results:
            lines.append(f"| `{r['task']}` | {r['tests_total']} | {r['compiled_legacy']} | "
                         f"{r['tests_passed']} |")
        lines.append("")
    (outdir / "external.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=0, help="random sample of tasks per suite (0 = all)")
    ap.add_argument("--seed", type=int, default=26, help="sampling seed")
    args = ap.parse_args()
    if shutil.which("cobc") is None:
        print("cobc not on PATH: this check needs GnuCOBOL (WSL Ubuntu / Linux)", file=sys.stderr)
        return 2
    fetch_if_missing()
    rng = random.Random(args.seed)

    jt = load_jsonl(CACHE / JAVATRANS)
    ccb = load_jsonl(CACHE / CCB)
    if args.n:
        jt = rng.sample(jt, min(args.n, len(jt)))
        ccb = rng.sample(ccb, min(args.n, len(ccb)))

    print(f"COBOL-JavaTrans: {len(jt)} tasks")
    jt_res = [run_javatrans_task(t) for t in jt]
    print(f"CobolCodeBench: {len(ccb)} tasks")
    ccb_res = [run_ccb_task(t) for t in ccb]

    all_results = {
        "note": "Canonical COBOL from each benchmark compiled with the LegacyGuard flags "
                "and checked with the benchmark's own tests; not a measure of test generation.",
        "cobc_version": shutil.which("cobc") and _cobc_version(),
        "suites": {"COBOL-JavaTrans": jt_res, "CobolCodeBench": ccb_res},
    }
    write_reports(all_results, all_results["note"])
    for suite, res in all_results["suites"].items():
        print(suite, summarize(res, suite))
    return 0


def _cobc_version() -> str:
    p = run_cmd(["cobc", "--version"], Path("."))
    return p.stdout.splitlines()[0] if p.stdout else "unknown"


if __name__ == "__main__":
    raise SystemExit(main())
