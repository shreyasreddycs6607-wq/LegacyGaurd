"""Ask Gemini for test INPUTS aimed at given branch arms. Never for expected outputs."""
import hashlib
import json

from engine import config
from engine.analyze import numbered_source
from engine.gemini_client import call_json
from runner.codec import encode
from runner.copybook import layout
from runner.paths import FAULT_KEYS, INPUT_KEYS, MISSING, SOURCE, sample_records


def _field_schema(f):
    if f.kind == "X":
        return {"type": "string", "description": f"PIC X({f.length})"}
    if f.decimals:
        return {"type": "number", "description": f"{'signed ' if f.kind == 'S9' else ''}"
                f"{f.length - f.decimals} digits, {f.decimals} decimals"}
    return {"type": "integer", "description": f"up to {f.length} digits"}


def file_schema(key: str) -> dict:
    props = {f.name: _field_schema(f) for f in layout(key) if not f.name.startswith("FILLER")}
    return {"type": "array", "items": {"type": "object", "properties": props}}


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


def build_prompt(analysis: dict, target_arms: list[str], history: list[dict]) -> str:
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
- DISCGRP: interest rate per (DIS-ACCT-GROUP-ID, DIS-TRAN-TYPE-CD, DIS-TRAN-CAT-CD). Rate is annual percent.
A file you leave out is replaced by the shipped sample file. Account/group IDs must line up across files.
Missing keys make the program abend (that is allowed when the target arm is an error path).
Balances may be zero, positive or negative, with at most 2 decimals. Text fields must fit their PIC size.
Use boundary values, not only round numbers: include balances where balance * rate / 1200 has a third
decimal place (for example 1000.40 at 15%), so rounding and truncation behaviour is exercised.

Shipped DISCGRP (used if you omit DISCGRP; 10-char group, 2-char type, 4-digit category, rate S9(4)V99 overpunch):
{discgrp}

Target these branch arms, at least one test per arm (one target_arm and a one-line rationale per test).
If an arm can only be reached by an I/O failure that input data cannot cause, still try your best test.
{chr(10).join(arm_text(analysis, a) for a in target_arms)}

Earlier failed attempts (fix these):
{hist}

A complete worked example test:
{json.dumps(WORKED_EXAMPLE)}

NUMBERED SOURCE
{numbered_source(SOURCE.read_text())}
"""


def encode_inputs(inputs: dict) -> dict[str, list[str]]:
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


def generate(analysis: dict, target_arms: list[str], history: list[dict], on_event=None) -> tuple[list[dict], list[dict], dict]:
    """Returns (tests with encoded files, encode errors for history, provenance)."""
    target_arms = target_arms[: config.MAX_ARMS_PER_CALL]
    prompt = build_prompt(analysis, target_arms, history)
    reply = call_json("generate", prompt, SCHEMA, config.GENERATION_MODEL, on_event)
    prov = {"model": config.GENERATION_MODEL,
            "prompt_sha256": hashlib.sha256((config.GENERATION_MODEL + prompt).encode()).hexdigest()}
    tests, errors = [], []
    for t in reply.get("tests", []):
        inputs = t.get("inputs") or {}
        try:
            files = encode_inputs(inputs)
            if not files.get("TCATBALF"):
                raise ValueError("TCATBALF has no rows")
        except ValueError as e:
            errors.append({"target_arm": t.get("target_arm", "?"), "problem": f"invalid field value: {e}"})
            continue
        tests.append({"target_arm": t.get("target_arm", ""), "rationale": t.get("rationale", ""),
                      "inputs": inputs, "files": files})
    return tests, errors, prov
