"""Where the original silently loses digits: an ADD, COMPUTE or MOVE whose result is too big for its field. COBOL
drops the leading digits and carries on, so 1,000,000,000 becomes 0. No AI here.

How: a copy of the program gets ON SIZE ERROR on each of those statements. When it triggers, COBOL leaves the field
alone, so the copy prints a marker and then runs the statement again as it was written: the result is the original's.

Why: in a study of 754 COBOL programs 22% could lose digits this way (Ironproof, 2026), and planted changes cannot stand
in for such faults (Just et al., FSE 2014).
"""
import hashlib
import re
import shutil
import textwrap
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from runner import genrun
from runner.branches import code_lines
from runner.build import CompileError, build
from runner.cobol_mutate import VERB, _code, differs, workers
from runner.paths import BUILD
from runner.programs import patched_source
from runner.run import run_test

NAME = r"[A-Z0-9][\w-]*(?:\s+(?:OF|IN)\s+[A-Z][\w-]*)*(?:\s*\([^()]*\))?"
MATHS = re.compile(rf"(ADD|SUBTRACT|MULTIPLY|DIVIDE)\s.*\s(?:GIVING|TO|FROM|BY|INTO)\s+({NAME})(?:\s+ROUNDED)?|(COMPUTE)\s+({NAME})(?:\s+ROUNDED)?\s*=.+", re.I)
SEVERAL = re.compile(rf"((?:ADD|SUBTRACT)\s+(?:{NAME}|[\d.]+)\s+(?:TO|FROM))((?:\s+{NAME}){{2,}})", re.I)
MOVE = re.compile(rf"MOVE\s+(?!(?:SPACE|ZERO|LOW-VALUE|HIGH-VALUE|QUOTE))({NAME})\s+TO\s+({NAME})", re.I)
MARK = "~LG"
WIDTH = 230


def statements(source: str) -> list[dict]:
    """Every ADD, SUBTRACT, MULTIPLY, DIVIDE and COMPUTE, and every MOVE of one field to another: its lines, text and
    the fields it stores into."""
    lines, code = source.split("\n"), code_lines(source)
    start = next(i for i, (_, c) in enumerate(code) if c.strip().upper().startswith("PROCEDURE DIVISION"))
    body = [(n, _code(lines[n - 1].rstrip("\r"))) for n, _ in code[start + 1:]]
    out, i, in_exec = [], 0, False
    while i < len(body):
        first = body[i][1].strip()
        in_exec = in_exec or bool(re.match(r"EXEC\s", first, re.I))
        if in_exec:
            in_exec = "END-EXEC" not in first.upper()
            i += 1
            continue
        j = i + 1
        while j < len(body) and not body[j - 1][1].rstrip().endswith(".") and not VERB.match(body[j][1].strip()):
            j += 1
        text = " ".join(c.strip() for _, c in body[i:j])
        stop = text.endswith(".")
        text = text.rstrip(". ")
        m, move = MATHS.fullmatch(text), MOVE.fullmatch(text)
        many = SEVERAL.fullmatch(text)  # ADD X TO A B is ADD X TO A, then ADD X TO B
        if (m or move or many) and "SIZE ERROR" not in text.upper():
            verb, after = text.split()[0].upper(), body[j][1].strip().upper() if j < len(body) else ""
            code_text = " ".join(" ".join(lines[n - 1][7:72].split()) for n, _ in body[i:j]).rstrip(". ")
            fields = re.findall(NAME, many[2], re.I) if many else [move[2] if move else m[2] or m[4]]
            out.append({"first": body[i][0], "last": body[j - 1][0], "verb": verb, "from": move[1] if move else None,
                        "stop": stop, "ended": after.startswith(f"END-{verb}"), "code": code_text,
                        "parts": [(" ".join(f.upper().split()), f"{many[1]} {f}" if many else code_text) for f in fields]})
        i = j
    return out


def instrument(text: str, stmts: list[dict]) -> str:
    """The copy that prints a marker. Every line keeps its number."""
    lines = [l.rstrip("\r") for l in text.split("\n")]
    for s in stmts:
        new, end = [], f"END-{s['verb']}"
        for field, code in s["parts"]:
            mark = f"DISPLAY '{MARK}{s['first']}~' UPON SYSERR"
            if s["verb"] in ("ADD", "SUBTRACT") and " GIVING " not in code.upper():  # adding to a field that was never set is another matter
                mark = f"IF {field} IS NUMERIC {mark} END-IF"
            if s["verb"] == "MOVE":
                new.append(f"IF {s['from']} IS NUMERIC COMPUTE {field} = {s['from']} ON SIZE ERROR {mark} END-COMPUTE END-IF {code}")
            else:  # one END for the statement inside, one for the statement around it
                new.append(f"{code} ON SIZE ERROR {mark} {code} {end}" + f" {end}" * (len(new) + 1 < len(s["parts"]) or not s["ended"]))
        new = " ".join(new)
        rows = textwrap.wrap(new + "." * s["stop"], WIDTH, break_on_hyphens=False)
        if len(rows) <= s["last"] - s["first"] + 1:
            for n in range(s["first"], s["last"] + 1):
                lines[n - 1] = " " * 11 + rows.pop(0) if rows else ""
    return "\n".join(lines)


def prepare(mid: str) -> tuple[Path, list[dict]]:
    """The compiled copy and the statements it watches. A MOVE of text is not arithmetic: the compiler rejects the
    check on it, and it is left out. Kept in build/ until the program changes."""
    source = patched_source(mid)
    stamp = hashlib.sha256((source + Path(__file__).read_text(encoding="utf-8")).encode()).hexdigest()[:16]
    lib, kept = BUILD / "lost" / f"{mid}-{stamp}", BUILD / "lost" / f"{mid}-{stamp}.txt"
    stmts = statements(source)
    if kept.exists():
        watched = {int(x) for x in kept.read_text().split()}
        return lib, [s for s in stmts if s["first"] in watched]
    lib.parent.mkdir(parents=True, exist_ok=True)
    build() if mid == "CBACT04C" else genrun.build(mid)
    while True:
        shutil.rmtree(lib, ignore_errors=True)
        try:
            genrun.compile_copy(mid, source, lib, lambda text: instrument(text, stmts))
            break
        except CompileError as e:
            text = {n.split()[0].upper() for n in re.findall(r"error: '([^']+)' is not a numeric value", e.full)}
            lines = {int(n) for n in re.findall(rf"{mid}\.cbl:(\d+): error", e.full)}  # can be a line or two out
            bad = ({s["first"] for s in stmts if (s["from"] or "").upper().split(" ")[0] in text}
                   or {s["first"] for s in stmts if lines & set(range(s["first"], s["last"] + 1))})
            if not bad:
                raise
            stmts = [s for s in stmts if s["first"] not in bad]
    kept.write_text(" ".join(str(s["first"]) for s in stmts))
    return lib, stmts


def lines_lost(mid: str, files: dict, lib: Path) -> tuple[set[int], dict]:
    """(the first lines of the statements that lost digits in one run of the copy, the run)."""
    r = run_test(files, module=mid, lib=lib)
    return {int(n) for n in re.findall(rf"{MARK}(\d+)~", r["stdout"])}, r


def find(mid: str, cases: list[dict]) -> dict:
    """The statements at which any of the cases made the original lose digits, with the tests that show it."""
    lib, stmts = prepare(mid)
    with ThreadPoolExecutor(workers()) as pool:
        runs = list(pool.map(lambda c: lines_lost(mid, c["files"], lib), cases))
    seen: dict[int, list[str]] = {}
    for c, (lines, r) in zip(cases, runs):
        # The copy only watches. Were its output ever not the original's, what it saw would say nothing about the original.
        if not differs(mid, c, r):
            for n in lines:
                seen.setdefault(n, []).append(c["test_id"])
    return {"module": mid, "watched": len(stmts), "tests": len(cases),
            "lost": [{"line": s["first"], "code": s["code"], "fields": [f for f, _ in s["parts"]], "tests": seen[s["first"]]} for s in stmts if s["first"] in seen]}
