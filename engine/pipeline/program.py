"""What the pipeline needs to know about a COBOL program, read from its text by the parser. No AI here.

LegacyGuard's own parser does this. Person 1's deeper analysis (risk, domain, data flow) comes through knowledge.py.
"""
import re
from decimal import Decimal
from functools import lru_cache

from engine import modules
from runner import branches as parser, programs, trace
from runner.anylang import is_free_cobol

UNSUPPORTED = {"CICS": r"\bEXEC\s+CICS\b", "DB2 (SQL)": r"\bEXEC\s+SQL\b", "IMS": r"\bEXEC\s+DLI\b|'CBLTDLI'", "MQ": r"'MQ(?:OPEN|GET|PUT|CONN|CLOSE)1?'"}
WORD = r"[A-Z0-9][A-Z0-9-]*"
OPS = {"IS GREATER THAN OR EQUAL TO": ">=", "IS LESS THAN OR EQUAL TO": "<=", "IS NOT EQUAL TO": "<>", "IS GREATER THAN": ">", "IS LESS THAN": "<", "IS EQUAL TO": "="}


def columns(source: str) -> str:
    """The source in fixed columns with its line numbers kept: free format moves seven columns to the right."""
    source = source.replace("\r", "").replace("\t", "    ")
    if not is_free_cobol(source):
        return source
    out = []
    for l in source.split("\n"):
        code = l.split("*>")[0].rstrip()
        out.append(" " * 7 + (code if re.fullmatch(rf"\s*{WORD}\.", code, re.I) is None else code.strip()) if code.strip() else "")
    return "\n".join(out)


def lines_of(source: str) -> list[tuple[int, str]]:
    return parser.code_lines(columns(source))


@lru_cache(maxsize=32)
def _analyze(source: str, copybooks: tuple[str, ...]) -> dict:
    text, warnings = columns(source), []
    try:
        pmap = parser.program_map(text)
    except ValueError as e:  # a construct the parser does not follow
        pmap = {"paragraphs": [], "branches": [], "files": []}
        warnings.append(f"The parser could not map the branches: {e}. Conversion and execution do not depend on it.")
    code = parser.code_lines(text)
    try:
        fields = trace._index(text, programs.cpy_dirs(""))["fields"]
    except ValueError:
        fields = []
    flat = " ".join(c for _, c in code)
    deps = programs.dependencies(text, set(modules.BUNDLED), modules.program_id(source) or "")
    have = {n.upper().rsplit(".", 1)[0] for n in copybooks}
    missing = [f"Copybook {c}" for c in deps["copies"] if c not in have and not programs._find_cpy(c, programs.cpy_dirs(""))]
    missing += [f"Called program {c}" for c in deps["calls"] if c not in programs.STUBBED and c not in modules.BUNDLED]
    performs = []
    for p in pmap["paragraphs"]:
        body = " ".join(c for n, c in code if p["start"] < n <= p["end"])
        for to in re.findall(rf"\bPERFORM\s+({WORD})", body, re.I):
            if any(q["name"] == to.upper() for q in pmap["paragraphs"]) and [p["name"], to.upper()] not in performs:
                performs.append([p["name"], to.upper()])
    return {"program_id": modules.program_id(source) or "", "lines": len(source.rstrip("\n").split("\n")), "paragraphs": pmap["paragraphs"],
            "branches": pmap["branches"], "files": [{k: f[k] for k in ("key", "fd", "org", "mode")} for f in pmap["files"]],
            "fields": [{k: f[k] for k in ("name", "level", "line", "pic", "copybook")} for f in fields], "performs": performs,
            "dependencies": [*({"kind": "copybook", "name": c} for c in deps["copies"]), *({"kind": "call", "name": c} for c in deps["calls"]),
                             *({"kind": "transfer", "name": c} for c in deps["transfers"])],
            "unresolved": missing, "unsupported": [k for k, p in UNSUPPORTED.items() if re.search(p, flat, re.I)], "warnings": warnings}


def analyze(project: dict) -> dict:
    return _analyze(project["source"], tuple(f["file_name"] for f in project["files"][1:]))


def copybooks(project: dict) -> dict[str, str]:
    """The copybooks that came with the program, as cobc looks for them: COPY NAME finds NAME.cpy."""
    return {f["file_name"].rsplit(".", 1)[0].upper() + ".cpy": f["content"] for f in project["files"][1:] if f["kind"] == "copybook"}


def paragraph(analysis: dict, line: int) -> str:
    return next((p["name"] for p in analysis["paragraphs"] if p["start"] <= line <= p["end"]), trace.MAIN)


# --- fields and conditions ----------------------------------------------------------------------------------------

def picture(pic: str | None) -> dict | None:
    """{signed, digits, decimals} of a number, {text: n} of text, None of anything else (edited, packed in a record...)."""
    if not pic:
        return None
    full = re.sub(r"([A-Z9])\((\d+)\)", lambda m: m[1] * int(m[2]), pic.split()[0].upper().rstrip("."))
    if m := re.fullmatch(r"(S?)(9*)(?:V(9*))?", full):
        return {"signed": bool(m[1]), "digits": len(m[2]), "decimals": len(m[3] or "")} if m[2] or m[3] else None
    return {"text": len(full)} if re.fullmatch(r"[XA]+", full) else None


def accepted_fields(source: str) -> list[dict]:
    """What the program reads from standard input with ACCEPT, in order: {name, pic, number}. number is the numeric field
    the text ends up in, when the program converts it. Empty when it reads some other way."""
    code = lines_of(source)
    flat = " ".join(c.strip() for _, c in code)
    pics = {m[1].upper(): m[2] for _, c in code if (m := re.match(rf"\s*\d\d?\s+({WORD})\s+PIC(?:TURE)?\s+(?:IS\s+)?(\S+)", c, re.I))}
    out = []
    for name, after in re.findall(rf"\bACCEPT\s+({WORD})(\s+FROM\b)?", flat, re.I):
        name = name.upper()
        if after:
            continue
        to = re.search(rf"\bCOMPUTE\s+({WORD})\s*=\s*FUNCTION\s+NUMVAL(?:-C)?\s*\(\s*(?:FUNCTION\s+TRIM\s*\(\s*)?{re.escape(name)}\b|\bMOVE\s+{re.escape(name)}\s+TO\s+({WORD})", flat, re.I)
        number = (to[1] or to[2]).upper() if to else name
        size = picture(pics.get(number))
        out.append({"name": name, "text": picture(pics.get(name)), "number": number if size and "digits" in size else None, "size": size})
    return out


def field_sizes(source: str) -> list[str]:
    """One line for every field with a PIC: how long it is and what fits. Counted here, because a model miscounts."""
    out = {}
    for _, c in lines_of(source):
        m = re.match(rf"\s*\d\d?\s+({WORD})\s+PIC(?:TURE)?\s+(?:IS\s+)?(\S+)", c, re.I)
        if not m:
            continue
        pic = m[2].rstrip(".").upper()
        full = re.sub(r"(.)\((\d+)\)", lambda x: x[1] * int(x[2]), pic) if all(int(n) <= 1000 for n in re.findall(r"\((\d+)\)", pic)) else ""
        if re.fullmatch(r"[XA]+", full):
            says = f"text, always {len(full)} characters"
        elif full and (n := re.fullmatch(r"(S?)(9*)V?(9*)", full)):
            whole, dec = len(n[2]), len(n[3])
            says = f"{whole} digits before the decimal point and {dec} after"
            says += "" if n[1] else ", no sign"
        elif re.fullmatch(r"[-+Z*$,.90B/]+", full):
            says = f"edited, always {len(full)} characters"
            if n := re.fullmatch(r"--+9(?:\.(9+))?", full):
                says += f", as f\"{{value:{len(full)}.{len(n[1] or '')}f}}\" gives (a negative zero has no sign)"
        else:
            continue
        out[m[1].upper()] = f"- {m[1].upper()} PIC {pic}: {says}."
    return list(out.values())


def comparisons(analysis: dict) -> list[dict]:
    """Simple comparisons in the IF statements: {line, left, op, right}. AND and OR give several."""
    out = []
    for b in analysis["branches"]:
        text = re.sub(r"\s+", " ", b["condition"].upper().rstrip("."))
        for words, op in OPS.items():
            text = text.replace(words, op)
        if b["kind"] != "IF":
            continue
        for l, op, r in re.findall(rf"({WORD})\s*(>=|<=|<>|=|>|<)\s*([+-]?\d+(?:\.\d+)?|{WORD}|'[^']*'|\"[^\"]*\")", text):
            out.append({"line": b["line"], "left": l, "op": op, "right": r})
    return out


def literal(text: str) -> Decimal | None:
    if text in ("ZERO", "ZEROS", "ZEROES"):
        return Decimal(0)
    return Decimal(text) if re.fullmatch(r"[+-]?\d+(\.\d+)?", text) else None
