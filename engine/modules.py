"""Module registry: which COBOL programs the app knows, and whether each can run.

Status: ready (runs on GnuCOBOL with a harness), subroutine (runs through its caller), unsupported
(CICS, DB2, IMS, MQ, or an upload with no harness), failed (cobc rejects it). The bundled programs are
the CardDemo programs in samples/, classified by runner/programs.py.
"""
import re
import subprocess
from pathlib import Path

from engine import db
from runner import anylang, programs
from runner.paths import CPY

NOT_HERE = ("This public server does not run programs that people upload: it has no isolated worker for them. "
            "Run LegacyGuard on your own machine to test this program. The CardDemo programs work here.")
BUNDLED = {c["id"]: c for c in programs.catalog()}


def store_dir() -> Path:
    return db.DB_PATH.parent / "modules"


def program_id(text: str) -> str:
    m = re.search(r"PROGRAM-ID\.\s*([\w-]+)", text, re.I)
    return re.sub(r"[^A-Z0-9-]", "", m.group(1).upper()) if m else ""


def _upsert(mid, name, source, copy_dir, status, reason):
    db.execute("INSERT INTO modules (id, name, source_path, copy_dir, status, reason) VALUES (?,?,?,?,?,?)"
               " ON CONFLICT(id) DO UPDATE SET name=excluded.name, source_path=excluded.source_path,"
               " copy_dir=excluded.copy_dir, status=excluded.status, reason=excluded.reason",
               (mid, name, str(source), str(copy_dir), status, reason))


def ensure_bundled() -> None:
    for mid, c in BUNDLED.items():
        _upsert(mid, mid, programs.source_path(mid), CPY, c["status"], c["reason"])
    # Uploads that ran before a restart: make them known to the spec reader and genrun again.
    for r in db.query(f"SELECT * FROM modules WHERE status='ready' AND id NOT IN ({','.join('?' * len(BUNDLED))})",
                      tuple(BUNDLED)):
        if r["id"] not in programs.UPLOADED:
            if r["source_path"] and Path(r["source_path"]).is_file():
                programs.add_upload(r["id"], Path(r["source_path"]), Path(r["copy_dir"]))
            else:  # its stored source is gone (a new deploy wipes the data folder)
                db.execute("UPDATE modules SET status='unsupported', reason=? WHERE id=?",
                           ("Its uploaded source is no longer on the server. Upload it again.", r["id"]))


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


def outside_copy(*texts: str) -> bool:
    """Whether a COPY names a path. The compiler would read that file as the server does, and quote it in its messages."""
    return any(re.search(r"\bCOPY\b[^.]*/", t if re.search(r">>|\$SET", t) else programs._code(t), re.I) for t in texts)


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
    status, reason = programs.classify(text)
    if outside_copy(text, *copybooks.values()):
        status, reason = "failed", "A COPY statement names a folder. Use only the copybook's name and upload the copybook with the program."
    if status == "batch":
        p = subprocess.run(["cobc", "-fsyntax-only", "-std=ibm", "-I", str(root / "cpy"), "-I", str(CPY), str(src)],
                           capture_output=True, text=True)
        if p.returncode != 0:
            status, reason = "failed", f"cobc could not compile {filename}:\n" + (p.stderr or p.stdout).replace(str(root) + "/", "").strip()
        else:  # it compiles: read its files from its own FD entries and try to run it
            programs.add_upload(mid, src, root / "cpy")
            status, reason = programs.check_upload(mid) if anylang.own_code() or not anylang.hosted() else ("unsupported", NOT_HERE)
            if status != "ready":
                programs.UPLOADED.pop(mid, None)
                programs.CALLEES.pop(mid, None)
                programs.spec.cache_clear()
    _upsert(mid, mid, src, root / "cpy", status, reason)
    return get(mid)
