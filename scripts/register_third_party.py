"""Register the third-party sample programs through the module registry.

Run from the repo root (Linux/WSL with cobc on PATH):

    python3 scripts/register_third_party.py

It calls engine.modules.register_upload() for every program under
samples/third-party/<collection>/ and prints the resulting registry row
(status and reason). The registry is the local SQLite store (data/legacyguard.db);
the durable record of what was measured is docs/ext-gnucobol-samples.md.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import modules  # noqa: E402


def third_party_collections() -> list[Path]:
    base = ROOT / "samples" / "third-party"
    return [p for p in sorted(base.iterdir()) if p.is_dir()] if base.exists() else []


def programs_in(collection: Path) -> list[Path]:
    return sorted(collection.glob("*.cbl")) + sorted(collection.glob("*.cob"))


def copybooks_in(collection: Path) -> dict[str, str]:
    out = {}
    for p in sorted(collection.glob("*.cpy")) + sorted(collection.glob("*.CPY")):
        out[p.name] = p.read_text()
    return out


def register_all() -> list[dict]:
    rows = []
    for collection in third_party_collections():
        copies = copybooks_in(collection)
        for src in programs_in(collection):
            row = modules.register_upload(src.name, src.read_text(), copies)
            rows.append(row)
            print(f"{row['id']}\t{row['status']}\t{row['reason']}")
    return rows


if __name__ == "__main__":
    register_all()
