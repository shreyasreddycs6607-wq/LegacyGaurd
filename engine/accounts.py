"""Reviewer accounts and sessions. Passwords are stored as scrypt hashes, sessions as hashes of their tokens.

The four demo accounts share one password that is written in this public file, so they say who acted in a demo and protect
nothing. For real use set LG_DEMO_PASSWORD before the first start, or add accounts of your own with the creation code."""
import hashlib
import hmac
import os
import re
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone

from engine import db

DEMO_IDS = ("REV001", "REV002", "REV003", "REV004")
HOURS = 12
TRIES, WINDOW = 10, 300  # wrong passwords or codes, and the seconds in which they count
_failed: dict[str, list[float]] = {}
_lock = threading.Lock()


class Refused(Exception):
    pass


def on() -> bool:
    """LG_LOGIN=0 switches sign-in off, for tests and scripts on your own computer."""
    return os.getenv("LG_LOGIN", "1") != "0"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _hash(password: str, salt: str) -> str:
    return hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1).hex()


def _add(rid: str, password: str, by: str) -> bool:
    salt = secrets.token_hex(16)
    with db._lock, db.conn() as c:
        return c.execute("INSERT OR IGNORE INTO accounts VALUES (?,?,?,?,?)", (rid, salt, _hash(password, salt), by, _now().isoformat())).rowcount == 1


def seed() -> None:
    """The demo accounts, on a server that has no account yet, and the creation code, so that its owner finds it."""
    creation_code()
    with _lock:
        if not db.query("SELECT 1 FROM accounts LIMIT 1"):
            for rid in DEMO_IDS:
                _add(rid, os.getenv("LG_DEMO_PASSWORD") or "demo@123", "LegacyGuard")


def creation_code() -> str:
    """LG_CREATION_CODE, or a random code made once and kept beside the database, where only the server's owner can read it."""
    if code := os.getenv("LG_CREATION_CODE", "").strip():
        return code
    path = db.DB_PATH.parent / "creation_code.txt"
    with _lock:
        if not path.exists():
            path.parent.mkdir(exist_ok=True)
            path.write_text("LG-" + "-".join("".join(secrets.choice("ABCDEFGHJKMNPQRSTUVWXYZ23456789") for _ in range(4)) for _ in range(3)) + "\n", encoding="utf8")
        return path.read_text(encoding="utf8").strip()


def _allowed(key: str) -> None:
    with _lock:
        _failed[key] = [t for t in _failed.get(key, []) if time.monotonic() - t < WINDOW]
        if len(_failed[key]) >= TRIES:
            raise Refused("Too many wrong tries. Wait five minutes, then try again.")


def _wrong(key: str) -> None:
    with _lock:
        _failed.setdefault(key, []).append(time.monotonic())


def clean(rid) -> str:
    return rid.strip().upper() if isinstance(rid, str) else ""


def known(rid) -> str | None:
    """The ID as stored, or None. Only a known ID is written to the log: people type passwords into the wrong box."""
    return clean(rid) if db.query("SELECT 1 FROM accounts WHERE id=?", (clean(rid),)) else None


def sign_in(rid, password) -> tuple[str, str]:
    """(reviewer ID, session token), or Refused. It never says which of the two was wrong."""
    seed()
    rid, password = clean(rid), password if isinstance(password, str) else ""
    rows = db.query("SELECT * FROM accounts WHERE id=?", (rid,))
    key = f"id {rid if rows else '?'}"
    _allowed(key)
    row = rows[0] if rows else {"salt": "00" * 16, "hash": ""}
    if not hmac.compare_digest(_hash(password[:200], row["salt"]), row["hash"]):
        _wrong(key)
        raise Refused("The reviewer ID or the password is wrong.")
    token = secrets.token_urlsafe(32)
    db.execute("DELETE FROM sessions WHERE expires_at < ?", (_now().isoformat(),))
    db.execute("INSERT INTO sessions VALUES (?,?,?)", (_digest(token), rid, (_now() + timedelta(hours=HOURS)).isoformat()))
    return rid, token


def create(rid, password, code) -> str:
    _allowed("code")
    if not isinstance(code, str) or not hmac.compare_digest(code.strip().upper().encode(), creation_code().upper().encode()):
        _wrong("code")
        raise Refused("The creation code is wrong. Ask the person who runs this server for it.")
    rid = clean(rid)
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9._-]{2,29}", rid):
        raise Refused("A reviewer ID has 3 to 30 letters, digits, dots, dashes or underscores.")
    if not isinstance(password, str) or not 8 <= len(password) <= 200:
        raise Refused("A password has at least 8 characters.")
    seed()
    if not _add(rid, password, "creation code"):
        raise Refused(f"{rid} already exists. Choose another ID.")
    return rid


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def who(token: str | None) -> str | None:
    """Whose session this is, or None when it is unknown, ended or too old."""
    rows = db.query("SELECT account_id FROM sessions WHERE token_hash=? AND expires_at > ?", (_digest(token), _now().isoformat())) if token else []
    return rows[0]["account_id"] if rows else None


def sign_out(token: str | None) -> None:
    if token:
        db.execute("DELETE FROM sessions WHERE token_hash=?", (_digest(token),))
