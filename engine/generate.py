"""Ask Gemini for test INPUTS aimed at given branch arms. Never for expected outputs."""
import hashlib
import json

from engine import config
from engine.analyze import numbered_source
from engine.gemini_client import call_json
from engine.ollama_client import pin_ids
from engine.online import FAILURES, failure_tests
from runner.codec import encode
from runner.copybook import layout
from runner import programs
from runner.genrun import parse_fault
from runner.mutate import source_of
from runner.paths import FAULT_KEYS, INPUT_KEYS, IO_FAULT, MISSING, SOURCE, sample_records
from runner.trace import ranges, statements


def _field_schema(f):
    if f.kind == "X":
        return {"type": "string", "description": f"PIC X({f.length})"}
    if f.decimals:
        return {"type": "number", "description": f"{'signed ' if f.kind == 'S9' else ''}"
                f"{f.length - f.decimals} digits, {f.decimals} decimals"}
    return {"type": "integer", "description": f"up to {f.length} digits"}


def file_schema(key: str, fields=None) -> dict:
    props = {f.name: _field_schema(f) for f in (fields or layout(key)) if not f.name.startswith("FILLER")}
    return {"type": "array", "items": {"type": "object", "properties": props}}


def schema_for(mid: str) -> dict:
    """The reply shape for one program: one array of records per input file, by copybook field names."""
    if mid == "CBACT04C":
        return SCHEMA
    p = programs.spec(mid)
    test = {"type": "object", "properties": {
        "target_arm": {"type": "string"}, "rationale": {"type": "string"},
        "inputs": {"type": "object", "properties": {k: file_schema(k, p.layout(k)) for k in p.inputs}}},
        "required": ["target_arm", "rationale", "inputs"]}
    return {"type": "object", "properties": {"tests": {"type": "array", "items": test}}, "required": ["tests"]}


SCHEMA = {
    "type": "object",
    "properties": {"tests": {"type": "array", "items": {
        "type": "object",
        "properties": {
            "target_arm": {"type": "string"},
            "rationale": {"type": "string"},
            "inputs": {"type": "object", "properties": {k: file_schema(k) for k in INPUT_KEYS},
                       "required": ["TCATBALF"]},
        },
        "required": ["target_arm", "rationale", "inputs"]}}},
    "required": ["tests"],
}

WORKED_EXAMPLE = {
    "target_arm": "B31.then",
    "rationale": "Account 1 belongs to group NOSUCHGRP, which has no DISCGRP row, so the DEFAULT rate is used",
    "inputs": {
        "TCATBALF": [{"TRANCAT-ACCT-ID": 1, "TRANCAT-TYPE-CD": "01", "TRANCAT-CD": 1, "TRAN-CAT-BAL": 1000.40}],
        "ACCTFILE": [{"ACCT-ID": 1, "ACCT-ACTIVE-STATUS": "Y", "ACCT-CURR-BAL": 250.00,
                      "ACCT-CREDIT-LIMIT": 5000.00, "ACCT-GROUP-ID": "NOSUCHGRP"}],
        "XREFFILE": [{"XREF-CARD-NUM": "4000000000000001", "XREF-CUST-ID": 1, "XREF-ACCT-ID": 1}],
        "DISCGRP": [{"DIS-ACCT-GROUP-ID": "DEFAULT", "DIS-TRAN-TYPE-CD": "01", "DIS-TRAN-CAT-CD": 1,
                     "DIS-INT-RATE": 15.00}],
    },
}


def arm_text(analysis: dict, arm_id: str) -> str:
    for b in analysis["branches"]:
        for a in b["arms"]:
            if a["id"] == arm_id:
                where = f"lines {a['start']}-{a['end']}" if a["start"] else "no statements (the other arm must NOT run)"
                return (f"{arm_id}: {b['kind']} at line {b['line']} `{b['condition']}`, arm {where}."
                        + (f" Rule: {a['rule']}" if a.get("rule") else ""))
    return arm_id


def way_to(analysis: dict, source: str, arm_id: str) -> str:
    """The decisions a run must pass on the way to an arm: those around it, and those around the PERFORM of its paragraph."""
    branch = next((b for b in analysis["branches"] for a in b["arms"] if a["id"] == arm_id), None)
    paras, line, out = analysis.get("paragraphs", []), branch and branch["line"], []
    for _ in range(3):
        if not line:
            break
        around = [(b, a) for b in analysis["branches"] for a in b["arms"] if a["start"] and b["line"] < line and a["start"] <= line <= a["end"]]
        out = [f"{a['id']} (line {b['line']} `{b['condition']}`)" for b, a in sorted(around, key=lambda x: x[0]["line"])] + out
        here = next((p["name"] for p in paras if p["start"] <= line <= p["end"]), None)
        callers = [s["start"] for s in statements(source) if s["verb"] == "PERFORM" and s["text"].upper().split()[1:2] == [here]] if here else []
        line = callers[0] if len(callers) == 1 else None  # performed from several places: no one way there
    return ", then ".join(dict.fromkeys(out))


def _targets(analysis: dict, source: str, target_arms: list[str]) -> str:
    return "\n".join(arm_text(analysis, a) + (f" To get there the run must take: {way}." if (way := way_to(analysis, source, a)) else "") for a in target_arms)


def _not_run(lines: list[int] | None) -> str:
    """The COBOL lines no test has run yet, as ranges: what this round is for."""
    return ", ".join(f"{a}" if a == b else f"{a}-{b}" for a, b in ranges(lines)[:40]) if lines else "not measured yet"


TRAPS = """Where a rewritten program goes wrong without anybody noticing. Beside reaching its arm, let each test also carry one of these:
- cents: amounts in S9(n)V99 fields (COMP-3 or not) whose CALCULATED result has a third decimal, once positive and once negative.
- size: the largest value a field can hold, and several that add up to more than the total field can hold.
- limits: a value exactly on the limit of a comparison, one unit below it and one unit above it.
- end of file: a file with a single record, and a last group whose key differs from the one before, so that work done after the last record shows.
- odd records: a zero amount, a blank text field, a key that exists in one file and not in the other.
In the rationale name the values you chose for this."""


def build_prompt(analysis: dict, target_arms: list[str], history: list[dict], missing: list[int] | None = None) -> str:
    discgrp = "\n".join(sample_records("DISCGRP"))
    hist = "\n".join(f"- {h['target_arm']}: {h['problem']}" for h in history[-20:]) or "none"
    return f"""You generate test INPUT data for the COBOL batch program CBACT04C (interest calculator).
The original program will be run on GnuCOBOL to produce the expected outputs, so do NOT predict outputs.

Each test is one small, self-consistent data set given as JSON field values (copybook field names):
- TCATBALF: transaction category balances (required). Key = TRANCAT-ACCT-ID + TRANCAT-TYPE-CD + TRANCAT-CD.
- ACCTFILE: one row per account used in TCATBALF (ACCT-ID matches TRANCAT-ACCT-ID). ACCT-GROUP-ID picks the rate group.
- XREFFILE: one card per account (XREF-ACCT-ID matches; XREF-CARD-NUM is 16 digits, unique).
  The shipped XREFFILE only covers accounts 1-50. If TCATBALF uses any other account, you MUST give XREFFILE
  with one row for every such account, or the program abends with ACCOUNT NOT FOUND / ERROR READING XREF FILE
  before any interest is computed. Leave an account out of XREFFILE only when the target arm is that error path.
  So use accounts 1 to 50, and types and categories from the DISCGRP list below, unless the target arm needs others.
- DISCGRP: interest rate per (DIS-ACCT-GROUP-ID, DIS-TRAN-TYPE-CD, DIS-TRAN-CAT-CD). Rate is annual percent.
A file you leave out is replaced by the shipped sample file. Account/group IDs must line up across files.
Missing keys make the program abend (that is allowed when the target arm is an error path).
Balances may be zero, positive or negative, with at most 2 decimals. Text fields must fit their PIC size.
Use boundary values, not only round numbers: include balances where balance * rate / 1200 has a third
decimal place (for example 1000.40 at 15%), so rounding and truncation behaviour is exercised.

{TRAPS}

Shipped DISCGRP (used if you omit DISCGRP; 10-char group, 2-char type, 4-digit category, rate S9(4)V99 overpunch):
{discgrp}

Target these branch arms, at least one test per arm (one target_arm and a one-line rationale per test).
If an arm can only be reached by an I/O failure that input data cannot cause, still try your best test.
{_targets(analysis, SOURCE.read_text(), target_arms)}

COBOL lines no test has run yet: {_not_run(missing)}

Earlier failed attempts (fix these):
{hist}

A complete worked example test:
{json.dumps(WORKED_EXAMPLE)}

NUMBERED SOURCE
{numbered_source(SOURCE.read_text())}
"""


def encode_inputs(inputs: dict, mid: str = "CBACT04C") -> dict[str, list[str]]:
    """Records per file, ready to run. A file can be MISSING, and IO_FAULT names one operation that fails."""
    files = _encode_files(inputs, mid)
    if inputs.get(IO_FAULT):
        parse_fault(mid, inputs[IO_FAULT])
        files[IO_FAULT] = inputs[IO_FAULT]
    return files


def _encode_files(inputs: dict, mid: str) -> dict[str, list[str]]:
    if mid != "CBACT04C":
        p, files = programs.spec(mid), {}
        for key in p.inputs + [f.key for f in p.files if f.is_output]:
            rows = inputs.get(key)
            if rows == MISSING and p.file(key):
                files[key] = MISSING
            elif isinstance(rows, list) and rows and key in p.inputs:
                files[key] = [encode(p.layout(key), row) for row in rows]
        return files
    files = {}
    for key in FAULT_KEYS:
        rows = inputs.get(key)
        if rows == MISSING:
            files[key] = MISSING
        elif rows and key in INPUT_KEYS:  # an empty or absent file means "use the sample"
            files[key] = [encode(layout(key), row) for row in rows]
    return files


def fault_tests(open_errors: dict[str, str]) -> list[dict]:
    """One test per file with that file missing: its OPEN fails and the program abends. No record
    contents can reach these arms, so the engine writes these tests itself; Gemini is not asked."""
    return [{"target_arm": arm, "inputs": {key: MISSING},
             "rationale": f"{key} is missing, so its OPEN fails and the program takes the open-error path and abends."}
            for key, arm in open_errors.items()]


def io_fault_tests(mid: str) -> list[dict]:
    """One candidate per file operation the program can do, with that operation failing on the shipped sample data.
    Status 30 is a permanent I/O error; 90 on the first OPEN reaches the code that prints 9x statuses. #2 and up
    fail only the second, third... statement of that kind, for programs that READ or WRITE a file in several places."""
    if programs.BATCH.get(mid) == "region":
        return failure_tests(mid)
    files = programs.spec(mid).files
    faults = [f"{files[0].key} OPEN 90"] if files else []
    for f in files:
        ops = [op for op, used in (("OPEN", True), ("READ", f.is_input), ("WRITE", f.is_output), ("REWRITE", "I-O" in f.modes),
                                   ("START", f.org == "INDEXED" and f.is_input), ("CLOSE", True)) if used]
        faults += [f"{f.key} {op} 30" for op in ops]
        faults += [f"{f.key} {op} 30 #{n}" for op in ops if op in ("READ", "WRITE") for n in range(2, 9)]
    out = []
    for fault in faults:
        key, op, status, *nth = fault.split()
        what = f"Statement {nth[0][1:]} doing a {op} on {key}" if nth else f"{op} on {key}"
        out.append({"inputs": {IO_FAULT: fault},
                    "rationale": f"{what} fails with file status {status}, so the program takes its I/O error path."})
    return out


REGION_INPUTS = {
    "SCREEN": "what the user does, one row per step: KEY is the key pressed (ENTER, CLEAR, PF1 to PF24), the other fields are what "
              "is typed; a field left out keeps what the program last showed. The first row only opens the screen",
    "COMMAREA": "one row, the COMMAREA the first screen starts from",
}


def _input_lines(mid: str, purpose: dict) -> list[str]:
    """One line per input: kind, record length, fields, key, and what happens when it is left out."""
    p = programs.spec(mid)
    lines = []
    for key in p.inputs:
        f = p.file(key)
        names = [x.name for x in p.layout(key) if not x.name.startswith("FILLER")]
        kind = (REGION_INPUTS[key] if key in REGION_INPUTS and not f else
                f"{f.org} opened {'/'.join(sorted(f.modes))}" if f and f.org in FAILURES else
                f"{f.org} file opened {'/'.join(sorted(f.modes))}" if f else
                "SYSIN card image (one line per record)" if key == "SYSIN" else "one CALL per record")
        rk = ""
        if f and f.key_span:
            k = [x.name for x in p.layout(key) if f.key_span[0] <= x.offset < sum(f.key_span)]
            rk = f" Record key: {' + '.join(k)} (unique)."
        sample = programs.sample_records(mid, key)
        lines.append(f"- {key}: {kind}, {p.reclen(key)}-byte records, fields {', '.join(names[:40])}.{rk}"
                     + (f" Purpose: {purpose[key]}." if purpose.get(key) else "")
                     + (f" If omitted, the shipped sample ({len(sample)} records) is used." if sample
                        else " If omitted, it is empty."))
    return lines


def build_mutation_prompt(mid: str, analysis: dict, survivors: dict[int, dict], history: list[str]) -> str:
    """Ask for inputs on which a changed line of the translation behaves differently from the original line."""
    source = source_of(mid).split("\n")
    numbered = "\n".join(f"{n:4d} {l}" for n, l in enumerate(source, 1))
    asked = "\n".join(f"- M{i}: line {m['line']}, {m['change']}: {source[m['line'] - 1].strip()}" for i, m in survivors.items())
    return f"""You generate test INPUT data for the COBOL batch program {mid}, to make its test suite notice mistakes.
The original program will be run on GnuCOBOL to produce the expected outputs, so do NOT predict outputs.

Below is a Python translation that matches the COBOL. Each listed change to one of its lines goes unnoticed by the
tests so far. For each change you can expose, give one small data set on which the changed line would produce a
different output: a value exactly on the boundary for a comparison, amounts whose CALCULATED result has a third
decimal for rounding, a full-length or non-numeric field for a width. A field itself holds only the decimals listed
below: a value with more is rejected. Skip changes that no input can expose.
In target_arm put the id of the change (for example M12), and in rationale one line saying which value exposes it.

Inputs:
{chr(10).join(_input_lines(mid, {f["key"]: f.get("purpose", "") for f in analysis.get("files", [])}))}
Keys and IDs must line up across files when the program looks them up. Text fields must fit their PIC size, numbers
their digits and decimals.

CHANGES NO TEST NOTICES
{asked}

Data sets that did not expose their change (try something different):
{chr(10).join(history[-12:]) or "none"}

PYTHON TRANSLATION
{numbered}

COBOL SOURCE
{numbered_source(programs.patched_source(mid))}
"""


def generate_for_mutants(analysis: dict, survivors: dict[int, dict], history: list[str], mid: str, on_event=None):
    """Like generate(), with changes to the translation as targets instead of branch arms."""
    schema = schema_for(mid)
    if config.LOCAL:
        schema = pin_ids(schema, "tests", "target_arm", [f"M{i}" for i in survivors])
        del schema["properties"]["tests"]["minItems"]  # it may skip those no input can expose
    return _ask(build_mutation_prompt(mid, analysis, survivors, history), schema, mid, on_event)


def build_prompt_for(mid: str, analysis: dict, target_arms: list[str], history: list[dict], missing: list[int] | None = None) -> str:
    """Any program: its files, layouts and keys come from its own SELECT and FD entries."""
    p = programs.spec(mid)
    purpose = {f["key"]: f.get("purpose", "") for f in analysis.get("files", [])}
    lines = _input_lines(mid, purpose)
    hist = "\n".join(f"- {h['target_arm']}: {h['problem']}" for h in history[-20:]) or "none"
    return f"""You generate test INPUT data for the COBOL {programs.kind(mid)} {mid}.
The original program will be run on GnuCOBOL to produce the expected outputs, so do NOT predict outputs.

Each test is one small, self-consistent data set given as JSON field values (copybook field names).
Inputs:
{chr(10).join(lines)}
Keys and IDs must line up across files (an account in one file must exist in the others when the
program looks it up), unless the target arm is the not-found path. Text fields must fit their PIC size,
numbers their digits and decimals. Use boundary values, not only round numbers.

{TRAPS}

Target these branch arms, at least one test per arm (one target_arm and a one-line rationale per test).
If an arm can only be reached by an I/O failure that input data cannot cause, still try your best test.
{_targets(analysis, programs.patched_source(mid), target_arms)}

COBOL lines no test has run yet: {_not_run(missing)}

Earlier failed attempts (fix these):
{hist}

NUMBERED SOURCE
{numbered_source(programs.patched_source(mid))}
"""


def generate(analysis: dict, target_arms: list[str], history: list[dict], on_event=None,
             mid: str = "CBACT04C", missing: list[int] | None = None) -> tuple[list[dict], list[dict], dict]:
    """missing: the lines no test has run yet. Returns (tests with encoded files, encode errors for history, provenance)."""
    target_arms = target_arms[: config.MAX_ARMS_PER_CALL]
    prompt = (build_prompt(analysis, target_arms, history, missing) if mid == "CBACT04C"
              else build_prompt_for(mid, analysis, target_arms, history, missing))
    schema = pin_ids(schema_for(mid), "tests", "target_arm", target_arms) if config.LOCAL else schema_for(mid)
    return _ask(prompt, schema, mid, on_event)


def _ask(prompt: str, schema: dict, mid: str, on_event) -> tuple[list[dict], list[dict], dict]:
    model = config.generation_model()  # OpenAI only ever stands in for this one call (LG_BACKEND=openai)
    reply = call_json("generate", prompt, schema, model, on_event)
    prov = {"model": model, "prompt_sha256": hashlib.sha256((model + prompt).encode()).hexdigest()}
    tests, errors = [], []
    for t in reply.get("tests", []):
        inputs = t.get("inputs") or {}
        try:
            files = encode_inputs(inputs, mid)
            if mid == "CBACT04C" and not files.get("TCATBALF"):
                raise ValueError("TCATBALF has no rows")
        except ValueError as e:
            errors.append({"target_arm": t.get("target_arm", "?"), "problem": f"invalid field value: {e}"})
            continue
        tests.append({"target_arm": t.get("target_arm", ""), "rationale": t.get("rationale", ""),
                      "inputs": inputs, "files": files})
    return tests, errors, prov
