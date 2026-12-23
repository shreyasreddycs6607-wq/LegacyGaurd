"""Compile CBACT04C (with coverage) and the harness once into build/."""
import shutil
import subprocess
import sys

from runner.paths import BUILD, CPY, HARNESS, SOURCE


class CompileError(Exception):
    def __init__(self, message: str, full: str = ""):
        super().__init__(message)
        self.full = full or message  # everything the compiler said


def cobc(args: list[str], cwd=BUILD) -> subprocess.CompletedProcess:
    return subprocess.run(["cobc", *args], cwd=cwd, capture_output=True, text=True)


def build(force: bool = False) -> None:
    if not force and (BUILD / "CBACT04C.so").exists() and (BUILD / "RUNINT").exists():
        return
    BUILD.mkdir(exist_ok=True)
    src = BUILD / "CBACT04C.cbl"
    shutil.copy(SOURCE, src)  # gcov maps lines to this copy; numbering matches samples/
    # -fdefaultbyte=32: CBACT04C STRINGs into TRAN-DESC without padding, so the rest of the field is
    # whatever the record area held. Pin it to spaces; GitHub's runner otherwise leaves NUL bytes.
    steps = [
        ["-m", "-std=ibm", "-fsign=EBCDIC", "-fdefaultbyte=32", "-g", "-A", "--coverage -fno-lto -O0",
         "-Q", "--coverage -fno-lto", "-I", str(CPY), "-o", "CBACT04C.so", "CBACT04C.cbl"],
        ["-x", "-free", "-o", "RUNINT", str(HARNESS / "RUNINT.cob")],
        ["-x", "-free", "-o", "LOADIDX", str(HARNESS / "LOADIDX.cob")],
        ["-x", "-free", "-o", "UNLOADACCT", str(HARNESS / "UNLOADACCT.cob")],
        ["-m", "-free", "-o", "CEE3ABD.so", str(HARNESS / "CEE3ABD.cob")],
    ]
    for args in steps:
        p = cobc(args)
        if p.returncode != 0:
            raise CompileError(p.stderr or p.stdout)


def cobc_version() -> str:
    try:
        out = subprocess.run(["cobc", "--version"], capture_output=True, text=True).stdout
        return out.splitlines()[0] if out else "unknown"
    except FileNotFoundError:
        return "not installed"


if __name__ == "__main__":
    build(force="--force" in sys.argv)
    print("built", sorted(p.name for p in BUILD.iterdir()))
