"""One-shot baseline: Gemini writes 10 tests AND guesses their outputs. GnuCOBOL decides who was right."""
import time

from engine import config
from engine.analyze import numbered_source
from engine.generate import SCHEMA as GEN_SCHEMA, WORKED_EXAMPLE, encode_inputs
from engine.gemini_client import call_json
from engine.loop import decode_outputs, record_run
from runner import coverage
from runner.paths import SOURCE
from runner.run import run_test

GUESS_FIELDS = ["TRAN-ID", "TRAN-TYPE-CD", "TRAN-CAT-CD", "TRAN-SOURCE", "TRAN-DESC", "TRAN-AMT", "TRAN-CARD-NUM"]

SCHEMA = {
    "type": "object",
    "properties": {"tests": {"type": "array", "items": {
        "type": "object",
        "properties": {
            "description": {"type": "string"},
            "inputs": GEN_SCHEMA["properties"]["tests"]["items"]["properties"]["inputs"],
            "expected_transact": {"type": "array", "items": {"type": "object", "properties": {
                f: {"type": "string"} for f in GUESS_FIELDS}}},
        },
        "required": ["description", "inputs", "expected_transact"]}}},
    "required": ["tests"],
}


def prompt() -> str:
    return f"""Write 10 unit tests for the COBOL batch program CBACT04C below, covering as much of its
logic as you can. For each test give the input records as JSON field values (copybook field names,
files TCATBALF, ACCTFILE, XREFFILE, DISCGRP; a file you omit uses the shipped sample data, and the
program runs with PARM-DATE '2022071800') and the EXPECTED TRANSACT output records with the fields
{", ".join(GUESS_FIELDS)} as strings (amounts like "12.50").

Example input shape: {WORKED_EXAMPLE["inputs"]}

SOURCE
{numbered_source(SOURCE.read_text())}
"""


def _norm(field: str, v) -> str:
    s = str(v if v is not None else "").strip()
    if field in ("TRAN-AMT",):
        try:
            return f"{float(s):.2f}"
        except ValueError:
            return s
    if field == "TRAN-CAT-CD":
        return s.lstrip("0") or "0"
    return s


def run(on_event=None) -> dict:
    t0 = time.perf_counter()
    reply = call_json("baseline", prompt(), SCHEMA, config.BASELINE_MODEL, on_event)
    hit, covered, executable = set(), set(), set()
    fields_total = wrong = 0
    tests = []
    for i, t in enumerate(reply.get("tests", [])[:10], 1):
        try:
            files = encode_inputs(t.get("inputs") or {})
        except ValueError as e:
            record_run(f"BASE{i:02d}", "baseline", {}, error=f"invalid input: {e}")
            tests.append({"n": i, "error": str(e)})
            continue
        result = run_test(files)
        record_run(f"BASE{i:02d}", "baseline", result)
        hit |= set(result["lines_hit"])
        covered |= set(result["arms_hit"])
        executable |= set(result["executable"])
        actual = decode_outputs(result)["TRANSACT"]
        guessed = t.get("expected_transact") or []
        for k in range(max(len(actual), len(guessed))):
            a = actual[k] if k < len(actual) else {}
            g = guessed[k] if k < len(guessed) else {}
            for f in GUESS_FIELDS:
                fields_total += 1
                wrong += _norm(f, g.get(f)) != _norm(f, a.get(f))
        tests.append({"n": i, "description": t.get("description"), "records_expected": len(guessed),
                      "records_actual": len(actual)})
    s = coverage.summary(hit, covered, executable) if executable else {"line_pct": 0, "arm_pct": 0}
    return {"line_pct": s["line_pct"], "arm_pct": s["arm_pct"], "fields_guessed": fields_total,
            "fields_wrong": wrong, "wrong_pct": round(100 * wrong / max(fields_total, 1), 1),
            "tests": tests, "seconds": round(time.perf_counter() - t0, 1)}
