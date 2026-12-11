"""Module registry: which COBOL programs the app knows, and whether each can run.

Status: ready (has a test harness and compiles), unsupported (CICS, SQL or no harness yet),
failed (cobc rejects it). Only CBACT04C has a hand-written harness today; other programs become
ready once runner/gen_harness.py (another teammate's work) exists and can build them.
"""
import importlib.util
import re
import subprocess
from pathlib import Path
from typing import Protocol

from engine import db
from runner.paths import CPY, SOURCE

BUNDLED = {"CBACT04C": (SOURCE, CPY)}


class Harness(Protocol):
    """What the API needs from a harness generator."""
    def build(self, module_id: str, source: Path, copy_dir: Path) -> None: ...


def get_harness(module_id: str) -> Harness | None:
    """Harness for a module, or None. CBACT04C uses runner.build; others use runner.gen_harness if present."""
    if module_id in BUNDLED:
        return None  # handled by runner.build.build() directly
    if importlib.util.find_spec("runner.gen_harness") is None:
        return None
    return importlib.import_module("runner.gen_harness")  # expected to expose build(module_id, source, copy_dir)


def store_dir() -> Path:
    return db.DB_PATH.parent / "modules"


def classify(text: str) -> tuple[str, str]:
    """('ok', '') or ('unsupported', reason) from the source text alone (no compiler needed)."""
    if re.search(r"EXEC\s+CICS", text, re.I):
        return "unsupported", "It uses EXEC CICS (online transaction calls). GnuCOBOL cannot run those, so this prototype covers batch programs only."
    if re.search(r"EXEC\s+SQL", text, re.I):
        return "unsupported", "It uses EXEC SQL (embedded database calls). GnuCOBOL cannot run those without a database setup this prototype does not have."
    return "ok", ""


def program_id(text: str) -> str:
    m = re.search(r"PROGRAM-ID\.\s*([\w-]+)", text, re.I)
    return re.sub(r"[^A-Z0-9-]", "", m.group(1).upper()) if m else ""


def _upsert(mid, name, source, copy_dir, status, reason):
    db.execute("INSERT INTO modules (id, name, source_path, copy_dir, status, reason) VALUES (?,?,?,?,?,?)"
               " ON CONFLICT(id) DO UPDATE SET name=excluded.name, source_path=excluded.source_path,"
               " copy_dir=excluded.copy_dir, status=excluded.status, reason=excluded.reason",
               (mid, name, str(source), str(copy_dir), status, reason))


def ensure_bundled() -> None:
    for mid, (src, cpy) in BUNDLED.items():
        _upsert(mid, mid, src, cpy, "ready", "")


def list_modules() -> list[dict]:
    ensure_bundled()
    return [{"id": r["id"], "name": r["name"], "status": r["status"], "reason": r["reason"]}
            for r in db.query("SELECT * FROM modules ORDER BY id")]


def get(mid: str) -> dict | None:
    ensure_bundled()
    r = db.query("SELECT * FROM modules WHERE id=?", (mid,))
    return r[0] if r else None


def upload_id(filename: str, text: str) -> str:
    """The module id an upload would get: its PROGRAM-ID, else its cleaned file name."""
    return program_id(text) or re.sub(r"[^A-Z0-9-]", "", Path(filename).stem.upper()) or "UPLOAD"


def register_upload(filename: str, text: str, copybooks: dict[str, str]) -> dict:
    """Store an uploaded program, decide its status, and return the registry row."""
    mid = upload_id(filename, text)
    if mid in BUNDLED:
        return get(mid)
    root = store_dir() / mid
    (root / "cpy").mkdir(parents=True, exist_ok=True)
    src = root / f"{mid}.cbl"
    src.write_text(text)
    for n, body in copybooks.items():
        (root / "cpy" / Path(n).name).write_text(body)
    status, reason = classify(text)
    if status == "ok":
        p = subprocess.run(["cobc", "-fsyntax-only", "-std=ibm", "-I", str(root / "cpy"), "-I", str(CPY), str(src)],
                           capture_output=True, text=True)
        if p.returncode != 0:
            status, reason = "failed", f"cobc could not compile {filename}:\n" + (p.stderr or p.stdout).replace(str(root) + "/", "").strip()
        elif get_harness(mid) is None:
            status, reason = "unsupported", ("It compiles, but no test harness (driver, loaders, file layouts) "
                                             "has been generated for it yet.")
        else:
            status, reason = "ready", ""
    _upsert(mid, mid, src, root / "cpy", status, reason)
    return get(mid)
