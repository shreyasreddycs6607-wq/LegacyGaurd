"""Static triage of COBOL files: what they use, and whether the batch pipeline could take them.

    python scripts/assess_cobol.py <dir-or-files...> [--cpy DIR ...] [--compile]

Prints a markdown table (names and counts only, never source text).
Compile column: 'not run' unless --compile is given AND cobc is on PATH.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from engine.modules import classify  # noqa: E402  (same CICS/SQL rule the app uses)

NAME = r"([A-Za-z0-9][A-Za-z0-9-]*)"


def code_lines(text: str) -> list[str]:
    """Fixed or free format: drop blank lines and comment lines (* or / in column 7, or *> at start)."""
    out = []
    for ln in text.splitlines():
        if not ln.strip():
            continue
        s = ln.lstrip()
        if s.startswith("*>") or (len(ln) > 6 and ln[6] in "*/") or ln.startswith("*"):
            continue
        out.append(ln)
    return out


_SYS = {"DATE", "TIME", "DAY", "DAY-OF-WEEK", "ARGUMENT-NUMBER", "ARGUMENT-VALUE", "COMMAND-LINE", "ENVIRONMENT", "ENVIRONMENT-NAME", "ENVIRONMENT-VALUE"}


def _accepts_from_system(after: str) -> bool:
    """ACCEPT x FROM DATE/ENVIRONMENT/... (FROM within the next few tokens, possibly on the next line)."""
    t = [w.upper().strip(".") for w in after.split()[:5]]
    return "FROM" in t[:-1] and t[t.index("FROM") + 1] in _SYS


def assess(text: str) -> dict:
    code = "\n".join(code_lines(text))
    status, reason = classify(code)
    execs = sorted({m.upper() for m in re.findall(r"(?<![-\w])EXEC\s+(CICS|SQL|SQLIMS|DLI)(?![\w-])", code, re.I)})
    accept_kbd = any(
        not _accepts_from_system(code[m.end(): m.end() + 200]) for m in re.finditer(r"(?<![-\w'\"])ACCEPT(?![-\w'\"])", code, re.I)
    )
    screen = bool(re.search(r"SCREEN\s+SECTION", code, re.I)) or bool(re.search(r"\bFROM\s+CRT\b", code, re.I))
    if not code_lines(text):
        status, reason = "unsupported", "Empty file."
    elif status == "ok" and (screen or accept_kbd):
        status, reason = "unsupported", "Needs a terminal (SCREEN SECTION or ACCEPT from the keyboard)."
    return {
        "lines": len(code_lines(text)),
        "execs": execs,
        "files": sorted(set(re.findall(r"ASSIGN\s+TO\s+['\"]?" + NAME, code, re.I))),
        "copybooks": sorted(set(re.findall(r"\bCOPY\s+" + NAME, code, re.I))),
        "calls": sorted(set(re.findall(r"\bCALL\s+['\"]" + NAME, code, re.I))),
        "using": bool(re.search(r"PROCEDURE\s+DIVISION\s+USING", code, re.I)),
        "static": "candidate" if status == "ok" else "blocked",
        "why": reason,
    }


def try_compile(path: Path, cpy: list[Path]) -> str:
    """'yes' / 'no: <first error line>' / 'not run'. Same flags as the app."""
    cobc = shutil.which("cobc")
    if not cobc:
        return "not run"
    with tempfile.TemporaryDirectory() as td:
        cmd = [cobc, "-m", "-std=ibm", "-fsign=EBCDIC", "-o", str(Path(td) / "x.so")]
        for d in cpy:
            cmd += ["-I", str(d)]
        r = subprocess.run(cmd + [str(path)], capture_output=True, text=True, timeout=120)
    if r.returncode == 0:
        return "yes"
    err = next((ln for ln in r.stderr.splitlines() if "error" in ln.lower()), r.stderr.strip()[:80])
    return "no: " + re.sub(r"^.*?:\d+: ", "", err)[:90]


def collect(paths: list[str]) -> list[Path]:
    out: list[Path] = []
    for p in map(Path, paths):
        out += sorted(p.rglob("*.cbl")) if p.is_dir() else [p]
    return out


def table(files: list[Path], cpy: list[Path], do_compile: bool) -> str:
    rows = ["| Program | Lines | Files used | Copybooks | Static verdict | Compiles |", "|---|---|---|---|---|---|"]
    for f in files:
        a = assess(f.read_text(encoding="latin-1"))
        verdict = a["static"] if a["static"] == "candidate" else "blocked: " + (", ".join("EXEC " + e for e in a["execs"]) or a["why"][:90])
        comp = try_compile(f, cpy) if do_compile else "not run"
        rows.append(f"| {f.stem} | {a['lines']} | {', '.join(a['files']) or '-'} | {', '.join(a['copybooks']) or '-'} | {verdict} | {comp} |")
    return "\n".join(rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--cpy", nargs="*", default=[])
    ap.add_argument("--compile", action="store_true")
    a = ap.parse_args()
    print(table(collect(a.paths), [Path(c) for c in a.cpy], a.compile))
