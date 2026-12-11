"""Direction 05: static decomposition analysis for COBOL programs in samples/.

Extracts from each program:
  - CALL statements (static, quoted callee names only)
  - File access: SELECT … ASSIGN keys and the READ/WRITE/REWRITE/DELETE verbs
  - COPY copybook names

Builds:
  - call_graph: {caller: [callee, …]}
  - file_matrix: {program: {file_key: "R" | "W" | "RW"}}

Proposes service groupings by two rules:
  Rule W (shared writer): programs that write (WRITE/REWRITE/DELETE) the same file.
  Rule C (call link): programs that call each other (direct calls in either direction).

Returns everything needed by eval/decompose_score.py and the report.
No AI is called here: this is entirely static regex analysis.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"

# Programs in the samples tree and where their source lives.
# Third-party programs come from samples/third-party/gnucobol-samples/.
_SOURCES: dict[str, Path] = {
    "CBACT04C": SAMPLES / "CBACT04C.cbl",
    "CHECKSRC": SAMPLES / "third-party" / "gnucobol-samples" / "CHECKSRC.cbl",
    "LISTING": SAMPLES / "third-party" / "gnucobol-samples" / "LISTING.cbl",
}

# FILE-CONTROL key (the ASSIGN TO value) -> normalised label used in the matrix.
# CBACT04C uses environment-variable names as ASSIGN targets; map those to their
# semantic short names.  For LISTING, the ASSIGN targets are runtime variables
# passed through WORKING-STORAGE, so we use the FD name instead.
_KEY_ALIASES: dict[str, str] = {
    "TCATBALF": "TCATBALF",
    "XREFFILE": "XREFFILE",
    "DISCGRP":  "DISCGRP",
    "ACCTFILE": "ACCTFILE",
    "TRANSACT": "TRANSACT",
    # LISTING uses dynamic filenames — keep FD names as-is
}

_NAME = r"[A-Za-z0-9_-]+"


def _code_lines(text: str) -> list[str]:
    """Strip sequence numbers, comment lines and trailing noise.  Returns area-B text."""
    out = []
    for raw in text.splitlines():
        # Both fixed-format (* / in col 7) and free-format (*>) comments
        s = raw.lstrip()
        if s.startswith("*>"):
            continue
        if len(raw) > 6 and raw[6] in "*/":
            continue
        body = raw[7:72] if len(raw) > 7 else raw
        if body.strip():
            out.append(body)
    return out


def _join(text: str) -> str:
    """Single long string of code for regex scanning."""
    return " ".join(_code_lines(text))


def extract_calls(text: str) -> list[str]:
    """Static CALL literals: CALL 'name' or CALL \"name\".  Returns uppercased."""
    code = _join(text)
    return sorted({m.group(1).upper() for m in re.finditer(r"\bCALL\s+['\"](" + _NAME + r")['\"]", code, re.I)})


def extract_files(text: str) -> dict[str, str]:
    """
    Returns {file_key: access_mode} where access_mode is one of:
      "R"   – only READ / INPUT
      "W"   – only WRITE / REWRITE / DELETE / OUTPUT
      "RW"  – both (I-O, or explicit READ plus a write verb)
      "?"   – SELECT found but no verbs matched

    file_key is the ASSIGN TO target (uppercased), aliased through _KEY_ALIASES.

    Mode is determined first by the OPEN statement (most reliable signal), then
    by scanning for READ / WRITE / REWRITE / DELETE verbs on the FD name.
    """
    code = _join(text)
    # SELECT fd-name ASSIGN TO key
    fd_to_key: dict[str, str] = {}
    for m in re.finditer(r"\bSELECT\s+(" + _NAME + r")\s+ASSIGN\s+TO\s+(" + _NAME + r")", code, re.I):
        fd, key = m.group(1).upper(), m.group(2).upper()
        fd_to_key[fd] = _KEY_ALIASES.get(key, key)

    result: dict[str, str] = {}
    for fd, key in fd_to_key.items():
        escaped = re.escape(fd)

        # Preferred signal: OPEN mode
        open_modes = {m2.upper() for m2 in re.findall(
            r"\bOPEN\s+(" + _NAME + r")\s+" + escaped + r"\b", code, re.I)}
        reads  = "INPUT"  in open_modes or "I-O"    in open_modes
        writes = "OUTPUT" in open_modes or "I-O"    in open_modes or "EXTEND" in open_modes

        # Fallback: verb scan when OPEN is absent (e.g. LISTING uses dynamic filenames)
        if not open_modes:
            reads  = bool(re.search(r"\bREAD\s+"                         + escaped + r"\b", code, re.I))
            writes = bool(re.search(r"\b(?:WRITE|REWRITE|DELETE)\s+\S*?" + escaped + r"\b", code, re.I))

        if reads and writes:
            mode = "RW"
        elif writes:
            mode = "W"
        elif reads:
            mode = "R"
        else:
            mode = "?"
        result[key] = mode
    return result


def extract_copybooks(text: str) -> list[str]:
    code = _join(text)
    return sorted({m.group(1).upper() for m in re.finditer(r"\bCOPY\s+(" + _NAME + r")", code, re.I)})


def program_id(text: str) -> str:
    m = re.search(r"\bPROGRAM-ID\s*\.\s*(" + _NAME + r")", text, re.I)
    return m.group(1).upper() if m else ""


# ── Build graph and matrix ────────────────────────────────────────────────────

def build_graphs(sources: dict[str, Path] | None = None) -> dict:
    """
    Returns:
      programs   – list of program names (from PROGRAM-ID)
      calls      – {caller: [callee, …]}         (call graph)
      files      – {program: {file_key: mode}}   (access matrix)
      copybooks  – {program: [copybook, …]}
    """
    sources = sources or _SOURCES
    programs: list[str] = []
    calls: dict[str, list[str]] = {}
    files: dict[str, dict[str, str]] = {}
    cbs: dict[str, list[str]] = {}
    for name, path in sources.items():
        if not path.exists():
            continue
        text = path.read_text(encoding="latin-1")
        pid = program_id(text) or name
        programs.append(pid)
        calls[pid] = extract_calls(text)
        files[pid] = extract_files(text)
        cbs[pid] = extract_copybooks(text)
    return {"programs": programs, "calls": calls, "files": files, "copybooks": cbs}


# ── Grouping rules ────────────────────────────────────────────────────────────

def _pairs(group: list[str]) -> set[frozenset[str]]:
    """All unordered pairs within a list."""
    ps: set[frozenset[str]] = set()
    for i, a in enumerate(group):
        for b in group[i + 1:]:
            ps.add(frozenset({a, b}))
    return ps


def group_by_shared_writer(files: dict[str, dict[str, str]]) -> list[list[str]]:
    """Rule W: programs that write the same file share a service."""
    writers: dict[str, list[str]] = {}
    for prog, fmap in files.items():
        for key, mode in fmap.items():
            if mode in ("W", "RW"):
                writers.setdefault(key, []).append(prog)
    # Union-find: merge groups that share a writer-program
    parent: dict[str, str] = {}

    def find(x: str) -> str:
        while parent.get(x, x) != x:
            parent[x] = parent.get(parent[x], parent[x])
            x = parent[x]
        return x

    def union(a: str, b: str) -> None:
        pa, pb = find(a), find(b)
        if pa != pb:
            parent[pb] = pa

    all_progs = list(files)
    for p in all_progs:
        find(p)  # initialise
    for group in writers.values():
        for p in group[1:]:
            union(group[0], p)
    svc: dict[str, list[str]] = {}
    for p in all_progs:
        svc.setdefault(find(p), []).append(p)
    return [sorted(g) for g in svc.values()]


def group_by_calls(calls: dict[str, list[str]], programs: list[str]) -> list[list[str]]:
    """Rule C: programs that call each other (direct, either direction) share a service."""
    prog_set = set(programs)
    parent: dict[str, str] = {}

    def find(x: str) -> str:
        while parent.get(x, x) != x:
            parent[x] = parent.get(parent[x], parent[x])
            x = parent[x]
        return x

    def union(a: str, b: str) -> None:
        pa, pb = find(a), find(b)
        if pa != pb:
            parent[pb] = pa

    for p in programs:
        find(p)
    for caller, callees in calls.items():
        if caller not in prog_set:
            continue
        for callee in callees:
            if callee in prog_set:
                union(caller, callee)
    svc: dict[str, list[str]] = {}
    for p in programs:
        svc.setdefault(find(p), []).append(p)
    return [sorted(g) for g in svc.values()]


# ── Precision / recall scoring ────────────────────────────────────────────────

def score(proposed_groups: list[list[str]], reference_groups: list[list[str]]) -> dict:
    """
    Treat each rule's service groups as a binary classifier on pairs:
      TP = pairs that should share a service AND do in the proposal
      FP = pairs that should NOT share a service but do in the proposal
      FN = pairs that should share a service but do NOT in the proposal
    Returns precision, recall, f1 (all 0.0–1.0, rounded to 3 dp).
    """
    proposed_pairs: set[frozenset[str]] = set()
    for g in proposed_groups:
        proposed_pairs |= _pairs(g)
    ref_pairs: set[frozenset[str]] = set()
    for g in reference_groups:
        ref_pairs |= _pairs(g)

    tp = len(proposed_pairs & ref_pairs)
    fp = len(proposed_pairs - ref_pairs)
    fn = len(ref_pairs - proposed_pairs)

    precision = tp / (tp + fp) if (tp + fp) else 1.0
    recall    = tp / (tp + fn) if (tp + fn) else 1.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    return {
        "tp": tp, "fp": fp, "fn": fn,
        "precision": round(precision, 3),
        "recall": round(recall, 3),
        "f1": round(f1, 3),
    }


# ── Top-level convenience ─────────────────────────────────────────────────────

def analyse(sources: dict[str, Path] | None = None) -> dict:
    """Full decomposition analysis.  Returns a single dict suitable for the report."""
    g = build_graphs(sources)
    groups_w = group_by_shared_writer(g["files"])
    groups_c = group_by_calls(g["calls"], g["programs"])
    return {
        "programs":        g["programs"],
        "call_graph":      g["calls"],
        "file_matrix":     g["files"],
        "copybooks":       g["copybooks"],
        "groups_writer":   groups_w,
        "groups_calls":    groups_c,
    }


if __name__ == "__main__":
    import json
    result = analyse()
    print(json.dumps(result, indent=2))
