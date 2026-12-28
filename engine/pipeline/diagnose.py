"""Why a comparison failed: what was observed, then what may be behind it.

Simple checks come first and need no model. A model can add an explanation when an engineer asks. Every cause here is
a suspicion until a corrected version passes the test; `verification` says which it is.
"""
import re
from decimal import Decimal, InvalidOperation

from engine import config
from engine.gemini_client import call_json
from engine.pipeline import knowledge, program, store
from runner import trace

SCHEMA = {"type": "object", "required": ["cause", "correction"], "properties": {"cause": {"type": "string"}, "correction": {"type": "string"}}}
FIXES = {
    "Decimal precision": "Keep the value in decimal.Decimal and cut it to the decimals of its PIC at every store.",
    "Rounding mismatch": "COBOL cuts off extra decimals unless the statement says ROUNDED. Use quantize(..., rounding=ROUND_DOWN) at the same place.",
    "Incorrect conditional logic": "Compare the condition in the Python code with the COBOL line, above all > against >= and < against <=.",
    "Missing business rule": "Find the branch that prints or writes this in the COBOL and add it.",
    "Incorrect variable conversion": "Check the name, type and length of the variable against its PIC.",
    "Input parsing mismatch": "Read the input as the COBOL does: field length first, then the number in it, and 0 for text that is not a number.",
    "Record formatting issue": "Print every field at the full length of its PIC: text filled with spaces on the right, and in an edited PIC spaces in place of leading zeros.",
    "Missing dependency": "Only Python's standard library is there. Replace the import or add the called program's code.",
    "Unsupported construct": "This part needs something GnuCOBOL does not offer here. Check it on the mainframe.",
    "File handling difference": "Check which files are opened, what happens when one is empty, and that every output file is written.",
    "Unknown": "Compare the two programs at the lines shown.",
}
ERRORS = [(r"ModuleNotFoundError|ImportError", "Missing dependency"), (r"FileNotFoundError|IsADirectoryError|PermissionError|io\.Unsupported", "File handling difference"),
          (r"InvalidOperation|ConversionSyntax|could not convert|invalid literal|EOFError|IndexError", "Input parsing mismatch"), (r"NameError|KeyError|AttributeError|TypeError|ZeroDivisionError", "Incorrect variable conversion")]


def _number(text: str) -> Decimal | None:
    m = re.search(r"[+-]?\d+(?:\.\d+)?(?=\s*$)", text or "")
    try:
        return Decimal(m[0]) if m else None
    except InvalidOperation:
        return None


def _same_but_layout(d: dict) -> bool:
    words = [" ".join(d[side].split()) for side in ("expected", "actual")]
    if words[0] == words[1]:
        return True
    a, b = _number(d["expected"]), _number(d["actual"])
    text = [re.sub(r"[+-]?\d+(?:\.\d+)?\s*$", "", w).strip() for w in words]
    return a is not None and a == b and text[0] == text[1]


def category(status: str, diffs: list[dict], stderr: str) -> tuple[str, str]:
    """(category, why it looks like that)"""
    if status == "unsupported":
        return "Unsupported construct", "The original cannot run here."
    if status == "timed_out":
        return "Incorrect conditional logic", "The Python program did not finish. A loop may never reach its end."
    if status in ("runtime_error", "compilation_error"):
        last = (stderr.strip().split("\n") or [""])[-1][:300]
        return next((c for p, c in ERRORS if re.search(p, stderr)), "Unknown"), f"Python stopped: {last}"
    if not diffs:
        return "Unknown", "Nothing differs."
    if all(re.sub(r"\s+", "", d["expected"]) == re.sub(r"\s+", "", d["actual"]) for d in diffs):
        return "Record formatting issue", "Only spaces differ."
    if any(d["where"].startswith("OUT.") and not d["field"] and "" in (d["expected"].strip(), d["actual"].strip()) for d in diffs):
        return "File handling difference", "One program writes a record that the other does not."
    # A line that says the same with other spaces or zeros is layout; what is left decides.
    left = [d for d in diffs if not _same_but_layout(d)]
    if not left:
        return "Record formatting issue", "Both say the same. Only spaces, leading zeros or the way a number is written differ."
    diffs = left
    pairs = [(d, _number(d["expected"]), _number(d["actual"])) for d in diffs]
    words = [d for d, a, b in pairs if a is None or b is None]
    if any(d["where"] not in ("output", "exit code") and "written" in d["expected"] and d["line"] is None and not d["field"] for d in diffs):
        return "File handling difference", "A file is written by one program only."
    if words:
        gone = all(d["actual"] in ("(no line)", "(nothing)", "(not printed)") for d in words)
        return ("Missing business rule", "The Python program leaves out something the original prints.") if gone else (
            "Incorrect conditional logic", "The two programs report different decisions, so they took different branches.")
    if all(a is not None and b is not None and abs(a - b) <= Decimal("0.01") for _, a, b in pairs):
        return "Rounding mismatch", "The numbers are at most one cent apart."
    if all(abs(a - b) < 1 for _, a, b in pairs):
        return "Decimal precision", "The numbers differ after the decimal point."
    return "Unknown", "The numbers differ by more than rounding explains."


def _printed_by(a: dict, code: list, fields: set[str]) -> dict[int, str]:
    """The DISPLAY lines that name these fields, and where the variables on them are declared."""
    shown = {n: c.strip() for n, c in code if re.match(r"\s*DISPLAY\b", c, re.I) and any(f.upper() in c.upper() for f in fields)}
    used = {w for c in shown.values() for w in re.findall(r"[A-Z0-9][A-Z0-9-]*", re.sub(r"\"[^\"]*\"|'[^']*'", "", c.upper()))}
    lines = dict(code)
    return {**shown, **{f["line"]: lines[f["line"]].strip() for f in a["fields"] if f["name"].upper() in used and f["line"] in lines and not f["copybook"]}}


def _cobol_evidence(project: dict, test: dict, diffs: list[dict], layout: bool = False) -> list[dict]:
    """Lines of the original that print the differing text, with the condition above them; for layout, how it is printed."""
    a, code, out = program.analyze(project), program.lines_of(project["source"]), {}
    if layout and (out := _printed_by(a, code, {d["field"] for d in diffs if d["field"]})):
        return [{"line": n, "code": out[n], "paragraph": program.paragraph(a, n)} for n in sorted(out)][:8]
    texts = {t for d in diffs for side in ("expected", "actual") for t in [re.sub(r"^\s*[\w -]{1,38}[:=]\s*", "", d[side]).strip()] if len(t) > 2}
    for n, c in code:
        if any(f'"{t}"' in c or f"'{t}'" in c for t in texts):
            arm = next((b for b in reversed(a["branches"]) for x in b["arms"] if x["start"] and x["start"] <= n <= x["end"]), None)
            for line in ([arm["line"]] if arm else []) + [n]:
                out[line] = next(c.strip() for m, c in code if m == line)
    if not out:
        names = {d["field"].upper().replace(" ", "-") for d in diffs if d["field"]}
        for n, c in code:
            if any(re.search(rf"(?<![\w-]){re.escape(x)}\b", c.upper()) for x in names) and not re.match(r"\s*\d\d\s", c):
                out[n] = c.strip()
    return [{"line": n, "code": out[n], "paragraph": program.paragraph(a, n)} for n in sorted(out)][:8]


def _python_evidence(code: str, cobol: list[dict], stderr: str) -> list[dict]:
    lines, found = code.split("\n"), trace.anchors(code)
    hit = [int(m) for m in re.findall(r'File "[^"]*prog\.py", line (\d+)', stderr)][-1:]
    if not hit:
        for e in cobol:
            if m := trace.mapped(found, e["line"], e["line"]):
                hit += [n for n in range(m["python_lines"][0], m["python_lines"][1] + 1) if re.search(r"\b(if|elif|while)\b|quantize|round\(", lines[n - 1])] or [m["python_lines"][0]]
    return [{"line": n, "code": lines[n - 1].strip()} for n in sorted(set(hit)) if 0 < n <= len(lines)][:8]


def one(project: dict, conversion: dict, test: dict, result: dict, rules: list[dict]) -> dict:
    """The diagnosis of one test that did not pass."""
    diffs, stderr = result["differences"], result["python_execution"]["stderr"]
    kind, why = category(result["comparison_status"], diffs, stderr)
    cobol = _cobol_evidence(project, test, diffs, kind == "Record formatting issue")
    about = [r for r in rules if r["review_status"] != "rejected" and any(s["start_line"] <= e["line"] <= s["end_line"] for s in r["source_refs"] for e in cobol)]
    past = [f for f in store.versions(project["project_id"], "fix") if f["verified"] and f["category"] == kind][-3:]
    found = knowledge.search(project["project_id"], project["source_revision"], f"{kind}: {why} {diffs[0]['expected'] if diffs else ''}", document_types=["verified_fix", "engineer_correction"])
    return {"test_id": result["test_id"], "title": test["title"], "status": result["comparison_status"], "category": kind, "observed": diffs[:5], "error": stderr[-1500:] if not diffs else "",
            "expected_from": "The original program, run on GnuCOBOL", "suspected_cause": why, "suggested_correction": FIXES[kind], "cobol_evidence": cobol,
            "python_evidence": _python_evidence(conversion["generated_files"][0]["content"], cobol, stderr), "rules": [{k: r[k] for k in ("rule_id", "title", "condition", "review_status")} for r in about],
            "earlier_fixes": [{k: f[k] for k in ("category", "correction", "created_at")} for f in past], "knowledge": [c.model_dump() for c in found.results],
            "knowledge_warnings": found.warnings, "verification": "suspected, not confirmed", "by": "simple checks"}


def explain(project: dict, conversion: dict, d: dict, log=lambda m: None) -> dict:
    """The same diagnosis with a model's explanation beside it. It stays a suspicion."""
    prompt = f"""A Python translation of a COBOL program gives a different result. The original is right by definition. Say what in the Python code causes it.

COBOL:
{chr(10).join(f'{n:4d} {c}' for n, c in program.lines_of(project['source']))[:40_000]}

Python:
{chr(10).join(f'{n:4d} {l}' for n, l in enumerate(conversion['generated_files'][0]['content'].split(chr(10)), 1))[:40_000]}

Test: {d['title']}
Differences (expected is the original): {d['observed']}
{d['error']}

Return JSON with:
- cause: one or two plain sentences that name the Python line and the COBOL line.
- correction: one plain sentence that says what to change. No code for this one input only."""
    reply = call_json("pipeline_diagnose", prompt, SCHEMA, config.GENERATION_MODEL, on_event=log, most_retries=1, timeout=60)
    return {**d, "model_cause": str(reply["cause"])[:1000], "model_correction": str(reply["correction"])[:1000], "model": config.GENERATION_MODEL}


def as_text(found: list[dict], tests: dict[str, dict], results: dict[str, dict]) -> str:
    """Failures for the prompt that asks for a correction: the shortest inputs first."""
    out = []
    for d in sorted(found, key=lambda d: len(tests[d["test_id"]]["stdin"]))[:4]:
        t, r = tests[d["test_id"]], results[d["test_id"]]
        out.append(f"Input:\n{t['stdin'][:1500]}" + "".join(f"\nFile {f['name']}:\n{f['content'][:1500]}" for f in t["input_files"])
                   + "\n" + "\n".join(f"{o['where']}{' line ' + str(o['line']) if o['line'] else ''}{', field ' + o['field'] if o.get('field') else ''}: original {o['expected']!r}, translation {o['actual']!r}" for o in d["observed"])
                   + f"\nOriginal output:\n{r['cobol_execution']['stdout'][:2000]}\nTranslation output:\n{r['python_execution']['stdout'][:2000]}\n{d['error'][:600]}\nIt looks like: {d['category']}. {d['suspected_cause']}")
    return "\n---\n".join(out)
