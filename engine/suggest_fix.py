"""Suggest a fix for a Python translation that differs from GnuCOBOL's outputs.

Gemini proposes a one-snippet patch. We never trust it: the snippet must occur exactly once in the
translation, cited COBOL lines must exist, and the patched translation is re-run on every accepted
test, then on new inputs the tests never used, because a patch can fit the tests and nothing else.
Only those re-runs decide "verified".
"""
import ast
import copy
import importlib
import io
import re
import tokenize
from pathlib import Path

from engine import config
from engine.analyze import numbered_source
from engine.fresh import fresh_cases
from engine.gemini_client import GeminiUnavailable, ReplayMiss, call_json, provider
from runner import programs, trace, upload_translation
from runner.mutate import try_code
from runner.parity import TRANSLATIONS, check
from runner.shrink import as_text, smallest

ROOT = Path(__file__).resolve().parent.parent
MAX_DIFFS = 15
ATTEMPTS = 2  # the second one is told what happened to the first

SCHEMA = {"type": "object", "properties": {
    "cause": {"type": "string"},
    "cobol_lines": {"type": "array", "items": {"type": "integer"}},
    "original": {"type": "string"},
    "replacement": {"type": "string"}},
    "required": ["cause", "cobol_lines", "original", "replacement"]}


def translation_source(mid: str, translation: str) -> tuple[str, str]:
    """(file, source) of a translation. A planted-bug copy keeps its whole program in SOURCE."""
    name = TRANSLATIONS[mid][translation]
    path = name.replace(".", "/") + ".py"
    if upload_translation.is_uploaded(mid, translation):
        return path, upload_translation.source(mid)
    return path, getattr(importlib.import_module(name), "SOURCE", None) or (ROOT / path).read_text(encoding="utf8")


def without_comments(py: str) -> str:
    """The code without comments and docstrings. They can name the bug (the planted ones do), and a cause that
    Gemini read in a comment is not one it found."""
    lines, drop = py.splitlines(), set()
    for t in tokenize.generate_tokens(io.StringIO(py).readline):
        if t.type == tokenize.COMMENT:
            lines[t.start[0] - 1] = lines[t.start[0] - 1][:t.start[1]].rstrip()
            if not lines[t.start[0] - 1]:  # a line that was only a comment goes, so that no gap marks the place
                drop.add(t.start[0])
    for node in ast.walk(ast.parse(py)):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef)) and ast.get_docstring(node) and len(node.body) > 1:
            drop.update(range(node.body[0].lineno, node.body[0].end_lineno + 1))
    return "\n".join(l for n, l in enumerate(lines, 1) if n not in drop).strip() + "\n"


def _rows(diffs: list[dict]) -> str:
    return "\n".join(f"{d['test_id']} {d['file']} record {d['record']} {d['field']}: "
                     f"COBOL gave {str(d['expected'])[:300]!r}, Python gave {str(d['actual'])[:300]!r}" for d in diffs[:MAX_DIFFS])


def build_prompt(cobol: str, py: str, diffs: list[dict], failed: str = "", behind: str = "") -> str:
    rows = _rows(diffs)
    helpers = "" if "translations._cobol" not in py else f"""
Shared helpers it imports from translations/_cobol.py. They are correct; do not change them:
{without_comments((ROOT / "translations/_cobol.py").read_text(encoding="utf8"))}"""
    return f"""A Python translation of a COBOL batch program gives different outputs from the original on GnuCOBOL.
The COBOL output is the truth. Find why the Python differs and fix the Python only.

COBOL source with line numbers:
{numbered_source(cobol)}

Python translation:
{py}{helpers}

Differences (expected = COBOL):
{rows}
{behind}{failed}
Return JSON with:
- cause: one or two plain sentences saying what the Python does differently from the COBOL.
- cobol_lines: the COBOL line numbers that define the correct behaviour.
- original: an exact, contiguous snippet copied from the Python translation (never from the COBOL) that must change.
- replacement: the corrected text for that snippet. Change as little as possible."""


# ponytail: keyword blocklist, not a sandbox. Upgrade to a subprocess with no network if patches ever come from untrusted prompts.
UNSAFE = ("import", "__", "open(", "eval", "exec", "os.", "sys.", "subprocess", "compile")


# The translations written by rule run EXEC and OPEN statements through their machine, w: not Python's exec or open.
MACHINE = re.compile(r"\bw\.(?:exec|open)\(")


def apply_patch(py: str, original: str, replacement: str) -> str | None:
    if any(word in MACHINE.sub("(", replacement) for word in UNSAFE):
        return None
    return py.replace(original, replacement) if original and py.count(original) == 1 else None


def _schema(py: str) -> dict:
    """A local model picks the line to change from the lines that exist; small ones misquote, or quote the COBOL."""
    if not config.LOCAL:
        return SCHEMA
    s = copy.deepcopy(SCHEMA)
    lines = dict.fromkeys(l.strip() for l in py.splitlines())
    s["properties"]["original"]["enum"] = [l for l in lines if l and py.count(l) == 1]
    return s


def statements_behind(mid: str, diffs: list[dict], cases: list[dict]) -> str:
    """The COBOL statements the first different fields come from, found by reading the program backwards (runner.trace)."""
    out, seen = [], set()
    for f in trace.failures(mid, diffs, {c["test_id"]: set(c.get("lines_hit") or []) for c in cases}, []):
        if f["cobol_lines"] and tuple(f["cobol_lines"]) not in seen and len(seen) < 4:
            seen.add(tuple(f["cobol_lines"]))
            out.append(f"- {f['file']} {f['field']}: " + "; ".join(f"line {s['cobol_lines'][0]} {s['code']}" for s in f["steps"][:4]) + (f" {f['hint']}" if f["hint"] else ""))
    return "\nCOBOL statements these values come from, the last store first:\n" + "\n".join(out) + "\n" if out else ""


def suggest_fix(translation: str, cases: list[dict], mid: str = "CBACT04C") -> dict:
    base = check(translation, cases, mod=mid)
    if not base["diffs"]:
        return {"needed": False, "message": "Every accepted test already matches GnuCOBOL. Nothing to fix."}
    cobol = programs.patched_source(mid)
    path, py = translation_source(mid, translation)
    py = without_comments(py)
    before = {"passed": base["tests_passed"], "run": base["tests_run"]}
    failed, out, behind = "", {}, statements_behind(mid, base["diffs"], cases)
    for attempt in range(1, ATTEMPTS + 1):
        try:
            r = call_json("suggest_fix", build_prompt(cobol, py, base["diffs"], failed, behind), _schema(py), config.ANALYSIS_MODEL)
        except (GeminiUnavailable, ReplayMiss):
            if attempt == 1:
                raise
            break  # keep the first attempt's honest result
        out, why = _attempt(r, py, cases, mid)
        out = {"needed": True, "file": path, "attempts": attempt, "before": before, **out,
               "cobol_lines": [x for x in r["cobol_lines"] if 1 <= x <= len(cobol.splitlines())],
               "note": "Evidence within the tested inputs. Inputs outside them were not checked."}
        if out["verified"]:
            break
        failed += f"""
An earlier answer did not work. Do not repeat it.
It changed: {r['original'][:600]}
to: {r['replacement'][:600]}
Result: {why}
"""
        # Only now: made small any earlier, one difference can hide what the others say about the cause.
        if attempt == 1 and (small := smallest(mid, translation, cases)):
            failed += as_text(small) + "\n"
    return out


def _attempt(r: dict, py: str, cases: list[dict], mid: str) -> tuple[dict, str]:
    """(result of applying one proposed patch to a copy, what to tell the model if it was not right)."""
    out = {"cause": r["cause"], "original": r["original"], "replacement": r["replacement"], "verified": False, "after": None}
    patched = apply_patch(py, r["original"], r["replacement"])
    if patched is None:
        out["problem"] = (f"{provider()}'s snippet does not match the translation exactly once, or uses code that is not allowed "
                          "in a patch, so it was not applied.")
        return out, out["problem"]
    res = try_code(mid, patched, cases)  # in its own process: a patch can crash or never finish
    crash = next((d["actual"] for d in res["diffs"] if d["field"] == "(crash)"), None)
    if res.get("timed_out") or crash:
        out["problem"] = "The patched translation did not finish in time." if not crash else f"The patched translation failed to run: {crash}"
        return out, out["problem"]
    out["after"] = {"passed": res["tests_passed"], "run": res["tests_run"]}
    out["verified"] = res["tests_passed"] == res["tests_run"]
    if out["verified"] and (new := fresh_cases(mid, cases)):
        res = try_code(mid, patched, new)
        out["fresh"] = {"passed": res["tests_passed"], "run": res["tests_run"]}
        if res["diffs"] or res.get("timed_out"):
            out["verified"] = False
            out["problem"] = (f"It fits every accepted test, but on {res['tests_run'] - res['tests_passed']} of {res['tests_run']} "
                              "new inputs it still differs from the original.")
            return out, out["problem"] + f" Those differences:\n{_rows(res['diffs'])}"
    return out, f"{res['tests_passed']} of {res['tests_run']} tests match. Remaining differences:\n{_rows(res['diffs'])}"
