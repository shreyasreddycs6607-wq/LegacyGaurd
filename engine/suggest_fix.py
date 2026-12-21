"""Suggest a fix for a Python translation that differs from GnuCOBOL's outputs.

Gemini proposes a one-snippet patch. We never trust it: the snippet must occur exactly once in the
translation, cited COBOL lines must exist, and the patched translation is re-run on every accepted
test. Only that re-run decides "verified".
"""
import types
from pathlib import Path

from engine import config
from engine.analyze import numbered_source
from engine.gemini_client import call_json
from runner.paths import SOURCE
from runner.parity import TRANSLATIONS, check

ROOT = Path(__file__).resolve().parent.parent
MAX_DIFFS = 15

SCHEMA = {"type": "object", "properties": {
    "cause": {"type": "string"},
    "cobol_lines": {"type": "array", "items": {"type": "integer"}},
    "original": {"type": "string"},
    "replacement": {"type": "string"}},
    "required": ["cause", "cobol_lines", "original", "replacement"]}


def translation_path(translation: str) -> Path:
    return ROOT / (TRANSLATIONS["CBACT04C"][translation].replace(".", "/") + ".py")


def build_prompt(cobol: str, py: str, diffs: list[dict]) -> str:
    rows = "\n".join(f"{d['test_id']} {d['file']} record {d['record']} {d['field']}: "
                     f"COBOL gave {d['expected']}, Python gave {d['actual']}" for d in diffs[:MAX_DIFFS])
    return f"""A Python translation of a COBOL batch program gives different outputs from the original on GnuCOBOL.
The COBOL output is the truth. Find why the Python differs and fix the Python only.

COBOL source with line numbers:
{numbered_source(cobol)}

Python translation:
{py}

Differences (expected = COBOL):
{rows}

Return JSON with:
- cause: one or two plain sentences saying what the Python does differently from the COBOL.
- cobol_lines: the COBOL line numbers that define the correct behaviour.
- original: an exact, contiguous snippet copied from the Python translation that must change.
- replacement: the corrected text for that snippet. Change as little as possible."""


# ponytail: keyword blocklist, not a sandbox. Upgrade to a subprocess with no network if patches ever come from untrusted prompts.
UNSAFE = ("import", "__", "open(", "eval", "exec", "os.", "sys.", "subprocess", "compile")


def apply_patch(py: str, original: str, replacement: str) -> str | None:
    if any(w in replacement for w in UNSAFE):
        return None
    return py.replace(original, replacement) if original and py.count(original) == 1 else None


def suggest_fix(translation: str, cases: list[dict]) -> dict:
    base = check(translation, cases)
    if not base["diffs"]:
        return {"needed": False, "message": "Every accepted test already matches GnuCOBOL. Nothing to fix."}
    cobol, path = SOURCE.read_text(errors="replace"), translation_path(translation)
    py = path.read_text(encoding="utf8")
    r = call_json("suggest_fix", build_prompt(cobol, py, base["diffs"]), SCHEMA, config.ANALYSIS_MODEL)
    n = len(cobol.splitlines())
    lines = [x for x in r["cobol_lines"] if 1 <= x <= n]
    out = {"needed": True, "file": str(path.relative_to(ROOT)).replace("\\", "/"), "cause": r["cause"],
           "cobol_lines": lines, "original": r["original"], "replacement": r["replacement"],
           "before": {"passed": base["tests_passed"], "run": base["tests_run"]},
           "verified": False, "after": None, "note": "Evidence within the tested inputs. Inputs outside them were not checked."}
    patched = apply_patch(py, r["original"], r["replacement"])
    if patched is None:
        out["problem"] = "Gemini's snippet does not match the translation exactly once, or uses code that is not allowed in a patch, so it was not applied."
        return out
    try:
        mod = types.ModuleType("patched_translation")
        exec(compile(patched, str(path), "exec"), mod.__dict__)
        res = check(translation, cases, pymod=mod)
    except Exception as e:  # patched code may be broken; report, don't crash
        out["problem"] = f"The patched translation failed to run: {type(e).__name__}: {e}"
        return out
    out["after"] = {"passed": res["tests_passed"], "run": res["tests_run"]}
    out["verified"] = res["tests_passed"] == res["tests_run"]
    return out
