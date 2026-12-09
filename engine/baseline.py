"""One-shot baseline: Gemini writes 10 tests AND guesses their outputs. GnuCOBOL decides who was right."""
import inspect
import time
from pathlib import Path

from engine import config
from engine.analyze import numbered_source
from engine.gemini_client import call_json
from engine.generate import SCHEMA as GEN_SCHEMA, WORKED_EXAMPLE, encode_inputs, file_schema
from engine.loop import MASKED, decode_outputs, record_run
from runner import coverage
from runner import paths as runner_paths
from runner.copybook import layout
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


def compat_call(fn, *args, **kwargs):
    """Call fn passing only keyword arguments its signature accepts."""
    sig = inspect.signature(fn)
    if any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()):
        return fn(*args, **kwargs)
    allowed = {k: v for k, v in kwargs.items() if k in sig.parameters}
    return fn(*args, **allowed)


def _module_spec(module: str) -> tuple[Path, list[str], list[str]]:
    """Return (source_path, input_keys, output_keys) for a module."""
    for attr in ("module_spec", "get_module"):
        getter = getattr(runner_paths, attr, None)
        if callable(getter):
            spec = getter(module)
            if isinstance(spec, dict):
                return (
                    Path(spec["source"]),
                    list(spec.get("input_keys", runner_paths.INPUT_KEYS)),
                    list(spec.get("output_keys", ["TRANSACT", "ACCTFILE"])),
                )
    if module == "CBACT04C":
        return runner_paths.SOURCE, list(runner_paths.INPUT_KEYS), ["TRANSACT", "ACCTFILE"]
    candidate = runner_paths.SAMPLES / f"{module}.cbl"
    if candidate.exists():
        return candidate, list(runner_paths.INPUT_KEYS), ["TRANSACT", "ACCTFILE"]
    raise ValueError(f"Unknown module {module}: no source found in {runner_paths.SAMPLES}")


def _output_fields(module: str, out_key: str) -> list[str]:
    if module == "CBACT04C" and out_key == "TRANSACT":
        return GUESS_FIELDS
    return [f.name for f in compat_call(layout, out_key, module=module)
            if not f.name.startswith("FILLER") and f.name not in MASKED]


def schema_for(module: str = "CBACT04C") -> tuple[dict, str, str, list[str]]:
    """Return (json_schema, output_prop_name, primary_output_key, guess_fields)."""
    if module == "CBACT04C":
        return SCHEMA, "expected_transact", "TRANSACT", GUESS_FIELDS
    _, input_keys, output_keys = _module_spec(module)
    out_key = output_keys[0] if output_keys else "TRANSACT"
    fields = _output_fields(module, out_key)
    input_props = {k: compat_call(file_schema, k, module=module) for k in input_keys}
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
    source_path, input_keys, _ = _module_spec(module)
    if module == "CBACT04C":
        return f"""Write 10 unit tests for the COBOL batch program CBACT04C below, covering as much of its
logic as you can. For each test give the input records as JSON field values (copybook field names,
files TCATBALF, ACCTFILE, XREFFILE, DISCGRP; a file you omit uses the shipped sample data, and the
program runs with PARM-DATE '2022071800') and the EXPECTED TRANSACT output records with the fields
{", ".join(GUESS_FIELDS)} as strings (amounts like "12.50").

Example input shape: {WORKED_EXAMPLE["inputs"]}

SOURCE
{numbered_source(source_path.read_text())}
"""
    _, out_prop, out_key, fields = schema_for(module)
    return f"""Write 10 unit tests for the COBOL batch program {module} below, covering as much of its
logic as you can. For each test give the input records as JSON field values (copybook field names,
files {", ".join(input_keys)}; a file you omit uses the shipped sample data) and `{out_prop}` with
the EXPECTED {out_key} output records containing the fields {", ".join(fields)} as strings.

SOURCE
{numbered_source(source_path.read_text())}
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
    tests = []
    for i, t in enumerate(reply.get("tests", [])[:10], 1):
        try:
            files = compat_call(encode_inputs, t.get("inputs") or {}, module=module)
        except ValueError as e:
            compat_call(record_run, f"BASE{i:02d}", "baseline", {}, error=f"invalid input: {e}", module=module)
            tests.append({"n": i, "error": str(e)})
            continue
        result = compat_call(run_test, files, module=module)
        compat_call(record_run, f"BASE{i:02d}", "baseline", result, module=module)
        hit |= set(result["lines_hit"])
        covered |= set(result["arms_hit"])
        executable |= set(result["executable"])
        decoded = compat_call(decode_outputs, result, module=module)
        actual = decoded.get(out_key, [])
        guessed = t.get(out_prop) or t.get("expected_transact") or t.get("expected_outputs") or []
        for k in range(max(len(actual), len(guessed))):
            a = actual[k] if k < len(actual) else {}
            g = guessed[k] if k < len(guessed) else {}
            for f in guess_fields:
                fields_total += 1
                wrong += _norm(f, g.get(f)) != _norm(f, a.get(f))
        tests.append({"n": i, "description": t.get("description"), "records_expected": len(guessed),
                      "records_actual": len(actual)})
    s = compat_call(coverage.summary, hit, covered, executable, module=module) if executable else {"line_pct": 0, "arm_pct": 0}
    return {"module": module, "line_pct": s["line_pct"], "arm_pct": s["arm_pct"], "fields_guessed": fields_total,
            "fields_wrong": wrong, "wrong_pct": round(100 * wrong / max(fields_total, 1), 1),
            "tests": tests, "seconds": round(time.perf_counter() - t0, 1)}
