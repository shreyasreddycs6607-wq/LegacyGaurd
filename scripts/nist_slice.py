"""Run the NIST CCVS85 file-I/O modules (SQ, IX, RL) under the LegacyGuard
compile-and-coverage setup and collect each program's own pass/fail counts.

For every generated .CBL program:
  * compile with the LegacyGuard flags plus coverage
    (`cobc -x -std=ibm -fsign=EBCDIC -g -A/--coverage -O0 -fno-lto -Q/--coverage`),
  * run it (stdin from its .DAT when present; COB_SWITCH_1=ON, COB_SWITCH_2=OFF;
    scratch XXXXX* files removed before each run, per the suite's own runner),
  * read `report.log` (the program's printed validation report) for its own
    pass/fail/deleted/inspect counts,
  * turn the .gcda into per-COBOL-line hit counts with gcov (the same
    per-line method runner/coverage.py uses for CBACT04C).

Writes cache/nist/nist_results.json. Needs cobc + gcov (Linux/WSL).

The suite is never sent to Gemini; it is not committed (see docs/ext-nist.md).
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NIST = ROOT / "cache" / "nist"

# Programs the suite's own runner (opensource-cobol report.pl) skips or that
# need treatment we do not reproduce.
SKIP = {"SQ207M"}
SKIP_34X0 = re.compile(r"^..[34]0")


def programs_in(module: str) -> list[Path]:
    d = NIST / module
    return sorted(d.glob("*.CBL")) if d.exists() else []


def lib_programs_in(module: str) -> list[Path]:
    d = NIST / module / "lib"
    return sorted(d.glob("*.CBL")) if d.exists() else []


def should_run(stem: str) -> bool:
    return not (SKIP_34X0.match(stem) or stem in SKIP)


def parse_report_log(text: str) -> dict:
    """The program's own printed counts (same patterns as the suite runner)."""
    counts = {"tests": 0, "passed": 0, "failed": 0, "deleted": 0, "inspect": 0}
    for line in text.splitlines():
        m = re.search(r"^\s*(\d+)\s+OF\s+(\d+)\s+TESTS WERE", line)
        if m:
            counts["passed"] += int(m.group(1))
            counts["tests"] += int(m.group(2))
        m = re.search(r"^\s*(\d+|NO)\s+TEST\(S\)\s+([A-Z]+)", line)
        if m:
            n = 0 if m.group(1) == "NO" else int(m.group(1))
            k = m.group(2).upper()
            if k == "FAILED":
                counts["failed"] += n
            elif k == "DELETED":
                counts["deleted"] += n
            elif k.startswith("REQUIRE"):
                counts["inspect"] += n
    return counts


def parse_gcov(path: Path) -> dict:
    """Per-COBOL-line hit counts from a .gcov file (gcov's line format:
    `execution_count:line:source`, '-' for non-executable lines)."""
    hits: dict[int, int] = {}
    executable = 0
    for line in path.read_text(errors="replace").splitlines():
        m = re.match(r"^\s*([0-9*#=-]+|\$\$\$):\s*(\d+):", line)
        if not m:
            continue
        count, ln = m.group(1), int(m.group(2))
        if count == "-":
            continue
        executable += 1
        if count in ("#####", "=====", "$$$"):
            hits.setdefault(ln, 0)
        else:
            hits[ln] = max(hits.get(ln, 0), int(count))
    hit = sum(1 for v in hits.values() if v > 0)
    return {"lines_total": executable, "lines_hit": hit,
            "line_pct": round(100 * hit / executable, 1) if executable else 0.0}


def run_one(src: Path, copy_dir: Path, work: Path) -> dict:
    stem = src.stem
    out = {"program": src.name, "compiled": 0, "ran": 0, "line_pct": None,
           "own_counts": None, "error": ""}
    for f in work.glob("XXXXX*"):
        f.unlink()
    p = subprocess.run(
        ["cobc", "-x", "-std=ibm", "-fsign=EBCDIC", "-g",
         "-A", "--coverage -fno-lto -O0", "-Q", "--coverage -fno-lto",
         "-I", str(copy_dir), "-o", "prog", str(src)],
        cwd=work, capture_output=True, text=True, timeout=120)
    if p.returncode != 0:
        err = (p.stderr or "").strip().splitlines()
        out["error"] = (err[0] if err else "compile failed")[:200]
        return out
    out["compiled"] = 1
    dat = src.with_suffix(".DAT")
    stdin = open(dat, "rb") if dat.exists() else subprocess.DEVNULL
    r = subprocess.run(["./prog"], cwd=work, capture_output=True, text=True,
                        timeout=180, stdin=stdin)
    if stdin != subprocess.DEVNULL:
        stdin.close()
    out["ran"] = 1 if r.returncode == 0 else 0
    out["error"] = r.stderr.strip()[:200] if r.returncode != 0 else ""
    report = work / "report.log"
    if report.exists():
        out["own_counts"] = parse_report_log(report.read_text(errors="replace"))
    # gcov: gcno/gcda were written into TMPDIR (set by the caller)
    gcda = sorted(work.glob("*.gcda"))
    if gcda:
        gcno = gcda[0].with_suffix(".gcno")
        cbl = work / f"{stem}.CBL"
        if cbl.exists():
            g = subprocess.run(["gcov", "-q", str(gcno)], cwd=work,
                               capture_output=True, text=True, timeout=60)
            gcov_file = work / f"{src.name}.gcov"
            if gcov_file.exists():
                out.update(parse_gcov(gcov_file))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--modules", nargs="+", default=["SQ", "IX", "RL"])
    args = ap.parse_args()
    if shutil.which("cobc") is None:
        print("cobc not on PATH: needs GnuCOBOL (Linux/WSL)", file=sys.stderr)
        return 2

    results = {}
    for module in args.modules:
        rows = []
        copy_dir = NIST / "copy"
        for lib in lib_programs_in(module):
            subprocess.run(["cobc", "-m", "-std=ibm", "-fsign=EBCDIC",
                            "-I", str(copy_dir), "-o", lib.stem + ".so", str(lib)],
                           capture_output=True, text=True, timeout=120)
        for src in programs_in(module):
            if not should_run(src.stem):
                rows.append({"program": src.name, "skipped": "suite runner skip list"})
                continue
            with tempfile.TemporaryDirectory() as w:
                wd = Path(w)
                os.environ["TMPDIR"] = str(wd)
                os.environ["COB_SWITCH_1"] = "ON"
                os.environ["COB_SWITCH_2"] = "OFF"
                os.environ["COB_CURRENT_DATE"] = "2022/07/18 00:00:00"
                # the program writes its report to report.log (X-055) in cwd
                rows.append(run_one(src, copy_dir, wd))
            print(f"{module} {src.name} done", file=sys.stderr)
        results[module] = rows

    NIST.mkdir(parents=True, exist_ok=True)
    (NIST / "nist_results.json").write_text(json.dumps(results, indent=2) + "\n")
    for module, rows in results.items():
        n = len(rows)
        ran = sum(1 for r in rows if r.get("ran"))
        compiled = sum(1 for r in rows if r.get("compiled"))
        pcts = [r["line_pct"] for r in rows if r.get("line_pct") is not None]
        print(f"{module}: {n} programs, {compiled} compiled, {ran} ran, "
              f"mean line coverage {sum(pcts)/len(pcts):.1f}% over {len(pcts)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
