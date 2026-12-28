"""Which COBOL lines a piece of the translation, a test or a wrong value comes from. No AI here.

- index: the program's outline (PROGRAM-ID, sections, paragraphs, COPY statements, data fields) with 1-based lines.
- anchors: the `# TRACE: COBOL L464-L465 (1300-COMPUTE-INTEREST)` comments in a translation, each checked against
  that outline.
- behind: the COBOL statements that produced a value parity found different, read backwards from the field through the
  statements the test really ran.
"""
import re
from decimal import Decimal, InvalidOperation
from functools import lru_cache

from runner.branches import _proc_start, all_arms, code_lines, paragraphs, program_map
from runner.cobol_mutate import VERB, _code
from runner.programs import _find_cpy, cpy_dirs, patched_source

MAIN = "PROCEDURE DIVISION"  # the statements before the first paragraph
NAME = r"[A-Z0-9][A-Z0-9-]*"
ANCHOR = re.compile(r"^\s*(?:#|//)\s*TRACE:\s*COBOL\s+(.+)$", re.I)
RANGE = re.compile(rf"L(\d+)(?:\s*-\s*L?(\d+))?\s*\(({NAME}(?: DIVISION)?)\)", re.I)
CLEARS = re.compile(r"MOVE\s+(ZEROE?S?|SPACES?|0|''|LOW-VALUES?)\s", re.I)
CUTS = ("COMPUTE", "DIVIDE", "MULTIPLY")  # where decimals are cut off or rounded
MATHS = (*CUTS, "ADD", "SUBTRACT")
WORDS = {"TO", "FROM", "BY", "INTO", "GIVING", "ROUNDED", "OF", "IN", "SIZE", "DELIMITED", "SPACE", "SPACES", "ZERO", "ZEROS",
         "ZEROES", "LOW-VALUE", "LOW-VALUES", "HIGH-VALUE", "HIGH-VALUES", "FUNCTION", "LENGTH", "ON", "ERROR", "NOT", "END-STRING",
         "END-COMPUTE", "END-ADD", "REMAINDER", "CORRESPONDING", "CORR", "ALL", "TRUE", "INVALID", "KEY", "IS", "AT", "END", "AFTER",
         "BEFORE", "ADVANCING", "REPLACING", "TALLYING", "FOR", "LEADING", "TRAILING", "CHARACTERS", "USING", "ADDRESS", "POINTER"}


# --- the outline ---------------------------------------------------------------------------------------------------

def _fields(numbered: list[tuple[int, str]], copybook: str | None = None) -> list[dict]:
    """Data items with their level and PIC. An item can run over several lines, up to its period."""
    out, text, first = [], "", 0
    for n, code in numbered:
        first = first if text else n
        text = f"{text} {code.strip()}".strip()
        if not text.endswith("."):
            continue
        m = re.match(rf"(\d\d?)\s+({NAME})(.*)$", text[:-1], re.I | re.S)
        if m and int(m[1]) not in (66, 88):
            pic = re.search(r"\bPIC(?:TURE)?\s+(?:IS\s+)?(\S+)", m[3], re.I)
            use = re.search(r"\b(COMP(?:UTATIONAL)?(?:-\d)?|BINARY|PACKED-DECIMAL)\b", m[3], re.I)
            out.append({"name": m[2].upper(), "level": int(m[1]), "line": first, "copybook": copybook,
                        "pic": " ".join(x for x in (pic and pic[1].upper(), use and use[1].upper()) if x) or None})
        text = ""
    return out


@lru_cache(maxsize=64)
def _index(source: str, dirs: tuple) -> dict:
    code = code_lines(source)
    start = _proc_start(code)
    copies, fields, run = [], [], []
    for i, (n, c) in enumerate(code):
        if m := re.search(rf"\bCOPY\s+['\"]?({NAME})", c, re.I):
            path = _find_cpy(m[1], dirs)
            copies.append({"name": m[1].upper(), "line": n, "found": path is not None})
            if i < start:
                fields += _fields(run)
                run = []
                if path:
                    fields += _fields(code_lines(path.read_text(encoding="latin-1")), m[1].upper())
        elif i < start and re.match(r"\s*\d\d?\s|\s{4,}", c):
            run.append((n, c))
    fields += _fields(run)
    parents: list[dict] = []
    for f in fields:  # the groups an item sits in: storing into a group stores into it too
        while parents and parents[-1]["level"] >= f["level"]:
            parents.pop()
        f["groups"] = [p["name"] for p in parents] if f["level"] not in (1, 77) else []
        parents = [f] if f["level"] in (1, 77) else [*parents, f]
    paras = [{k: p[k] for k in ("name", "start", "end")} for p in paragraphs(source)]
    after = code[start + 1:]
    while after and not code[start][1].rstrip().endswith(".") and not VERB.match(after[0][1].strip()):
        after = after[1:]
    last = max((n for n, _ in after if not paras or n < paras[0]["start"]), default=None)
    if last:
        paras.insert(0, {"name": MAIN, "start": code[start][0], "end": last})
    program = re.search(rf"PROGRAM-ID\s*\.?\s+['\"]?({NAME})", " ".join(c for _, c in code[:10]), re.I)
    sections = [{"name": m[1].upper(), "start": n} for n, c in code if (m := re.match(rf"({NAME})\s+SECTION\b", c, re.I))]
    for s, nxt in zip(sections, [*sections[1:], None]):
        limit = nxt["start"] if nxt else len(source.splitlines()) + 1
        if s["start"] < code[start][0]:  # a data section never reaches into the procedure division
            limit = min(limit, code[start][0])
        s["end"] = max(n for n, _ in code if n < limit)
    return {"program_id": program[1].upper() if program else "", "lines": len(source.splitlines()), "sections": sections, "paragraphs": paras,
            "copies": copies, "fields": fields}


def index(mid: str) -> dict:
    """The outline of a program, from the source GnuCOBOL compiles."""
    return _index(patched_source(mid), cpy_dirs(mid))


def ranges(lines) -> list[tuple[int, int]]:
    """[3, 4, 5, 9] as [(3, 5), (9, 9)]."""
    out: list[tuple[int, int]] = []
    for n in sorted(lines):
        if out and n == out[-1][1] + 1:
            out[-1] = (out[-1][0], n)
        else:
            out.append((n, n))
    return out


def paragraph_at(outline: dict, line: int) -> str | None:
    return next((p["name"] for p in outline["paragraphs"] if p["start"] <= line <= p["end"]), None)


def problem_with(outline: dict, start: int, end: int, name: str | None = None) -> str | None:
    """Why a reference to lines start-end (of paragraph name) is wrong, or None. Used on the comments in the
    translations and on every line number a model mentions."""
    if not 1 <= start <= end <= outline["lines"]:
        return f"the program has {outline['lines']} lines"
    if not name:
        return None
    named = [x for x in outline["paragraphs"] + outline["sections"] if x["name"] == name.upper()]
    if not named:
        return f"there is no paragraph {name}"
    if not any(x["start"] <= end and start <= x["end"] for x in named):
        return f"{name} is lines {named[0]['start']}-{named[0]['end']}"
    return None


# --- the translation -----------------------------------------------------------------------------------------------

def anchors(code: str) -> list[dict]:
    """One entry per COBOL range named in a TRACE comment, with the lines of the translation it is about: a function
    down to its end, any other statement down to the next TRACE comment of its block or the end of that block."""
    lines, out = code.split("\n"), []
    indent = [len(l) - len(l.lstrip()) if l.strip() else None for l in lines]
    for i, text in enumerate(lines):
        if not (m := ANCHOR.match(text)):
            continue
        body = [j for j in range(i + 1, len(lines)) if indent[j] is not None and not ANCHOR.match(lines[j])]
        if not body:
            continue
        first, whole, last = body[0], bool(re.match(r"\s*(?:def|class)\s", lines[body[0]])), body[0]
        for j in range(first + 1, len(lines)):
            if indent[j] is None:
                continue
            if indent[j] < indent[i] or (indent[j] == indent[i] and (whole or ANCHOR.match(lines[j])) and lines[j].strip()[0] not in ")]}"):
                break
            if not ANCHOR.match(lines[j]):
                last = j
        for a, b, name in RANGE.findall(m[1]):
            out.append({"cobol_lines": [int(a), int(b or a)], "paragraph": name.upper(), "python_lines": [first + 1, last + 1]})
    return out


def bad_anchors(mid: str, code: str) -> list[str]:
    """TRACE comments that do not fit the program."""
    o = index(mid)
    return [f"L{a['cobol_lines'][0]}-L{a['cobol_lines'][1]} ({a['paragraph']}): {why}" for a in anchors(code)
            if (why := problem_with(o, *a["cobol_lines"], a["paragraph"]))]


def mapped(found: list[dict], start: int, end: int) -> dict | None:
    """The narrowest anchor about these COBOL lines."""
    near = [a for a in found if a["cobol_lines"][0] <= end and start <= a["cobol_lines"][1]]
    return min(near, key=lambda a: (a["cobol_lines"][1] - a["cobol_lines"][0], a["python_lines"][1] - a["python_lines"][0]), default=None)


# --- coverage by line ----------------------------------------------------------------------------------------------

def line_status(source: str, hit: set[int], executable: set[int], arms_hit: set[str], arms: list[dict] | None = None) -> dict[int, str]:
    """covered, uncovered or partial (a decision that ran, with an arm no test took) for every executable line."""
    out = {n: "covered" if n in hit else "uncovered" for n in executable}
    for a in all_arms(program_map(source)) if arms is None else arms:
        if not a.get("dead") and a["id"] not in arms_hit and out.get(a["line"]) == "covered":
            out[a["line"]] = "partial"
    return out


# --- the statements behind a value ---------------------------------------------------------------------------------

def _names(text: str) -> list[str]:
    text = re.sub(r"'[^']*'|\"[^\"]*\"", " ", text)
    text = re.sub(rf"\b(?:OF|IN)\s+{NAME}", " ", text, flags=re.I)  # A OF B is A
    return [w for w in re.findall(r"[A-Z0-9][A-Z0-9-]*", text.upper()) if w not in WORDS and re.search("[A-Z]", w)]


def _stores(verb: str, text: str) -> tuple[list[str], list[str]]:
    """(fields a statement stores into, fields it takes them from)."""
    rest = text[len(verb):]
    if verb == "COMPUTE":
        left, _, right = rest.partition("=")
        return _names(left), _names(right)
    if verb in ("ADD", "SUBTRACT", "MULTIPLY", "DIVIDE"):
        if m := re.search(r"\bGIVING\b(.*)", rest, re.I | re.S):
            return _names(m[1]), _names(rest[:m.start()])
        to = re.split(r"\b(?:TO|FROM|BY|INTO)\b", rest, maxsplit=1, flags=re.I)[-1]
        return _names(to), _names(rest)
    if verb == "MOVE":
        left, _, right = re.sub(r"\s+", " ", rest).partition(" TO ")
        return _names(right), _names(left)
    if verb in ("STRING", "UNSTRING", "READ", "RETURN"):
        parts = re.split(r"\bINTO\b", rest, maxsplit=1, flags=re.I)
        into = re.split(r"\b(?:ON|END-\w+|INVALID|AT|KEY|WITH|NOT)\b", parts[1], maxsplit=1, flags=re.I)[0] if len(parts) == 2 else ""
        return _names(into), [] if verb in ("READ", "RETURN") else _names(parts[0])
    if verb in ("INITIALIZE", "ACCEPT"):
        return _names(re.split(r"\bFROM\b", rest, flags=re.I)[0]), []
    if verb == "CALL":
        parts = re.split(r"\bUSING\b", rest, maxsplit=1, flags=re.I)
        return (_names(parts[1]), _names(parts[1])) if len(parts) == 2 else ([], [])
    if verb == "DISPLAY":
        return [], _names(rest)
    if verb in ("WRITE", "REWRITE"):
        parts = re.split(r"\bFROM\b", rest, maxsplit=1, flags=re.I)
        return _names(parts[0])[:1], _names(parts[1])[:1] if len(parts) == 2 else []
    return [], []


@lru_cache(maxsize=64)
def statements(source: str) -> list[dict]:
    """Every procedure statement: its verb, its lines, its text and what it stores and reads."""
    lines, code = source.split("\n"), code_lines(source)
    body = [(n, _code(lines[n - 1].rstrip("\r")).strip()) for n, _ in code[_proc_start(code) + 1:]]
    raw = {n: " ".join(c.split()) for n, c in code}
    out, i = [], 0
    while i < len(body):
        m = VERB.match(body[i][1])
        j = i + 1
        while m and j < len(body) and not body[j - 1][1].endswith(".") and not VERB.match(body[j][1]) and not re.fullmatch(rf"{NAME}\.", body[j][1], re.I):
            j += 1
        if m:
            text = " ".join(raw[n] for n, _ in body[i:j]).rstrip(". ")
            verb = m[1].upper()
            to, by = _stores(verb, text)
            out.append({"verb": verb, "start": body[i][0], "end": body[j - 1][0], "text": text, "stores": to, "reads": by})
        i = j
    return out


def _record_of(source: str, key: str) -> list[str]:
    """The FD name and the record names of the file bound to an ASSIGN name."""
    code = " ".join(c for _, c in code_lines(source))
    m = re.search(rf"\bSELECT\s+(?:OPTIONAL\s+)?({NAME})\s+ASSIGN\s+(?:TO\s+)?['\"]?(?:[A-Z]+-)*{re.escape(key)}\b", code, re.I)
    if not m:
        return []
    fd = re.search(rf"\bFD\s+{re.escape(m[1])}\b(.*?)(?=\bFD\s|\bSECTION\b|\bPROCEDURE\s+DIVISION\b)", code, re.I | re.S)
    return [m[1].upper(), *(r.upper() for r in re.findall(rf"\b01\s+({NAME})", fd[1] if fd else "", re.I))]


def _shown_by(stmts: list[dict], line: str) -> list[dict]:
    """The DISPLAY statements whose words are in a line of the listing; else those that show a whole record."""
    shows, line = [s for s in stmts if s["verb"] == "DISPLAY"], " ".join(line.split())
    words = {id(s): [w for pair in re.findall(r"'([^']*)'|\"([^\"]*)\"", s["text"]) for w in pair if w.strip()] for s in shows}
    best = [s for s in shows if words[id(s)] and line.startswith(words[id(s)][0].strip()) and all(w.strip() in line for w in words[id(s)])]
    best = [s for s in best if sum(map(len, words[id(s)])) == max(sum(map(len, words[id(x)])) for x in best)]
    return best or [s for s in shows if not words[id(s)]]


def _deciding(source: str, line: int) -> dict | None:
    """The innermost IF, EVALUATE or READ whose outcome decides whether a line runs. When nothing in its own paragraph
    does, the one around the PERFORM of that paragraph, up to four PERFORMs away."""
    found, paras = _branches(source), paragraphs(source)
    lines = [line]
    for _ in range(4):
        around = [b for b in found for a in b["arms"] if a["start"] and any(a["start"] <= n <= a["end"] for n in lines)]
        if around:
            return max(around, key=lambda b: b["line"])
        names = {p["name"] for p in paras for n in lines if p["start"] <= n <= p["end"]}
        lines = [s["start"] for s in statements(source) if s["verb"] == "PERFORM" and set(s["text"].upper().split()[1:2]) & names]
    return None


@lru_cache(maxsize=64)
def _branches(source: str) -> list[dict]:
    return program_map(source)["branches"]


def _record_steps(source: str, writes: list[dict], hit: set[int]) -> list[dict]:
    """Why a record was written or not: the WRITE, the decision that led to it, and the decisions that set what that
    one looks at. Those with < or > come first after the WRITE: a limit missed by one is a common mistake."""
    def step(b):
        return {"verb": b["kind"], "start": b["line"], "end": b["line"], "text": b["condition"] if b["kind"] == "READ" else f"{b['kind']} {b['condition']}".strip()}
    decided = [d for w in writes if (d := _deciding(source, w["start"]))]
    names = {n for d in decided for n in _names(d["condition"])}
    setters = [s for s in statements(source) if s["verb"] == "MOVE" and names & set(s["stores"]) and not CLEARS.match(s["text"])]
    causes = [d for s in setters if (d := _deciding(source, s["start"])) and d["line"] in hit]
    causes.sort(key=lambda d: not re.search(r"[<>]", d["condition"]))
    out, seen = [], set()
    for s in [*writes, *map(step, causes), *map(step, decided)]:
        if s["start"] not in seen:
            seen.add(s["start"])
            out.append(s)
    return out


def behind(mid: str, diff: dict, hit: set[int], depth: int = 4, most: int = 8) -> dict:
    """The COBOL statements that made the value of a parity difference, and the one to look at first: the
    COMPUTE, MULTIPLY or DIVIDE among them, else other arithmetic, else the statement that stores the field.
    Only statements the test ran count. Empty when nothing can be said, such as for a translation that crashed."""
    source, outline = patched_source(mid), index(mid)
    ran = [s for s in statements(source) if any(n in hit for n in range(s["start"], s["end"] + 1))]
    field, steps, seen = diff["field"], [], set()
    if field == "(crash)":
        return {"cobol_lines": None, "paragraph": None, "steps": []}
    if diff["file"] == "stdout":
        level = _shown_by(ran, str(diff["expected"] if diff["expected"] != "<missing>" else diff["actual"]))
    else:
        records = _record_of(source, diff["file"])
        writes = [s for s in ran if s["verb"] in ("WRITE", "REWRITE") and set(s["stores"]) & set(records)]
        groups = {f["name"]: f["groups"] for f in outline["fields"]}
        wanted = {field.upper(), *groups.get(field.upper(), [])}
        level = [s for s in ran if s["verb"] not in ("WRITE", "REWRITE", "READ", "INITIALIZE") and field.upper() in s["stores"]]
        if field == "(record)" and (writes or records):
            steps = _record_steps(source, writes or [s for s in statements(source) if s["verb"] in ("WRITE", "REWRITE") and set(s["stores"]) & set(records)], hit)
            level, wanted = [], set()
        level = level or [s for s in ran if s["verb"] not in ("WRITE", "REWRITE", "INITIALIZE") and wanted & set(s["stores"])] or ([] if steps else writes)
    for _ in range(depth):
        level = [s for s in level if s["start"] not in seen]
        if not level:
            break
        steps += level
        seen |= {s["start"] for s in level}
        needs = {n for s in level for n in s["reads"]}
        level = [s for s in ran if s["verb"] not in ("WRITE", "REWRITE", "INITIALIZE") and needs & set(s["stores"])]
        level = [s for s in level if not CLEARS.match(s["text"])]  # clearing a field explains nothing
    steps = steps[:most]
    first = next((s for verbs in (CUTS, MATHS) for s in steps if s["verb"] in verbs), None)
    first = first or next((s for s in steps if field == "(record)" and s["verb"] not in ("WRITE", "REWRITE")), steps[0] if steps else None)
    show = [{"cobol_lines": [s["start"], s["end"]], "paragraph": paragraph_at(outline, s["start"]), "code": s["text"]} for s in steps]
    return {"cobol_lines": [first["start"], first["end"]] if first else None,
            "paragraph": paragraph_at(outline, first["start"]) if first else None, "steps": show}


def hint(diff: dict, why: dict) -> str | None:
    """The likely cause, when the two values themselves give it away: a last digit that was rounded, not cut off."""
    first = next((s["code"] for s in why["steps"] if s["cobol_lines"] == why["cobol_lines"]), "")
    try:
        a, b = Decimal(str(diff["expected"]).strip()), Decimal(str(diff["actual"]).strip())
    except InvalidOperation:
        return None
    if a.as_tuple().exponent != b.as_tuple().exponent or first.split(" ")[0].upper() not in CUTS or "ROUNDED" in first.upper():
        return None
    if abs(b) - abs(a) == Decimal(1).scaleb(a.as_tuple().exponent):
        return ("The COBOL statement has no ROUNDED, so it cuts off the digits that do not fit. The translation is one unit further from "
                "zero in the last digit, as rounding gives. Cut the value off instead (in Python: rounding=ROUND_DOWN).")
    return None


def failures(mid: str, diffs: list[dict], hits: dict[str, set[int]], found: list[dict]) -> list[dict]:
    """Each different field of each test once, with the COBOL statements behind it and the lines of the translation."""
    out: dict[tuple, dict] = {}
    for d in diffs:
        key = (d["test_id"], d["file"], d["field"])
        if key in out:
            out[key]["count"] += 1
            continue
        why = behind(mid, d, hits.get(d["test_id"], set()))
        near = mapped(found, *why["cobol_lines"]) if why["cobol_lines"] else None
        out[key] = {**d, "count": 1, **why, "hint": hint(d, why), "python_lines": near and near["python_lines"]}
    return list(out.values())
