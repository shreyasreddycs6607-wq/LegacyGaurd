"""Run CBACT04C on GnuCOBOL with given input records, in a fresh temp folder per call."""
import subprocess
import tempfile
import threading
import time
from contextlib import nullcontext
from pathlib import Path

from runner import coverage
from runner.build import build
from runner.genrun import fault_env
from runner.paths import BUILD, FILES, INPUT_KEYS, MISSING, as_guest, program_env, sample_records

PARM_DATE = "2022071800"
LOAD_ENV = {"TCATBALF": "TCATIN", "XREFFILE": "XREFIN", "DISCGRP": "DISCIN", "ACCTFILE": "ACCTIN"}
_lock = threading.Lock()  # ponytail: one COBOL run at a time; per-run dirs would allow parallel


def _env(work: Path, lib: Path | None = None) -> dict:
    env = program_env()
    env.update({
        "COB_LIBRARY_PATH": f"{lib}:{BUILD}" if lib else str(BUILD),
        "COB_CURRENT_DATE": "2022/07/18 00:00:00",
        "GCOV_PREFIX": str(work),
        "GCOV_PREFIX_STRIP": "99",
        "DD_TRANSACT": str(work / "TRANSACT.dat"),
        "DD_ACCTOUT": str(work / "acct_out.txt"),
    })
    for key, src in LOAD_ENV.items():
        env[f"DD_{key}"] = str(work / f"{key}.idx")
        env[f"DD_{src}"] = str(work / f"{key}.txt")
    return env


def run_test(files: dict[str, list[str]] | None = None, timeout: float = 30, module: str = "CBACT04C", lib: Path | None = None,
             guest: bool = False) -> dict:
    """One run. lib: a folder whose changed copy of the program runs instead (genrun.compile_copy). guest: that copy came from a user."""
    if module != "CBACT04C":
        from runner import genrun
        return genrun.run(module, files, timeout, lib, guest)
    files = files or {}
    build()
    with nullcontext() if lib else _lock, tempfile.TemporaryDirectory(prefix="lg-run-") as tmp:
        work = Path(tmp)
        env = _env(work, lib)
        for key in INPUT_KEYS:
            recs = files.get(key)
            if recs is None or recs == MISSING:  # a MISSING file is loaded, then removed before the run
                recs = sample_records(key)
            reclen = FILES[key][1]
            (work / f"{key}.txt").write_text("".join(r.ljust(reclen)[:reclen] + "\n" for r in recs),
                                             encoding="latin-1", errors="replace")
        t0 = time.perf_counter()
        load = subprocess.run([str(BUILD / "LOADIDX")], cwd=work, env=env,
                              capture_output=True, encoding="latin-1", timeout=timeout)
        # loader coverage is not ours; remove anything it wrote
        for g in work.glob("*.gcda"):
            g.unlink()
        for key, recs in files.items():
            if recs == MISSING and key in LOAD_ENV:
                for f in work.glob(f"{key}.idx*"):
                    f.unlink()
            elif recs == MISSING and key == "TRANSACT":
                env["DD_TRANSACT"] = str(work / "no-such-folder" / "TRANSACT.dat")
        p = subprocess.run([str(BUILD / "RUNINT")], cwd=work, env={**env, **fault_env(module, files)},
                           capture_output=True, encoding="latin-1", timeout=timeout, **(as_guest(work, lib) if guest else {}))
        duration_ms = int((time.perf_counter() - t0) * 1000)
        if files.get("ACCTFILE") != MISSING:  # with no ACCTFILE there is nothing to unload (UNLOADACCT would hang)
            subprocess.run([str(BUILD / "UNLOADACCT")], cwd=work, env=env,
                           capture_output=True, encoding="latin-1", timeout=timeout)
        raw = (work / "TRANSACT.dat").read_bytes().decode("latin-1") if (work / "TRANSACT.dat").exists() else ""
        transact = [raw[i:i + 350] for i in range(0, len(raw), 350)]
        acct_out = work / "acct_out.txt"
        acct = [l.ljust(300) for l in acct_out.read_text(encoding="latin-1").split("\n") if l] if acct_out.exists() else []
        gcda = next(work.glob("*.gcda"), None)
        counts = coverage.lines_from_gcda(gcda) if gcda else {}
        if counts:
            coverage.remember_executable(counts)
        hit = {n for n, c in counts.items() if c > 0}
        executable = set(counts)
        return {
            "rc": p.returncode,
            "stdout": (load.stdout + p.stdout + p.stderr)[-20000:],
            "TRANSACT": transact,
            "ACCTFILE": acct,
            "duration_ms": duration_ms,
            "fault_fired": (work / "io_fault_fired").exists(),
            "lines_hit": sorted(hit),
            "executable": sorted(executable),
            "arms_hit": coverage.arms_hit(hit, executable, counts=counts) if counts else [],
        }
