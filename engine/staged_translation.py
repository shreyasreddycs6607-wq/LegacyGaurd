"""Generate a staged batch translation; only executable comparisons can verify it."""
import ast
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import re
import time
import uuid

from engine import config, db
from engine.analyze import numbered_source
from engine.fresh import fresh_cases
from engine.gemini_client import call_json, GeminiUnavailable, ReplayMiss
from engine.understand import public_module
from runner import programs
from runner.branches import program_map
from runner.parity import check_code, comparable, full_inputs, NOTE
from runner.run import PARM_DATE
from runner.shrink import smallest
from runner.staged import BLOCKED_ATTRS, BUILTINS

SCHEMA = {"type": "object", "properties": {"code": {"type": "string"}}, "required": ["code"]}


def traceability(code: str, source: str) -> dict:
    """Check every cited range and require a citation before each Python logic block."""
    paragraphs = {p["name"]: p for p in program_map(source)["paragraphs"]}
    lines, citations = code.splitlines(), []
    pattern = re.compile(r"# COBOL L(\d+)-L(\d+): ([\w-]+)")
    for i, line in enumerate(lines, 1):
        match = pattern.search(line)
        if not match:
            continue
        lo, hi, name = int(match[1]), int(match[2]), match[3]
        p = paragraphs.get(name, {})
        ok = bool(p and p["start"] <= lo <= hi <= p["end"])
        citations.append({"python_line": i, "start_line": lo, "end_line": hi, "paragraph": name,
                          "status": "verified" if ok else "unverified", "parser_range": p})
    tree = ast.parse(code)
    missing = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.If, ast.For, ast.While, ast.Try, ast.With)):
            previous = node.lineno - 2
            while previous >= 0 and not lines[previous].strip():
                previous -= 1
            if previous < 0 or not pattern.search(lines[previous]):
                missing.append(node.lineno)
    return {"citations": citations, "missing_blocks": missing,
            "status": "verified" if citations and not missing and all(c["status"] == "verified" for c in citations) else "unverified"}


def build_prompt(mid: str) -> str:
    spec = programs.spec(mid)
    layouts = {f.key: [asdict(field) for field in spec.layout(f.key)] for f in spec.files}
    parm = (f"The program is run with PARM date '{PARM_DATE}' (10 characters, its LINKAGE parameter).\n"
            if mid == "CBACT04C" else "")
    return f"""Translate this open-source COBOL batch module into Python. Return JSON with code only.
Expose run(files): files maps names to lists of fixed-width strings (or the literal MISSING).
Return a dictionary of output file names to fixed-width string records, stdout text and integer rc.
Preserve missing-file and return-code behavior. No file, network, environment or process access.
Imports allowed: decimal, runner.codec (encode/decode/fmt), runner.copybook (Field).
The code is rejected if it breaks these rules:
- Plain functions only: no classes (so no custom exceptions), no async, no match statements.
- The only built-ins are: {", ".join(BUILTINS)}. There is no print: return stdout as text.
- No attribute starting with {", ".join(BLOCKED_ATTRS)} and no name starting with __.
{parm}Use Decimal from strings; explicitly quantize with ROUND_DOWN at unrounded COBOL assignments.
For ROUNDED, honor the source's rounding mode (ordinary ROUNDED uses ROUND_HALF_UP).
Never use Python round() or binary floats for monetary arithmetic.
Preserve field widths, truncation, overpunch signs and record order. Date is fixed to 2022-07-18.
Before EVERY function and control-flow block, add # COBOL L<start>-L<end>: <paragraph-name>.
Each citation must lie within that parser paragraph. Do not write tests or expected outputs.
PARSER
{json.dumps(program_map(programs.patched_source(mid)))}
LAYOUTS (offsets are zero-based)
{json.dumps(layouts)}
CODEC RULES
{(Path(__file__).resolve().parent.parent / 'runner' / 'codec.py').read_text(encoding='utf-8')}
NUMBERED SOURCE
{numbered_source(programs.patched_source(mid))}"""


def translate(mid: str, cases: list[dict]) -> dict:
    public_module(mid)
    if not programs.is_batch(mid) or programs.BATCH.get(mid) == "region":
        raise ValueError("Translation requires a batch module.")
    cases = comparable(cases)
    if not cases:
        raise ValueError("Accept at least one comparable test before translating.")
    source = programs.patched_source(mid)
    prompt = build_prompt(mid)
    started = time.perf_counter()
    first_call = db.query("SELECT COALESCE(MAX(id),0) AS n FROM gemini_calls")[0]["n"]
    fingerprints = []
    ident = uuid.uuid4().hex
    folder = db.DB_PATH.parent / "staging" / ident
    folder.mkdir(parents=True, exist_ok=False)
    history, feedback, result, path = [], "", {}, None
    used = {json.dumps(full_inputs(mid, c["files"]), sort_keys=True) for c in cases}
    for attempt in range(3):  # initial proposal, then at most two repairs
        try:
            fingerprints.append(hashlib.sha256((config.ANALYSIS_MODEL + prompt + feedback).encode()).hexdigest())
            reply = call_json("translate", prompt + feedback, SCHEMA, config.ANALYSIS_MODEL)
        except (GeminiUnavailable, ReplayMiss) as e:
            if not history:
                raise
            result["repair_error"] = str(e)
            break
        code = reply.get("code", "")
        path = folder / f"attempt-{attempt + 1}.py"
        with path.open("x", encoding="utf-8") as f:
            f.write(code)
        try:
            traces = traceability(code, source)
        except SyntaxError as e:
            traces = {"status": "unverified", "problem": f"{e.msg} at Python line {e.lineno}"}
        accepted = check_code(mid, code, cases)
        # Fresh inputs are regenerated after each repair; none are reused as held-out evidence.
        fresh, new = None, []
        if accepted["tests_run"] > 0 and accepted["tests_passed"] == accepted["tests_run"] and not accepted.get("problem"):
            new = fresh_cases(mid, cases, n=24, seed=int(ident[:8], 16) + attempt)
            unseen = []
            for candidate in new:
                key = json.dumps(full_inputs(mid, candidate["files"]), sort_keys=True)
                if key not in used:
                    unseen.append(candidate)
                    used.add(key)
            new = unseen
            fresh = check_code(mid, code, new) if new else None
        verified = bool(traces["status"] == "verified" and fresh and fresh["tests_run"] > 0
                        and fresh["tests_passed"] == fresh["tests_run"] and not fresh.get("problem")
                        and not fresh.get("timed_out"))
        small = None
        if accepted["diffs"] or (fresh and fresh["diffs"]):
            small = smallest(mid, "generated", cases if accepted["diffs"] else new, budget=10,
                             evaluator=lambda rows: check_code(mid, code, rows))
        result = {"id": ident, "module": mid, "attempts": attempt + 1, "code": code,
                  "status": "verified" if verified else "unverified", "verified": verified,
                  "traceability": traces, "accepted": accepted, "fresh": fresh, "smallest": small,
                  "model": config.ANALYSIS_MODEL, "source_sha256": hashlib.sha256(source.encode()).hexdigest(), "note": NOTE}
        history.append({k: v for k, v in result.items() if k != "code"})
        if verified:
            break
        feedback = "\nRepair this candidate; return the complete corrected code:\n" + code + "\nEXECUTABLE FEEDBACK\n" + json.dumps(history[-1])
    result["history"] = history
    calls = db.query("SELECT model,tokens_in,tokens_out,cache_hit,retries,error FROM gemini_calls "
                     f"WHERE id > ? AND prompt_sha256 IN ({','.join('?' for _ in fingerprints)})", [first_call, *fingerprints])
    result["usage"] = {"calls": len(calls), "tokens_in": sum(c["tokens_in"] or 0 for c in calls),
                       "tokens_out": sum(c["tokens_out"] or 0 for c in calls),
                       "retries": sum(c["retries"] or 0 for c in calls),
                       "failed_calls": sum(c["error"] not in (None, "fallback_after_retries") for c in calls),
                       "cached_calls": sum(bool(c["cache_hit"]) for c in calls),
                       "seconds": round(time.perf_counter() - started, 3),
                       "cost_usd": round(sum((c["tokens_in"] or 0) * config.PRICES.get(c["model"], (0, 0))[0]
                                             + (c["tokens_out"] or 0) * config.PRICES.get(c["model"], (0, 0))[1]
                                             for c in calls) / 1e6, 6)}
    db.execute("INSERT INTO generated_translations (id,module,path,result) VALUES (?,?,?,?)",
               (ident, mid, str(path), db.dumps(result)))
    return result


def staged_code(mid: str, ident: str) -> str:
    rows = db.query("SELECT path,result FROM generated_translations WHERE id=? AND module=?", (ident, mid))
    if not rows:
        raise ValueError("No staged translation with that ID for this module.")
    result = json.loads(rows[0]["result"])
    digest = hashlib.sha256(programs.patched_source(mid).encode()).hexdigest()
    if result["source_sha256"] != digest:
        raise ValueError("The source has changed; generate a new translation.")
    return Path(rows[0]["path"]).read_text(encoding="utf-8")
