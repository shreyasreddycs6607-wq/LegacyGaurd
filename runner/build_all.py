"""Compile all supported CardDemo batch programs and shared harness pieces.

Usage:  python -m runner.build_all [--force]
"""
import shutil
import subprocess
import sys
from pathlib import Path

from runner.paths import BUILD, CPY, HARNESS, SAMPLES

PROGRAMS = {
    "CBACT02C": {"copies": ["CVACT02Y"]},
    "CBACT03C": {"copies": ["CVACT03Y"]},
    "CBCUS01C": {"copies": ["CVCUS01Y"]},
    "CBTRN01C": {"copies": ["CVTRA06Y", "CVCUS01Y", "CVACT03Y", "CVACT02Y", "CVACT01Y", "CVTRA05Y"]},
    "CBTRN02C": {"copies": ["CVTRA06Y", "CVTRA05Y", "CVACT03Y", "CVACT01Y", "CVTRA01Y"]},
    "CBTRN03C": {"copies": ["CVTRA05Y", "CVACT03Y", "CVTRA03Y", "CVTRA04Y", "CVTRA07Y"]},
    "CBACT01C": {"copies": ["CVACT01Y", "CODATECN"]},
}

HARNESS_PROGRAMS = [
    # (args_list, description)
    (["-x", "-free", "-o", "LOADCARD", str(HARNESS / "LOADCARD.cob")], "LOADCARD"),
    (["-x", "-free", "-o", "LOADCUST", str(HARNESS / "LOADCUST.cob")], "LOADCUST"),
    (["-x", "-free", "-o", "LOADTRAN", str(HARNESS / "LOADTRAN.cob")], "LOADTRAN"),
    (["-x", "-free", "-o", "LOADTYPE", str(HARNESS / "LOADTYPE.cob")], "LOADTYPE"),
    (["-m", "-free", "-o", "COBDATFT.so", str(HARNESS / "COBDATFT.cob")], "COBDATFT stub"),
]


class CompileError(Exception):
    pass


def cobc(args, cwd=BUILD):
    return subprocess.run(["cobc", *args], cwd=cwd, capture_output=True, text=True)


def build_all(force=False):
    BUILD.mkdir(exist_ok=True)
    errors = {}

    # Build new harness tools
    for args, desc in HARNESS_PROGRAMS:
        p = cobc(args)
        if p.returncode != 0:
            errors[desc] = p.stderr or p.stdout
            print(f"FAILED {desc}: {errors[desc][:200]}", file=sys.stderr)
        else:
            print(f"built {desc}")

    # Build each program module
    for mid, cfg in PROGRAMS.items():
        src = SAMPLES / f"{mid}.cbl"
        if not src.exists():
            errors[mid] = f"{src} not found"
            continue
        dst = BUILD / f"{mid}.cbl"
        shutil.copy(src, dst)
        args = ["-m", "-std=ibm", "-fsign=EBCDIC", "-g",
                "-A", "--coverage -fno-lto -O0", "-Q", "--coverage -fno-lto",
                "-I", str(CPY), "-o", f"{mid}.so", f"{mid}.cbl"]
        p = cobc(args)
        if p.returncode != 0:
            errors[mid] = p.stderr or p.stdout
            print(f"FAILED {mid}: {errors[mid][:300]}", file=sys.stderr)
        else:
            print(f"built {mid}.so")
            # run_all.py runs each program as a standalone executable, so build that too.
            exe = ["-x" if x == "-m" else x for x in args]
            exe[exe.index(f"{mid}.so")] = mid
            p = cobc(exe)
            if p.returncode != 0:
                errors[mid] = p.stderr or p.stdout
                print(f"FAILED {mid} executable: {errors[mid][:300]}", file=sys.stderr)
            else:
                print(f"built {mid}")

    return errors


if __name__ == "__main__":
    errs = build_all(force="--force" in sys.argv)
    if errs:
        print(f"\n{len(errs)} error(s):", list(errs.keys()))
        sys.exit(1)
    print("All built successfully")
