"""Stores each long text of a project's artifacts once, compressed.

The pipeline keeps every version of everything, and the same COBOL, code and output stand in many of them. A text is
found again by its SHA-256 within one scope: a workspace, or one project that belongs to nobody. Two workspaces never
share a text, so nobody can learn that somebody else has the same program.
"""
import hashlib
import json
import zlib

LONG = 512          # characters from which a text is stored on its own
WHOLE = 2_048       # characters from which the rest is compressed
MOST = 64_000_000   # bytes one text may have when unpacked
REF = "$text"


def _scope(c, pid: str) -> str:
    r = c.execute("SELECT workspace_id FROM gd_projects WHERE project_id=?", (pid,)).fetchone()
    return r[0] if r and r[0] else pid


def _unzip(data: bytes) -> str:
    d = zlib.decompressobj()
    out = d.decompress(data, MOST)
    if d.unconsumed_tail:
        raise ValueError("A stored text is larger than allowed.")
    return out.decode("utf8", "surrogatepass")


def pack(c, pid: str, body: dict):
    """What to put in the body column. c: the open transaction, so that a text and what names it are stored together."""
    scope = _scope(c, pid)

    def out(x):
        if isinstance(x, str) and len(x) >= LONG:
            raw = x.encode("utf8", "surrogatepass")
            sha = hashlib.sha256(raw).hexdigest()
            row = c.execute("SELECT data FROM gd_blobs WHERE scope=? AND sha256=?", (scope, sha)).fetchone()
            if row is None:
                c.execute("INSERT INTO gd_blobs VALUES (?,?,?,?)", (scope, sha, zlib.compress(raw, 6), len(raw)))
            elif _unzip(row[0]) != x:
                return x  # not the same bytes: keep it here instead of trusting the hash
            return {REF: sha}
        if isinstance(x, list):
            return [out(v) for v in x]
        return {str(k): out(v) for k, v in x.items()} if isinstance(x, dict) else x
    text = json.dumps(out(body), default=str)
    return zlib.compress(text.encode(), 6) if len(text) >= WHOLE else text


def refs(stored) -> set[str]:
    found = set()

    def look(x):
        if isinstance(x, dict):
            if set(x) == {REF}:
                found.add(x[REF])
            for v in x.values():
                look(v)
        elif isinstance(x, list):
            for v in x:
                look(v)
    look(json.loads(_unzip(stored) if isinstance(stored, bytes) else stored))
    return found


def unpack_all(c, pid: str, stored: list) -> list[dict]:
    """The bodies as they were given. Rows from before this module are plain JSON and are read as they are."""
    scope, seen = None, {}

    def back(x):
        nonlocal scope
        if isinstance(x, dict):
            if len(x) == 1 and isinstance(x.get(REF), str):
                sha = x[REF]
                if sha not in seen:
                    scope = scope or _scope(c, pid)
                    row = c.execute("SELECT data FROM gd_blobs WHERE scope=? AND sha256=?", (scope, sha)).fetchone()
                    if row is None:
                        raise ValueError(f"A stored text is missing ({sha[:12]}).")
                    seen[sha] = _unzip(row[0])
                    if hashlib.sha256(seen[sha].encode("utf8", "surrogatepass")).hexdigest() != sha:
                        raise ValueError(f"A stored text was changed ({sha[:12]}).")
                return seen[sha]
            return {k: back(v) for k, v in x.items()}
        return [back(v) for v in x] if isinstance(x, list) else x
    return [back(json.loads(_unzip(s) if isinstance(s, bytes) else s)) for s in stored]


def sweep(c, scope: str) -> int:
    """Remove the texts of a scope that no artifact names any more; the bytes freed. Mark first, then sweep, in one transaction."""
    used = set()
    for (body,) in c.execute("SELECT body FROM pl_artifacts WHERE project_id=? OR project_id IN (SELECT project_id FROM gd_projects WHERE workspace_id=?)", (scope, scope)):
        used |= refs(body)
    gone = [(sha, n) for sha, n in c.execute("SELECT sha256, LENGTH(data) FROM gd_blobs WHERE scope=?", (scope,)).fetchall() if sha not in used]
    c.executemany("DELETE FROM gd_blobs WHERE scope=? AND sha256=?", [(scope, sha) for sha, _ in gone])
    return sum(n for _, n in gone)
