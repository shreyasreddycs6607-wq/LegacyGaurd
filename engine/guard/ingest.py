"""Takes uploaded files and ZIP archives apart without trusting them. Nothing here writes to disk or runs anything.

Every limit is checked on the bytes that really come out, not on what the archive says about itself.
"""
import hashlib
import io
import os
import re
import stat
import time
import unicodedata
import zipfile
from pathlib import PurePosixPath

from engine.pipeline.store import Problem

KINDS = {".cbl": "source", ".cob": "source", ".cobol": "source", ".cpy": "copybook", ".copy": "copybook", ".cpb": "copybook",
         ".jcl": "job", ".md": "document", ".txt": "document", ".csv": "data", ".dat": "data"}
BINARY = {b"\x7fELF": "a Linux program", b"MZ": "a Windows program", b"%PDF": "a PDF", b"\x1f\x8b": "a gzip archive", b"PK\x03\x04": "a ZIP archive",
          b"\xca\xfe\xba\xbe": "a compiled Java class", b"\xd0\xcf\x11\xe0": "an old Office file"}
CHUNK = 64 * 1024


def _limit(name: str, default: int) -> int:
    try:
        return max(1, int(os.getenv(name, "") or default))
    except ValueError:
        return default


def limits() -> dict:
    return {"file_bytes": _limit("LG_MAX_FILE_BYTES", 2 * 1024 * 1024), "upload_bytes": _limit("LG_MAX_UPLOAD_BYTES", 20 * 1024 * 1024),
            "unpacked_bytes": _limit("LG_MAX_UNPACKED_BYTES", 50 * 1024 * 1024), "files": _limit("LG_MAX_FILES", 200), "depth": 8, "seconds": 20, "types": sorted(KINDS) + [".zip"]}


def safe_path(name: str) -> str:
    """The path as COPY and CALL need it, or a refusal. It is only ever used as a label, never to open a file."""
    n = unicodedata.normalize("NFC", name)
    if not n or n != name or "\\" in n or "\0" in n or any(ord(c) < 32 or ord(c) == 127 for c in n) or n.startswith("/") or re.match(r"[A-Za-z]:", n):
        raise Problem(f"{name[:80]!r} is not a file path that can be used here.")
    parts = n.split("/")
    if any(p in ("", ".", "..") or len(p) > 80 for p in parts) or len(parts) > limits()["depth"]:
        raise Problem(f"{name[:80]!r} is not a file path that can be used here.")
    return n


def _text(name: str, raw: bytes) -> str:
    if what := next((w for sig, w in BINARY.items() if raw.startswith(sig)), None):
        raise Problem(f"{name} is {what}, not a text file.")
    if b"\0" in raw or sum(b < 9 or 13 < b < 32 for b in raw[:4096]) > 2:
        raise Problem(f"{name} is not a text file.")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


def _read(stream, most: int, name: str) -> bytes:
    out = bytearray()
    while piece := stream.read(CHUNK):
        out += piece
        if len(out) > most:
            raise Problem(f"{name} is larger than {most // 1024:,} KB.", 413, "too_large")
    return bytes(out)


def _entries(name: str, raw: bytes, room: int):
    """(path, bytes) of every file in a ZIP archive."""
    lim, end, total = limits(), time.monotonic() + limits()["seconds"], 0
    try:
        z = zipfile.ZipFile(io.BytesIO(raw))
        infos = z.infolist()
    except (zipfile.BadZipFile, ValueError, OSError, NotImplementedError):
        raise Problem(f"{name} is not a ZIP archive that can be read.") from None
    if len(infos) > lim["files"]:
        raise Problem(f"{name} holds more than {lim['files']} files.", 413, "too_large")
    for i in infos:
        if i.is_dir():
            continue
        path, mode = safe_path(i.filename), i.external_attr >> 16
        if mode and not stat.S_ISREG(mode) and stat.S_IFMT(mode):
            raise Problem(f"{path} is a link or a device, not a file.")
        if i.flag_bits & 1:
            raise Problem(f"{path} is encrypted. Upload it without a password.")
        try:
            with z.open(i) as f:
                body = _read(f, lim["file_bytes"], path)
        except Problem:
            raise
        except Exception:  # a damaged or hostile entry: wrong size, wrong checksum, unknown method
            raise Problem(f"{path} in {name} is damaged.") from None
        total += len(body)
        if total > room:
            raise Problem(f"{name} unpacks to more than {lim['unpacked_bytes'] // 1024 // 1024} MB.", 413, "too_large")
        if time.monotonic() > end:
            raise Problem(f"{name} takes too long to unpack.", 413, "too_large")
        yield path, body


def take(uploads: list[tuple[str, object]]) -> list[dict]:
    """[{path, file_name, kind, content, bytes, sha256}] from (name, stream) pairs. Refuses the whole upload when one file is refused."""
    lim, out, got, unpacked = limits(), [], 0, 0
    for name, stream in uploads:
        name = safe_path(name or "file")
        raw = _read(stream, lim["upload_bytes"] if name.lower().endswith(".zip") else lim["file_bytes"], name)
        got += len(raw)
        if got > lim["upload_bytes"]:
            raise Problem(f"The upload is larger than {lim['upload_bytes'] // 1024 // 1024} MB.", 413, "too_large")
        for path, body in _entries(name, raw, lim["unpacked_bytes"] - unpacked) if name.lower().endswith(".zip") else [(name, raw)]:
            kind = KINDS.get(PurePosixPath(path).suffix.lower())
            if not kind:
                raise Problem(f"{path} has a type that is not read here. These are: {', '.join(sorted(KINDS))}.")
            unpacked += len(body)
            text = _text(path, body)
            out.append({"path": path, "file_name": PurePosixPath(path).name, "kind": kind, "content": text, "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()})
            if len(out) > lim["files"]:
                raise Problem(f"The upload holds more than {lim['files']} files.", 413, "too_large")
    seen = {}
    for f in out:  # COPY and CALL find a file by its bare name, whatever its folder and case
        key = (f["kind"], f["file_name"].rsplit(".", 1)[0].upper())
        if key in seen:
            raise Problem(f"{seen[key]} and {f['path']} have the same name, so COPY could not tell them apart.")
        seen[key] = f["path"]
    return out
