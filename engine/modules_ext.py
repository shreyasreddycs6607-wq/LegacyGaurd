"""Register all CardDemo batch programs with their status.

Called once at startup or on demand. CBACT04C is already registered by
engine/modules.py (ensure_bundled); this module handles the rest.
"""
from engine import db

CARDEMO_PROGRAMS = [
    # (id, status, reason)
    ("CBACT02C", "ready",       ""),
    ("CBACT03C", "ready",       ""),
    ("CBCUS01C", "ready",       ""),
    ("CBTRN01C", "ready",       ""),
    ("CBTRN02C", "ready",       ""),
    ("CBTRN03C", "ready",       ""),
    ("CBACT01C", "ready",       ""),
    ("CBSTM03A", "unsupported",
     "Uses SET ADDRESS OF PSA-BLOCK TO PSAPTR (mainframe Task I/O Table control "
     "block addressing). GnuCOBOL resolves PSAPTR as a null pointer and the "
     "program segfaults immediately."),
    ("CBSTM03B", "unsupported",
     "Subroutine called by CBSTM03A. Cannot run standalone; depends on "
     "CBSTM03A which is itself unsupported on GnuCOBOL."),
    ("CSUTLDTC", "unsupported",
     "Date validation utility called BY other programs via CALL. Not a "
     "standalone batch job; has no main processing logic or output files."),
    ("CBEXPORT", "unsupported",
     "Not found in the aws-samples/aws-mainframe-modernization-carddemo "
     "repository (checked December 2026)."),
    ("CBIMPORT", "unsupported",
     "Not found in the aws-samples/aws-mainframe-modernization-carddemo "
     "repository (checked December 2026)."),
    ("COBTUPDT", "unsupported",
     "Uses EXEC SQL (embedded DB2 database calls). GnuCOBOL cannot run "
     "these without a full DB2 setup, which this prototype does not provide."),
]


def ensure_all_registered() -> None:
    """Idempotent: insert or update all CardDemo programs in the modules table."""
    from runner.paths import CPY, SAMPLES
    for mid, status, reason in CARDEMO_PROGRAMS:
        src = SAMPLES / f"{mid}.cbl"
        db.execute(
            "INSERT INTO modules (id, name, source_path, copy_dir, status, reason) "
            "VALUES (?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
            "status=excluded.status, reason=excluded.reason",
            (mid, mid, str(src) if src.exists() else "", str(CPY), status, reason)
        )


def list_all() -> list[dict]:
    """Return all CardDemo program registry entries."""
    ensure_all_registered()
    return [
        {"id": r["id"], "name": r["name"], "status": r["status"], "reason": r["reason"]}
        for r in db.query("SELECT * FROM modules ORDER BY id")
    ]
