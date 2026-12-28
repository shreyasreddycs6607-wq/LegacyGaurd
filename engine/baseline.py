"""One-shot baseline: Gemini writes 10 tests AND guesses their outputs. GnuCOBOL decides who was right."""
import time

from engine import config
from engine.analyze import numbered_source
from engine.gemini_client import call_json
from engine.generate import SCHEMA as GEN_SCHEMA, WORKED_EXAMPLE, encode_inputs, file_schema
from engine.loop import MASKED, decode_outputs, record_run
from runner import coverage, programs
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


def _output_key(module: str) -> str:
    """The output whose records are guessed and scored: the program's first output file, or what it DISPLAYs."""
    return "TRANSACT" if module == "CBACT04C" else (programs.spec(module).outputs or ["stdout"])[0]


def _output_fields(module: str, out_key: str) -> list[str]:
    if module == "CBACT04C":
        return GUESS_FIELDS
    if out_key == "stdout":
        return ["line"]
    return [f.name for f in programs.spec(module).layout(out_key) if not f.name.startswith("FILLER") and f.name not in MASKED]


def _actual(module: str, result: dict, out_key: str) -> list[dict]:
    if out_key == "stdout":
        return [{"line": ln.rstrip()} for ln in result["sysout"].strip().splitlines()]
    return decode_outputs(result, module).get(out_key, [])


def schema_for(module: str = "CBACT04C") -> tuple[dict, str, str, list[str]]:
    """Return (json_schema, output_prop_name, primary_output_key, guess_fields)."""
    if module == "CBACT04C":
        return SCHEMA, "expected_transact", "TRANSACT", GUESS_FIELDS
    out_key = _output_key(module)
    fields = _output_fields(module, out_key)
    input_props = {k: file_schema(k, programs.spec(module).layout(k)) for k in programs.spec(module).inputs}
    schema = {
        "type": "object",
        "properties": {"tests": {"type": "array", "items": {
            "type": "object",
            "properties": {
                "description": {"type": "string"},
                "inputs": {"type": "object", "properties": input_props},
                "expected_outputs": {"type": "array", "items": {"type": "object", "properties": {
                    f: {"type": "string"} for f in fields}}},
            },
            "required": ["description", "inputs", "expected_outputs"]}}},
        "required": ["tests"],
    }
    return schema, "expected_outputs", out_key, fields


def prompt(module: str = "CBACT04C") -> str:
    if module == "CBACT04C":
        return f"""Write 10 unit tests for the COBOL batch program CBACT04C below, covering as much of its
logic as you can. For each test give the input records as JSON field values (copybook field names,
files TCATBALF, ACCTFILE, XREFFILE, DISCGRP; a file you omit uses the shipped sample data, and the
program runs with PARM-DATE '2022071800') and the EXPECTED TRANSACT output records with the fields
{", ".join(GUESS_FIELDS)} as strings (amounts like "12.50").

Example input shape: {WORKED_EXAMPLE["inputs"]}

SOURCE
{numbered_source(SOURCE.read_text())}
"""
    _, out_prop, out_key, fields = schema_for(module)
    return f"""Write 10 unit tests for the COBOL {programs.kind(module)} {module} below, covering as much of its
logic as you can. For each test give the input records as JSON field values (copybook field names,
files {", ".join(programs.spec(module).inputs)}; a file you omit uses the shipped sample data) and `{out_prop}` with
the EXPECTED {"DISPLAY output lines" if out_key == "stdout" else out_key + " output records"} containing the fields {", ".join(fields)} as strings.

SOURCE
{numbered_source(programs.patched_source(module))}
"""


def _norm(field: str, v) -> str:
    s = str(v if v is not None else "").strip()
    if field in ("TRAN-AMT",) or field.endswith("-AMT") or field.endswith("-BAL"):
        try:
            return f"{float(s):.2f}"
        except ValueError:
            return s
    if field == "TRAN-CAT-CD":
        return s.lstrip("0") or "0"
    return s


def run(on_event=None, module: str = "CBACT04C") -> dict:
    t0 = time.perf_counter()
    schema, out_prop, out_key, guess_fields = schema_for(module)
    reply = call_json("baseline", prompt(module), schema, config.BASELINE_MODEL, on_event)
    hit, covered, executable = set(), set(), set()
    fields_total = wrong = 0
    tests, cases = [], []
    for i, t in enumerate(reply.get("tests", [])[:10], 1):
        try:
            files = encode_inputs(t.get("inputs") or {}, module)
        except ValueError as e:
            record_run(f"BASE{i:02d}", "baseline", {}, error=f"invalid input: {e}", mid=module)
            tests.append({"n": i, "error": str(e)})
            continue
        result = run_test(files, module=module)
        from engine.loop import raw_outputs
        cases.append({"test_id": f"BASE{i:02d}", "files": files,
                      "golden": {**raw_outputs(result, module), "rc": result["rc"]}})
        record_run(f"BASE{i:02d}", "baseline", result, mid=module)
        hit |= set(result["lines_hit"])
        covered |= set(result["arms_hit"])
        executable |= set(result["executable"])
        actual = _actual(module, result, out_key)
        guessed = t.get(out_prop) or []
        for k in range(max(len(actual), len(guessed))):
            a = actual[k] if k < len(actual) else {}
            g = guessed[k] if k < len(guessed) else {}
            for f in guess_fields:
                fields_total += 1
                wrong += _norm(f, g.get(f)) != _norm(f, a.get(f))
        tests.append({"n": i, "description": t.get("description"), "records_expected": len(guessed),
                      "records_actual": len(actual)})
    s = coverage.summary(hit, covered, executable, coverage.module_arms(module)) if executable else {"line_pct": 0, "arm_pct": 0}
    return {"module": module, "line_pct": s["line_pct"], "arm_pct": s["arm_pct"], "fields_guessed": fields_total,
            "fields_wrong": wrong, "wrong_pct": round(100 * wrong / max(fields_total, 1), 1),
            "tests": tests, "cases": cases, "seconds": round(time.perf_counter() - t0, 1)}
