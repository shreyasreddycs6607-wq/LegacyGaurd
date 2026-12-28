"""Strict, persisted source citations without changing the legacy Analysis shape."""
import hashlib
import json
from datetime import datetime, timezone
from dataclasses import asdict

from engine import config, db, modules
from engine.analyze import numbered_source
from engine.gemini_client import call_json
from runner import programs
from runner.branches import program_map

SCHEMA = {"type": "object", "properties": {
    "summary": {"type": "string"},
    "claims": {"type": "array", "items": {"type": "object", "properties": {
        "kind": {"type": "string", "enum": ["paragraph", "arm", "file", "business_rule"]},
        "target": {"type": "string"}, "explanation": {"type": "string"},
        "start_line": {"type": "integer"}, "end_line": {"type": "integer"}},
        "required": ["kind", "target", "explanation", "start_line", "end_line"]}}},
    "required": ["summary", "claims"]}


def public_module(mid: str) -> None:
    """Only bundled open-source sources may enter this workflow's model prompts."""
    if mid not in modules.BUNDLED or mid in programs.UPLOADED:
        raise ValueError("This workflow sends only bundled open-source CardDemo code to Gemini.")


def verify_claim(claim: dict, pm: dict, line_count: int) -> dict:
    targets = {p["name"]: p for p in pm["paragraphs"]}
    targets.update({a["id"]: a for b in pm["branches"] for a in b["arms"]})
    if claim.get("kind") == "paragraph":
        targets = {p["name"]: p for p in pm["paragraphs"]}
    elif claim.get("kind") == "arm":
        targets = {a["id"]: a for b in pm["branches"] for a in b["arms"]}
    elif claim.get("kind") == "file":
        targets = {f["key"]: f for f in pm["files"]}
    elif claim.get("kind") != "business_rule":
        targets = {}
    target = targets.get(claim.get("target"), {})
    start, end = claim.get("start_line"), claim.get("end_line")
    lo, hi = target.get("start"), target.get("end")
    valid = (type(start) is int and type(end) is int and 1 <= start <= end <= line_count
             and type(lo) is int and type(hi) is int)
    if valid:
        valid = lo <= start <= end <= hi if claim.get("kind") == "business_rule" else (start, end) == (lo, hi)
    return {**claim, "status": "verified" if valid else "unverified",
            "parser_range": {"start_line": lo, "end_line": hi},
            "note": "Citation checked against parser ranges; explanation is model-authored."}


def understand(mid: str) -> dict:
    public_module(mid)
    source = programs.patched_source(mid)
    pm = program_map(source)
    spec = programs.spec(mid)
    layouts = {f.key: [asdict(field) for field in spec.layout(f.key)] for f in spec.files}
    prompt = f"""Explain this COBOL module in plain English. Return a summary and claims for every
paragraph, file and branch arm, plus business rules. Each claim needs kind, target (parser name/key/id),
explanation, start_line and end_line. Copy exact parser ranges for paragraphs and arms.
Business rules must cite a range inside their target paragraph or arm. Do not invent missing file
ranges: use 0,0 when the parser provides none; those citations will be unverified.
Never propose expected outputs, coverage or pass/fail verdicts.
PARSER FACTS
{json.dumps(pm)}
COPYBOOK LAYOUTS
{json.dumps(layouts)}
NUMBERED SOURCE
{numbered_source(source)}"""
    reply = call_json("understand", prompt, SCHEMA, config.ANALYSIS_MODEL)
    fingerprint = hashlib.sha256((config.ANALYSIS_MODEL + prompt).encode()).hexdigest()
    calls = db.query("SELECT model,tokens_in,tokens_out,cache_hit,retries,ts FROM gemini_calls "
                     "WHERE prompt_sha256=? ORDER BY id DESC LIMIT 1", (fingerprint,))
    result = {"module": mid, "summary": reply.get("summary", ""), "structure": pm,
              "claims": [verify_claim(c, pm, len(source.splitlines())) for c in reply.get("claims", [])],
              "model": config.ANALYSIS_MODEL, "usage": calls[0] if calls else None,
              "created_at": datetime.now(timezone.utc).isoformat(),
              "source_sha256": hashlib.sha256(source.encode()).hexdigest()}
    db.execute("INSERT INTO understandings (module,result) VALUES (?,?)", (mid, db.dumps(result)))
    return result
