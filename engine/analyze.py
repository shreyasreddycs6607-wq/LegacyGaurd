"""Analysis: structure from the parser, plain-English explanations from Gemini."""
import json
from pathlib import Path

from engine import config
from engine.gemini_client import GeminiUnavailable, ReplayMiss, call_json
from engine.ollama_client import pin_ids
from runner.branches import program_map
from runner import programs
from runner.paths import SOURCE

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "analysis.json"  # CBACT04C; other programs get data/analysis-<id>.json


def out_path(mid: str = "CBACT04C") -> Path:
    return OUT if mid == "CBACT04C" else OUT.with_name(f"analysis-{mid}.json")

SCHEMA = {
    "type": "object",
    "properties": {
        "paragraphs": {"type": "array", "items": {"type": "object", "properties": {
            "name": {"type": "string"}, "start": {"type": "integer"}, "purpose": {"type": "string"}},
            "required": ["name", "start", "purpose"]}},
        "arms": {"type": "array", "items": {"type": "object", "properties": {
            "id": {"type": "string"}, "start": {"type": "integer"}, "rule": {"type": "string"}},
            "required": ["id", "rule"]}},
        "files": {"type": "array", "items": {"type": "object", "properties": {
            "key": {"type": "string"}, "purpose": {"type": "string"}}, "required": ["key", "purpose"]}},
    },
    "required": ["paragraphs", "arms", "files"],
}


def numbered_source(text: str) -> str:
    return "\n".join(f"{n:4d} {l.rstrip()[6:72]}" for n, l in enumerate(text.splitlines(), 1))


def build_prompt(text: str, pm: dict, mid: str = "CBACT04C") -> str:
    branch_list = "\n".join(
        f"{b['id']} {b['kind']} at line {b['line']}: {b['condition']}\n" +
        "\n".join(f"   arm {a['id']}: lines {a['start']}-{a['end']}" if a["start"]
                  else f"   arm {a['id']}: no statements of its own" for a in b["arms"])
        for b in pm["branches"])
    paras = "\n".join(f"{p['name']} (starts line {p['start']})" for p in pm["paragraphs"])
    return f"""You are helping a modernization engineer understand the legacy COBOL {programs.kind(mid)} {mid}.
The line numbers, paragraphs and branches below come from a deterministic parser and are correct.

Return JSON with:
- paragraphs: for every paragraph, its name, its start line (copy it), and a one-line purpose.
- arms: for every branch arm, its id, the first line of the arm (copy it; use 0 if the arm has
  no statements), and a plain-English business rule saying when this arm runs and what it does.
  Write rules for a business reader (e.g. "If the account's group has no interest rate, use
  the DEFAULT group's rate").
- files: for each file key ({", ".join(f["key"] for f in pm["files"]) or "none"}), its purpose.

PARAGRAPHS
{paras}

BRANCHES AND ARMS
{branch_list}

NUMBERED SOURCE (line number, then columns 7-72)
{numbered_source(text)}
"""


def analyze(source: str | None = None, on_event=None, mid: str = "CBACT04C") -> dict:
    if source is None:
        source = SOURCE.read_text() if mid == "CBACT04C" else programs.patched_source(mid)
    text = source
    pm = program_map(text)
    gemini_error = None
    ids = [a["id"] for b in pm["branches"] for a in b["arms"]]
    schema = pin_ids(SCHEMA, "arms", "id", ids) if config.LOCAL and ids else SCHEMA
    try:
        g = call_json("analyze", build_prompt(text, pm, mid), schema, config.ANALYSIS_MODEL, on_event)
    except (GeminiUnavailable, ReplayMiss) as e:
        g, gemini_error = {"paragraphs": [], "arms": [], "files": []}, str(e)

    gp = {p.get("name", "").upper(): p for p in g.get("paragraphs", [])}
    ga = {a.get("id"): a for a in g.get("arms", [])}
    gf = {f.get("key", "").upper(): f for f in g.get("files", [])}

    paragraphs = []
    for p in pm["paragraphs"]:
        claim = gp.get(p["name"])
        paragraphs.append({**p, "purpose": (claim or {}).get("purpose", ""),
                           "verified": (claim or {}).get("start") in (None, p["start"])})
    branches = []
    for b in pm["branches"]:
        arms = []
        for a in b["arms"]:
            claim = ga.get(a["id"])
            claimed = (claim or {}).get("start")
            # Only a line number Gemini actually gave, and got wrong, is Unverified. A missing one is no claim.
            ok = claimed in (None, a["start"]) or (a["start"] is None and claimed == 0)
            arms.append({**a, "rule": (claim or {}).get("rule", ""), "verified": ok})
        branches.append({**b, "arms": arms})
    files = [{**f, **_file_facts(mid, f["key"]), "purpose": gf.get(f["key"], {}).get("purpose", "")}
             for f in pm["files"]]

    analysis = {"module": mid, "paragraphs": paragraphs, "branches": branches,
                "files": files, "model": config.ANALYSIS_MODEL, "gemini_error": gemini_error}
    out = out_path(mid)
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(analysis, indent=2))
    return analysis


def _file_facts(mid: str, key: str) -> dict:
    """Copybook and record length from the program's own FD (CBACT04C's come from runner/paths)."""
    if mid == "CBACT04C" or not programs.is_batch(mid):
        return {}
    f = programs.spec(mid).file(key)
    return {"copybook": f.copybook, "record_length": f.reclen} if f else {}


def load(mid: str = "CBACT04C") -> dict:
    out = out_path(mid)
    if out.exists():
        return json.loads(out.read_text())
    return analyze(mid=mid)


if __name__ == "__main__":
    a = analyze()
    print(a["gemini_error"] or "ok")
    for b in a["branches"]:
        for arm in b["arms"]:
            print(arm["id"], "OK " if arm["verified"] else "UNVERIFIED", arm["rule"])
