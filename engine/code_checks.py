"""Reads a translation of a COBOL program for the mistakes that compile, run and give a wrong cent. No AI here.

These are hints. Whether the translation is right is decided by running it next to the original.
"""
import re

from runner import trace

# How each language writes a number that cannot hold decimal cents exactly.
_FLOAT = {
    "python": r"\bfloat\s*\(", "java": r"\b(?:double|float|Double|Float)\b", "csharp": r"\b(?:double|float|Double)\b", "c": r"\b(?:double|float)\b",
    "cpp": r"\b(?:double|float)\b", "go": r"\bfloat(?:64|32)\b", "rust": r"\bf(?:64|32)\b", "javascript": r"\bparseFloat\s*\(", "typescript": r"\bparseFloat\s*\("}
_ROUNDS = {
    "python": r"(?<![\w.])round\s*\(|\bROUND_HALF_\w+", "java": r"\bRoundingMode\.HALF_\w+|\bMath\.round\s*\(", "csharp": r"\b(?:Math|decimal|Decimal)\.Round\s*\(",
    "c": r"\bl?l?round[fl]?\s*\(", "cpp": r"\bl?l?round[fl]?\s*\(", "go": r"\bmath\.Round\w*\s*\(", "rust": r"\.round\s*\(\s*\)",
    "javascript": r"\bMath\.round\s*\(|\.toFixed\s*\(", "typescript": r"\bMath\.round\s*\(|\.toFixed\s*\("}
_CUTS_HIGH = re.compile(r"%|\bmod\b|\brem(?:ainder|_euclid)?\b|\.Rem\(|\bRemainder\(|\[-\w+:\]|\.slice\(\s*-|\bpow10|10\s*\*\*", re.I)
_MATHS = re.compile(r"\b(COMPUTE|ADD|SUBTRACT|MULTIPLY|DIVIDE)\s+(?!TO\b)", re.I)


def _bare(code: str, lang: str) -> list[str]:
    """The code line by line, without comments and the contents of strings."""
    code = re.sub(r'""".*?"""|/\*.*?\*/', lambda m: "\n" * m[0].count("\n"), code, flags=re.S)
    mark = "#" if lang == "python" else "//"
    return [re.sub(r"\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'", '""', l).split(mark)[0] for l in code.split("\n")]


def cobol_words(source: str) -> str:
    """The COBOL without its comments, in one line."""
    lines = [l for l in source.replace("\r", "").split("\n") if not l.lstrip().startswith("*") and l[6:7] not in ("*", "/")]
    return " ".join(" ".join(lines).split())


def dead_notes(arms: list[dict]) -> list[str]:
    """What the original never does, for a translator who would tidy it up."""
    return [f"COBOL line {a['start']}{'' if a['end'] == a['start'] else '-' + str(a['end'])} never runs. {a['dead']}" for a in arms if a.get("dead") and a["start"]]


def check(lang: str, code: str, source: str, mid: str | None = None) -> list[dict]:
    """[{line, rule, text}] about the translation; line is None when a remark is about the whole program."""
    cobol, lines, out = cobol_words(source), _bare(code, lang), []

    def lines_with(pattern):
        return [n for n, l in enumerate(lines, 1) if re.search(pattern, l)]
    decimals = re.search(r"\bPIC(?:TURE)?\s+(?:IS\s+)?S?9[9()\d]*V9", cobol, re.I)
    if decimals and lang in _FLOAT:
        for n in lines_with(_FLOAT[lang])[:3]:
            out.append({"line": n, "rule": "decimal", "text": "Uses binary floating point. The COBOL fields hold exact decimals; use a decimal type or whole cents."})
    if decimals and not re.search(r"\bROUNDED\b", cobol, re.I) and lang in _ROUNDS:
        for n in lines_with(_ROUNDS[lang])[:3]:
            out.append({"line": n, "rule": "rounding", "text": "Rounds. The COBOL has no ROUNDED, so it cuts off the digits that do not fit."})
        if lang == "python":
            for n in [n for n in lines_with(r"\.quantize\s*\(") if "rounding" not in " ".join(lines[n - 1:n + 2])][:3]:
                out.append({"line": n, "rule": "rounding", "text": "quantize() without rounding= rounds halves to even. Give rounding=ROUND_DOWN."})
    if _MATHS.search(cobol) and not re.search(r"\bSIZE\s+ERROR\b", cobol, re.I) and not any(_CUTS_HIGH.search(l) for l in lines):
        out.append({"line": None, "rule": "size", "text": "Nothing drops the leading digits of a result that is too big for its field, as COBOL does without ON SIZE ERROR."})
    found = trace.anchors(code)
    if not found:
        out.append({"line": None, "rule": "trace", "text": "No TRACE comment names the COBOL lines a part comes from."})
    for a in found:
        if why := _wrong_anchor(a, source, mid):
            out.append({"line": a["python_lines"][0], "rule": "trace", "text": f"TRACE names L{a['cobol_lines'][0]}-L{a['cobol_lines'][1]} ({a['paragraph']}), but {why}."})
    return out


def _wrong_anchor(a: dict, source: str, mid: str | None) -> str | None:
    if mid:
        return trace.problem_with(trace.index(mid), *a["cobol_lines"], a["paragraph"])
    # A free-format program from the user: the outline reads columns, so only check that the lines and the name are there.
    (start, end), text = a["cobol_lines"], source.upper()
    total = len(source.rstrip("\n").split("\n"))
    if not 1 <= start <= end <= total:
        return f"the program has {total} lines"
    return None if a["paragraph"] == trace.MAIN or re.search(rf"^.{{0,11}}{re.escape(a['paragraph'])}(?:\s+SECTION)?\s*\.", text, re.M) else f"there is no paragraph {a['paragraph']}"
