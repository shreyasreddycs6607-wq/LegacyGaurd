"""Unified test runner for all supported CardDemo batch programs.

Each program gets run in a fresh temp directory with:
- Input text files written, then loaded into indexed files by the appropriate loader
- DD_* env vars bound to the indexed (or sequential) files
- COB_CURRENT_DATE pinned to avoid non-determinism
- Output files collected and returned

Output fields that vary between runs even with pinned date:
- TRAN-ORIG-TS, TRAN-PROC-TS: GnuCOBOL uses FUNCTION CURRENT-DATE which reads
  wall-clock time even when COB_CURRENT_DATE is set for DATE/TIME (they differ).
  These are masked in parity.py.
"""
import os
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from runner import coverage
from runner.paths import BUILD, DATA, SAMPLES, CPY

_lock = threading.Lock()
COB_DATE = "2022/07/18 00:00:00"

# Whether the per-program modules have been compiled
_built = set()


def _ensure_built(module_id: str):
    if module_id not in _built:
        from runner.build_all import build_all
        errs = build_all()
        if module_id in errs:
            raise RuntimeError(f"Compile error for {module_id}: {errs[module_id]}")
        _built.update({
            "CBACT02C", "CBACT03C", "CBCUS01C",
            "CBTRN01C", "CBTRN02C", "CBTRN03C", "CBACT01C",
        })


def _base_env(work: Path) -> dict:
    env = dict(os.environ)
    env.update({
        "COB_LIBRARY_PATH": str(BUILD),
        "COB_CURRENT_DATE": COB_DATE,
        "GCOV_PREFIX": str(work),
        "GCOV_PREFIX_STRIP": "99",
    })
    return env


def _run(exe: list, work: Path, env: dict, timeout: int = 60) -> subprocess.CompletedProcess:
    return subprocess.run(exe, cwd=work, env=env, capture_output=True, text=True, timeout=timeout)


def _write_or_copy(work: Path, filename: str, records: list | None, reclen: int, fixed: bool = False) -> Path:
    """Write record list to work dir, or copy from DATA if records is None.

    fixed=True is for ORGANIZATION IS SEQUENTIAL files: records are reclen bytes back to back with no
    newline, because the program reads exactly reclen bytes per record (a newline shifts every later record).
    """
    path = work / filename
    nl = "" if fixed else chr(10)
    if records is None:
        src = DATA / filename
        records = src.read_text().splitlines() if src.exists() else []
        if not src.exists() and not fixed:
            path.write_text("")
            return path
    path.write_text("".join(r.ljust(reclen)[:reclen] + nl for r in records))
    return path


def _gcov_result(work: Path) -> tuple[set, dict]:
    gcda = next(work.glob("*.gcda"), None)
    counts = coverage.lines_from_gcda(gcda) if gcda else {}
    if counts:
        coverage.remember_executable(counts)
    hit = {n for n, c in counts.items() if c > 0}
    return hit, counts


def run_cbact02c(files: dict | None = None, timeout: int = 30) -> dict:
    """Run CBACT02C: reads CARDFILE, displays to stdout."""
    files = files or {}
    _ensure_built("CBACT02C")
    with _lock, tempfile.TemporaryDirectory(prefix="lg-cbact02c-") as tmp:
        work = Path(tmp)
        env = _base_env(work)
        card_txt = _write_or_copy(work, "carddata.txt", files.get("CARDFILE"), 150)
        env["DD_CARDIN"] = str(card_txt)
        env["DD_CARDFILE"] = str(work / "CARDFILE.idx")
        load = _run([str(BUILD / "LOADCARD")], work, env)
        for g in work.glob("*.gcda"):
            g.unlink()
        t0 = time.perf_counter()
        p = _run([str(BUILD / "CBACT02C")], work, env, timeout)
        dur = int((time.perf_counter() - t0) * 1000)
        hit, counts = _gcov_result(work)
        return {
            "rc": p.returncode,
            "stdout": (load.stdout + p.stdout + p.stderr)[-20000:],
            "CARDFILE_OUT": [],
            "duration_ms": dur,
            "lines_hit": sorted(hit),
            "executable": sorted(counts),
            "arms_hit": coverage.arms_hit(hit, set(counts)) if counts else [],
        }


def run_cbact03c(files: dict | None = None, timeout: int = 30) -> dict:
    """Run CBACT03C: reads XREFFILE, displays to stdout."""
    files = files or {}
    _ensure_built("CBACT03C")
    with _lock, tempfile.TemporaryDirectory(prefix="lg-cbact03c-") as tmp:
        work = Path(tmp)
        env = _base_env(work)
        empty = work / "empty.txt"
        empty.write_text("")
        xref_txt = _write_or_copy(work, "cardxref.txt", files.get("XREFFILE"), 50)
        env["DD_XREFIN"] = str(xref_txt)
        env["DD_XREFFILE"] = str(work / "XREFFILE.idx")
        # LOADIDX also expects these env vars; set them to empty/dummy paths
        env["DD_TCATIN"] = str(empty)
        env["DD_DISCIN"] = str(empty)
        env["DD_ACCTIN"] = str(empty)
        env["DD_TCATBALF"] = str(work / "TCATBALF.idx")
        env["DD_DISCGRP"] = str(work / "DISCGRP.idx")
        env["DD_ACCTFILE"] = str(work / "ACCTFILE.idx")
        load = _run([str(BUILD / "LOADIDX")], work, env)
        for g in work.glob("*.gcda"):
            g.unlink()
        t0 = time.perf_counter()
        p = _run([str(BUILD / "CBACT03C")], work, env, timeout)
        dur = int((time.perf_counter() - t0) * 1000)
        hit, counts = _gcov_result(work)
        return {
            "rc": p.returncode,
            "stdout": (load.stdout + p.stdout + p.stderr)[-20000:],
            "duration_ms": dur,
            "lines_hit": sorted(hit),
            "executable": sorted(counts),
            "arms_hit": coverage.arms_hit(hit, set(counts)) if counts else [],
        }


def run_cbcus01c(files: dict | None = None, timeout: int = 30) -> dict:
    """Run CBCUS01C: reads CUSTFILE, displays to stdout."""
    files = files or {}
    _ensure_built("CBCUS01C")
    with _lock, tempfile.TemporaryDirectory(prefix="lg-cbcus01c-") as tmp:
        work = Path(tmp)
        env = _base_env(work)
        cust_txt = _write_or_copy(work, "custdata.txt", files.get("CUSTFILE"), 500)
        env["DD_CUSTIN"] = str(cust_txt)
        env["DD_CUSTFILE"] = str(work / "CUSTFILE.idx")
        load = _run([str(BUILD / "LOADCUST")], work, env)
        for g in work.glob("*.gcda"):
            g.unlink()
        t0 = time.perf_counter()
        p = _run([str(BUILD / "CBCUS01C")], work, env, timeout)
        dur = int((time.perf_counter() - t0) * 1000)
        hit, counts = _gcov_result(work)
        return {
            "rc": p.returncode,
            "stdout": (load.stdout + p.stdout + p.stderr)[-20000:],
            "duration_ms": dur,
            "lines_hit": sorted(hit),
            "executable": sorted(counts),
            "arms_hit": coverage.arms_hit(hit, set(counts)) if counts else [],
        }


def run_cbtrn01c(files: dict | None = None, timeout: int = 60) -> dict:
    """Run CBTRN01C: reads daily transactions + 5 lookup files, writes to stdout."""
    files = files or {}
    _ensure_built("CBTRN01C")
    with _lock, tempfile.TemporaryDirectory(prefix="lg-cbtrn01c-") as tmp:
        work = Path(tmp)
        env = _base_env(work)
        empty = work / "empty.txt"
        empty.write_text("")

        # Sequential input
        daly_txt = _write_or_copy(work, "dailytran.txt", files.get("DALYTRAN"), 350, fixed=True)
        env["DD_DALYTRAN"] = str(daly_txt)

        # Load CUSTFILE
        cust_txt = _write_or_copy(work, "custdata.txt", files.get("CUSTFILE"), 500)
        env["DD_CUSTIN"] = str(cust_txt)
        env["DD_CUSTFILE"] = str(work / "CUSTFILE.idx")
        load_cust = _run([str(BUILD / "LOADCUST")], work, env)

        # Load CARDFILE
        card_txt = _write_or_copy(work, "carddata.txt", files.get("CARDFILE"), 150)
        env["DD_CARDIN"] = str(card_txt)
        env["DD_CARDFILE"] = str(work / "CARDFILE.idx")
        load_card = _run([str(BUILD / "LOADCARD")], work, env)

        # Load XREFFILE + ACCTFILE via LOADIDX
        xref_txt = _write_or_copy(work, "cardxref.txt", files.get("XREFFILE"), 50)
        env["DD_XREFIN"] = str(xref_txt)
        env["DD_XREFFILE"] = str(work / "XREFFILE.idx")
        acct_txt = _write_or_copy(work, "acctdata.txt", files.get("ACCTFILE"), 300)
        env["DD_ACCTIN"] = str(acct_txt)
        env["DD_ACCTFILE"] = str(work / "ACCTFILE.idx")
        env["DD_TCATIN"] = str(empty)
        env["DD_DISCIN"] = str(empty)
        env["DD_TCATBALF"] = str(work / "TCATBALF.idx")
        env["DD_DISCGRP"] = str(work / "DISCGRP.idx")
        load_idx = _run([str(BUILD / "LOADIDX")], work, env)

        # Load empty TRANFILE (CBTRN01C reads existing transactions)
        env["DD_TRANIN"] = str(empty)
        env["DD_TRANFILE"] = str(work / "TRANFILE.idx")
        load_tran = _run([str(BUILD / "LOADTRAN")], work, env)

        for g in work.glob("*.gcda"):
            g.unlink()
        t0 = time.perf_counter()
        p = _run([str(BUILD / "CBTRN01C")], work, env, timeout)
        dur = int((time.perf_counter() - t0) * 1000)
        hit, counts = _gcov_result(work)
        combined = (load_cust.stdout + load_card.stdout + load_idx.stdout +
                    load_tran.stdout + p.stdout + p.stderr)[-20000:]
        return {
            "rc": p.returncode,
            "stdout": combined,
            "duration_ms": dur,
            "lines_hit": sorted(hit),
            "executable": sorted(counts),
            "arms_hit": coverage.arms_hit(hit, set(counts)) if counts else [],
        }


def run_cbtrn02c(files: dict | None = None, timeout: int = 60) -> dict:
    """Run CBTRN02C: validates and posts daily transactions."""
    files = files or {}
    _ensure_built("CBTRN02C")
    with _lock, tempfile.TemporaryDirectory(prefix="lg-cbtrn02c-") as tmp:
        work = Path(tmp)
        env = _base_env(work)
        empty = work / "empty.txt"
        empty.write_text("")

        # Sequential inputs/outputs
        daly_txt = _write_or_copy(work, "dailytran.txt", files.get("DALYTRAN"), 350, fixed=True)
        env["DD_DALYTRAN"] = str(daly_txt)
        env["DD_DALYREJS"] = str(work / "dalyrejs.txt")

        # Load empty TRANFILE (output target)
        env["DD_TRANIN"] = str(empty)
        env["DD_TRANFILE"] = str(work / "TRANFILE.idx")
        load_tran = _run([str(BUILD / "LOADTRAN")], work, env)

        # Load XREFFILE + ACCTFILE + TCATBALF via LOADIDX
        xref_txt = _write_or_copy(work, "cardxref.txt", files.get("XREFFILE"), 50)
        env["DD_XREFIN"] = str(xref_txt)
        env["DD_XREFFILE"] = str(work / "XREFFILE.idx")
        acct_txt = _write_or_copy(work, "acctdata.txt", files.get("ACCTFILE"), 300)
        env["DD_ACCTIN"] = str(acct_txt)
        env["DD_ACCTFILE"] = str(work / "ACCTFILE.idx")
        tcat_txt = _write_or_copy(work, "tcatbal.txt", files.get("TCATBALF"), 50)
        env["DD_TCATIN"] = str(tcat_txt)
        env["DD_TCATBALF"] = str(work / "TCATBALF.idx")
        env["DD_DISCIN"] = str(empty)
        env["DD_DISCGRP"] = str(work / "DISCGRP.idx")
        load_idx = _run([str(BUILD / "LOADIDX")], work, env)

        for g in work.glob("*.gcda"):
            g.unlink()
        t0 = time.perf_counter()
        p = _run([str(BUILD / "CBTRN02C")], work, env, timeout)
        dur = int((time.perf_counter() - t0) * 1000)

        rejs_path = work / "dalyrejs.txt"
        rejects = rejs_path.read_text().splitlines() if rejs_path.exists() else []

        hit, counts = _gcov_result(work)
        return {
            "rc": p.returncode,
            "stdout": (load_tran.stdout + load_idx.stdout + p.stdout + p.stderr)[-20000:],
            "DALYREJS": rejects,
            "duration_ms": dur,
            "lines_hit": sorted(hit),
            "executable": sorted(counts),
            "arms_hit": coverage.arms_hit(hit, set(counts)) if counts else [],
        }


def run_cbtrn03c(files: dict | None = None, timeout: int = 60) -> dict:
    """Run CBTRN03C: prints transaction detail report."""
    files = files or {}
    _ensure_built("CBTRN03C")
    with _lock, tempfile.TemporaryDirectory(prefix="lg-cbtrn03c-") as tmp:
        work = Path(tmp)
        env = _base_env(work)
        empty = work / "empty.txt"
        empty.write_text("")

        # Sequential TRANFILE input (use dailytran.txt as the transaction data)
        tran_txt = _write_or_copy(work, "tranfile.txt", files.get("TRANFILE"), 350)
        env["DD_TRANFILE"] = str(tran_txt)

        # Date parameters file
        dateparm = work / "dateparm.txt"
        dateparm.write_text("2022-01-01 2022-12-31".ljust(80))
        env["DD_DATEPARM"] = str(dateparm)

        # Output report
        env["DD_TRANREPT"] = str(work / "tranrept.txt")

        # Load TRANTYPE + TRANCATG via LOADTYPE
        ttype_txt = _write_or_copy(work, "trantype.txt", files.get("TRANTYPE"), 60)
        tcat_txt = _write_or_copy(work, "trancatg.txt", files.get("TRANCATG"), 60)
        env["DD_TTYPEIN"] = str(ttype_txt)
        env["DD_TCATIN2"] = str(tcat_txt)
        env["DD_TRANTYPE"] = str(work / "TRANTYPE.idx")
        env["DD_TRANCATG"] = str(work / "TRANCATG.idx")
        load_type = _run([str(BUILD / "LOADTYPE")], work, env)

        # Load CARDXREF via LOADIDX (CBTRN03C uses CARDXREF env var)
        xref_txt = _write_or_copy(work, "cardxref.txt", files.get("XREFFILE"), 50)
        env["DD_XREFIN"] = str(xref_txt)
        # LOADIDX writes to DD_XREFFILE; CBTRN03C reads DD_CARDXREF — set both to same path
        xref_idx = str(work / "CARDXREF.idx")
        env["DD_XREFFILE"] = xref_idx
        env["DD_CARDXREF"] = xref_idx
        env["DD_TCATIN"] = str(empty)
        env["DD_DISCIN"] = str(empty)
        env["DD_ACCTIN"] = str(empty)
        env["DD_TCATBALF"] = str(work / "TCATBALF.idx")
        env["DD_DISCGRP"] = str(work / "DISCGRP.idx")
        env["DD_ACCTFILE"] = str(work / "ACCTFILE.idx")
        load_idx = _run([str(BUILD / "LOADIDX")], work, env)

        for g in work.glob("*.gcda"):
            g.unlink()
        t0 = time.perf_counter()
        p = _run([str(BUILD / "CBTRN03C")], work, env, timeout)
        dur = int((time.perf_counter() - t0) * 1000)

        rept_path = work / "tranrept.txt"
        report = rept_path.read_text(errors="replace").splitlines() if rept_path.exists() else []

        hit, counts = _gcov_result(work)
        return {
            "rc": p.returncode,
            "stdout": (load_type.stdout + load_idx.stdout + p.stdout + p.stderr)[-20000:],
            "TRANREPT": report,
            "duration_ms": dur,
            "lines_hit": sorted(hit),
            "executable": sorted(counts),
            "arms_hit": coverage.arms_hit(hit, set(counts)) if counts else [],
        }


def run_cbact01c(files: dict | None = None, timeout: int = 60) -> dict:
    """Run CBACT01C: reads ACCTFILE, reformats dates, writes multiple outputs."""
    files = files or {}
    _ensure_built("CBACT01C")
    with _lock, tempfile.TemporaryDirectory(prefix="lg-cbact01c-") as tmp:
        work = Path(tmp)
        env = _base_env(work)
        empty = work / "empty.txt"
        empty.write_text("")

        # Load ACCTFILE via LOADIDX
        acct_txt = _write_or_copy(work, "acctdata.txt", files.get("ACCTFILE"), 300)
        env["DD_ACCTIN"] = str(acct_txt)
        env["DD_ACCTFILE"] = str(work / "ACCTFILE.idx")
        env["DD_TCATIN"] = str(empty)
        env["DD_XREFIN"] = str(empty)
        env["DD_DISCIN"] = str(empty)
        env["DD_TCATBALF"] = str(work / "TCATBALF.idx")
        env["DD_XREFFILE"] = str(work / "XREFFILE.idx")
        env["DD_DISCGRP"] = str(work / "DISCGRP.idx")
        load_idx = _run([str(BUILD / "LOADIDX")], work, env)

        # Output files
        env["DD_OUTFILE"] = str(work / "outfile.txt")
        env["DD_ARRYFILE"] = str(work / "arryfile.txt")
        env["DD_VBRCFILE"] = str(work / "vbrcfile.txt")

        for g in work.glob("*.gcda"):
            g.unlink()
        t0 = time.perf_counter()
        p = _run([str(BUILD / "CBACT01C")], work, env, timeout)
        dur = int((time.perf_counter() - t0) * 1000)

        outfile_path = work / "outfile.txt"
        outfile = outfile_path.read_text(errors="replace").splitlines() if outfile_path.exists() else []

        hit, counts = _gcov_result(work)
        return {
            "rc": p.returncode,
            "stdout": (load_idx.stdout + p.stdout + p.stderr)[-20000:],
            "OUTFILE": outfile,
            "duration_ms": dur,
            "lines_hit": sorted(hit),
            "executable": sorted(counts),
            "arms_hit": coverage.arms_hit(hit, set(counts)) if counts else [],
        }


# Dispatch table
RUNNERS = {
    "CBACT02C": run_cbact02c,
    "CBACT03C": run_cbact03c,
    "CBCUS01C": run_cbcus01c,
    "CBTRN01C": run_cbtrn01c,
    "CBTRN02C": run_cbtrn02c,
    "CBTRN03C": run_cbtrn03c,
    "CBACT01C": run_cbact01c,
}


def run_module(module_id: str, files: dict | None = None, timeout: int = 60) -> dict:
    """Unified entry point: run any supported CardDemo program."""
    runner = RUNNERS.get(module_id)
    if runner is None:
        raise ValueError(f"No runner for {module_id}")
    return runner(files, timeout=timeout)
