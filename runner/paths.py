import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
CPY = SAMPLES / "cpy"
DATA = SAMPLES / "data"
SOURCE = SAMPLES / "CBACT04C.cbl"
BUILD = ROOT / "build"
HARNESS = Path(__file__).resolve().parent / "harness"

# File key -> (copybook, record length, sample data file)
FILES = {
    "TCATBALF": ("CVTRA01Y", 50, "tcatbal.txt"),
    "XREFFILE": ("CVACT03Y", 50, "cardxref.txt"),
    "DISCGRP": ("CVTRA02Y", 50, "discgrp.txt"),
    "ACCTFILE": ("CVACT01Y", 300, "acctdata.txt"),
    "TRANSACT": ("CVTRA05Y", 350, None),
}
INPUT_KEYS = ["TCATBALF", "XREFFILE", "DISCGRP", "ACCTFILE"]
# A file given as MISSING is not there when the program runs, so its OPEN fails. That reaches the
# OPEN-error arms, which no record contents can. TRANSACT (the output) can be MISSING too.
MISSING = "missing"
FAULT_KEYS = INPUT_KEYS + ["TRANSACT"]
# Test data may also hold IO_FAULT: "<file key> <operation> <status>[ #n]", e.g. "ACCTFILE REWRITE 30": that
# operation then fails with that file status, or only the nth statement doing it (runner/harness/IOFAULT.c). It reaches the READ, WRITE and CLOSE error arms.
IO_FAULT = "IO_FAULT"


def sample_records(key: str) -> list[str]:
    reclen, name = FILES[key][1], FILES[key][2]
    lines = (DATA / name).read_text().splitlines()
    return [l.ljust(reclen)[:reclen] for l in lines if l.strip()]


SECRET = re.compile(r"KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL", re.I)
GUEST_UID = 64000 + os.getpid() % 1000  # used by nothing else, so that whatever a program leaves running can be stopped


def program_env() -> dict:
    """The server's settings for a program it runs, without its keys: COBOL can read any of them with ACCEPT ... FROM ENVIRONMENT."""
    return {k: v for k, v in os.environ.items() if not SECRET.search(k)}


def as_guest(work: Path, lib: Path | None = None) -> dict:
    """subprocess arguments that run uploaded code as a user who cannot read the server's memory, where the server is root."""
    if not hasattr(os, "geteuid") or os.geteuid() != 0:
        return {}
    for p in (work, *work.rglob("*")):
        os.chown(p, GUEST_UID, GUEST_UID)
    if lib:
        lib.chmod(0o755)
        for p in lib.iterdir():
            p.chmod(0o755)
    return {"user": GUEST_UID, "group": GUEST_UID, "extra_groups": []}
