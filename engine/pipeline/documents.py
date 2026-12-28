"""The traceability matrix and the seven documents, written from the stored results. No model writes any of it."""
import ast
import csv
import io
import json
import re
import zipfile

from engine.pipeline import convert, knowledge, program, rules as rulebook, store, testgen, validate
from engine.pipeline.store import Problem
from runner import trace

COLUMNS = ("source_file", "source_lines", "rule_id", "rule_version", "rule_title", "review_status", "reviewer", "target_file", "target_lines", "mapping", "conversion_version",
           "outcomes_tested", "tests", "executions", "result", "approval", "project_id", "source_revision")


# --- traceability -------------------------------------------------------------------------------------------------

def _span(a, b) -> str:
    return f"{a}" if a == b else f"{a}-{b}"


def _outcomes(analysis: dict, start: int, end: int, tests: list[dict]) -> str:
    """How many outcomes of the conditions in these lines some test took. An outcome without statements cannot be seen directly."""
    arms = [(b, x) for b in analysis["branches"] if start <= b["line"] <= end for x in b["arms"]]
    if not arms:
        return "no condition"
    hits = [set(t["lines_hit"]) for t in tests]
    took = lambda b, x: any(h & set(range(x["start"], x["end"] + 1)) if x["start"] else b["line"] in h and not any(h & set(range(o["start"], o["end"] + 1)) for o in b["arms"] if o["start"]) for h in hits)
    return f"{sum(bool(took(b, x)) for b, x in arms)} of {len(arms)}" if any(hits) else "not measured"


def _untraced(code: str) -> list[dict]:
    """Functions in the generated code that no TRACE comment leads back to the COBOL."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return []
    known = [a["python_lines"] for a in trace.anchors(code)]
    return [{"name": n.name, "start": n.lineno, "end": n.end_lineno} for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and not any(a <= n.end_lineno and n.lineno <= b for a, b in known)]


def matrix(project: dict) -> dict:
    """COBOL lines -> rule -> decision -> generated code -> tests -> result -> final decision. What is missing is named, never filled in."""
    pid, a, listed, c, now = project["project_id"], program.analyze(project), rulebook.listing(project), convert.current(project["project_id"]), validate.basis(project)
    p, last = validate.latest_parity(project, now), validate.decision(project, now)
    tests = p["tests"] if p and c and p["basis"]["conversion"] == c["version"] else []
    name = c["generated_files"][0]["file_name"] if c else ""
    mapped = convert.mappings(project, c["generated_files"][0]["content"], listed["rules"], name)[0] if c else []
    approval = f"{last['decision']} by {last['actor']}" + ("" if last["valid"] else ", no longer valid") if last else "none"
    rows = []

    def row(file, start, end, rule, about):
        m = next((m for m in mapped if rule and m["rule_id"] == rule["rule_id"]), None)
        if not rule and c:
            m = trace.mapped(trace.anchors(c["generated_files"][0]["content"]), start, end)
            m = m and {"start_line": m["python_lines"][0], "end_line": m["python_lines"][1]}
        good = sum(t["comparison_status"] == "passed" for t in about)
        rows.append({"project_id": pid, "source_revision": project["source_revision"], "source_file": file, "source_lines": _span(start, end), "start": start, "end": end,
                     "rule_id": rule and rule["rule_id"], "rule_version": rule and rule["version"], "rule_title": rule["title"] if rule else "No rule covers this condition",
                     "review_status": rule["review_status"] if rule else "no rule", "reviewer": rule and rule["reviewer_id"], "target_file": name if m else None,
                     "target_lines": _span(m["start_line"], m["end_line"]) if m else None, "mapping": "TRACE comment, checked against the parser" if m else "missing" if c else "not converted yet",
                     "conversion_version": c and c["version"], "outcomes_tested": _outcomes(a, start, end, tests), "tests": [t["test_id"] for t in about],
                     "executions": [i for t in about for i in (t["cobol_execution"]["execution_id"], t["python_execution"]["execution_id"]) if i],
                     "result": "not tested" if not about else f"{good} of {len(about)} match", "tone": "none" if not about else "pass" if good == len(about) else "fail", "approval": approval})
    for r in listed["rules"]:
        for s in r["source_refs"]:
            row(s["file_name"], s["start_line"], s["end_line"], r, [t for t in tests if r["rule_id"] in t["business_rule_ids"]])
    main, held = project["files"][0]["file_name"], [s for r in listed["rules"] if r["review_status"] != "rejected" for s in r["source_refs"]]
    for b in a["branches"]:
        if not any(s["file_name"] == main and s["start_line"] <= b["line"] <= s["end_line"] for s in held):
            row(main, b["line"], b["line"], None, [t for t in tests if b["line"] in t["lines_hit"]])
    ids = {r["rule_id"] for r in listed["rules"]}
    return {"rows": rows, "stale": (p["stale"] if p else []), "unmapped_code": _untraced(c["generated_files"][0]["content"]) if c else [], "origin": listed["origin"],
            "summary": {"rules": len(ids), "untested": sorted({r["rule_id"] for r in rows if r["rule_id"] and not r["tests"]}), "unapproved": sorted({r["rule_id"] for r in rows if r["rule_id"] and r["review_status"] != "approved"}),
                        "without_code": sorted({r["rule_id"] for r in rows if r["rule_id"] and not r["target_lines"]}), "conditions_without_rule": sum(not r["rule_id"] for r in rows),
                        "mapped_pct": round(100 * sum(bool(r["target_lines"]) for r in rows) / len(rows), 1) if rows else None}}


def _cell(v) -> str:
    v = ", ".join(v) if isinstance(v, list) else "" if v is None else str(v)
    return v


def as_csv(m: dict) -> str:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(COLUMNS)
    for r in m["rows"]:  # a cell that starts like a formula would run in a spreadsheet
        w.writerow([("'" + c if c[:1] in "=+-@" else c) for c in (_cell(r[k]) for k in COLUMNS)])
    return out.getvalue()


# --- Markdown -----------------------------------------------------------------------------------------------------

def _table(head: list[str], rows: list[list]) -> str:
    clean = lambda v: _cell(v).replace("|", "\\|").replace("\n", " ") or "-"
    return "\n".join(["| " + " | ".join(head) + " |", "|" + " --- |" * len(head), *("| " + " | ".join(map(clean, r)) + " |" for r in rows)]) if rows else "None."


def _bullets(items) -> str:
    return "\n".join(f"- {i}" for i in items) or "None."


def _pct(v) -> str:
    return "not available" if v is None else f"{v}%"


def flowchart(a: dict) -> str:
    """The paragraphs and their decisions as a Mermaid diagram, from the parser."""
    safe = lambda t: re.sub(r'["<>{}\[\]|]', lambda m: {'"': "'", "<": "&lt;", ">": "&gt;"}.get(m[0], " "), t)
    ids = {p["name"]: f"P{i}" for i, p in enumerate(a["paragraphs"])}
    out = ["flowchart TD", *(f'  {ids[p["name"]]}["{p["name"]}<br/>lines {p["start"]}-{p["end"]}"]' for p in a["paragraphs"])]
    for b in a["branches"]:
        if (owner := ids.get(program.paragraph(a, b["line"]))):
            out += [f'  {b["id"]}{{"{safe(b["condition"])}<br/>line {b["line"]}"}}', f"  {owner} -.-> {b['id']}"]
    return "\n".join(out + [f"  {ids[x]} --> {ids[y]}" for x, y in a["performs"]])


def _model(project: dict, a: dict) -> tuple[str, str]:
    try:
        m = knowledge.ask("business_model", project)
        if isinstance(m.get("mermaid"), str):
            return m["mermaid"], "From the knowledge service."
    except knowledge.Unavailable:
        pass
    return flowchart(a), "Drawn by the parser from PERFORM statements and conditions. It shows the program's structure, not a reviewed business process."


def write(project: dict) -> dict[str, str]:
    pid, a, listed = project["project_id"], program.analyze(project), rulebook.listing(project)
    rules, now, c, suite = listed["rules"], validate.basis(project), convert.current(pid), testgen.suite(pid)
    p, ready = validate.latest_parity(project, now), validate.readiness(project)
    last, m = ready["decision"], matrix(project)
    versions = f"Source {now['source_revision']}, code version {now['conversion'] or '-'}, test suite {now['suite'] or '-'}, comparison {p['version'] if p else '-'}"
    head = lambda title: f"# {title}: {a['program_id'] or project['name']}\n\n{versions}. Written {store.now()[:16].replace('T', ' ')} UTC by LegacyGuard from stored results.\n\n"
    who = {"demonstration rules": "These rules came with the demonstration program. They were written by hand, not extracted.", "written by an engineer": "Engineers wrote these rules in LegacyGuard.",
           "knowledge service": "The knowledge service extracted these rules.", "none": "No business rules were recorded. Nothing is assumed about the business."}[listed["origin"]]
    refs = lambda r: [f"{s['file_name']} {_span(s['start_line'], s['end_line'])}" for s in r["source_refs"]]
    domains = sorted({r["business_domain"] for r in rules if r["business_domain"]})
    docs = {}
    docs["business_logic.md"] = head("Business logic") + f"{who}\n\nBusiness domain: {', '.join(domains) or 'not recorded'}.\n\n" + "\n\n".join(
        f"## {r['rule_id']}: {r['title']}\n\n{r['description']}\n\n" + _table(["What", "Value"], [["When", r["condition"] or "always"], ["Then", r["action"]], ["Otherwise", r["else_action"]], ["Reads", r["inputs"]], ["Changes", r["outputs"]],
                                                                      ["Source", refs(r)], ["Review", r["review_status"] + (f" by {r['reviewer_id']} on {r['reviewed_at'][:10]}" if r["reviewer_id"] else "")], ["Rule version", r["version"]]]) for r in rules)
    mermaid, origin = _model(project, a)
    docs["business_process.md"] = head("Business process") + f"{origin}\n\n```mermaid\n{mermaid}\n```\n\n## Decisions\n\n" + _table(["Line", "Paragraph", "Condition", "Rules"], [
        [b["line"], program.paragraph(a, b["line"]), b["condition"], testgen.rule_ids(rules, [b["line"]])] for b in a["branches"]])
    docs["technical_documentation.md"] = head("Technical documentation") + f"{a['lines']} lines, {len(a['paragraphs'])} paragraphs, {len(a['branches'])} conditions.\n\n## Paragraphs\n\n" + _table(
        ["Paragraph", "Lines", "Performs"], [[x["name"], _span(x["start"], x["end"]), [y for q, y in a["performs"] if q == x["name"]]] for x in a["paragraphs"]]) + "\n\n## Files\n\n" + _table(
        ["File", "Organization", "Opened"], [[f["key"], f["org"], f["mode"]] for f in a["files"]]) + "\n\n## Depends on\n\n" + _table(["Kind", "Name"], [[d["kind"], d["name"]] for d in a["dependencies"]]) + "\n\n## Missing\n\n" + _bullets(
        a["unresolved"]) + "\n\n## Not supported here\n\n" + _bullets(a["unsupported"])
    reads = {f["name"] for f in program.accepted_fields(project["source"])}
    docs["data_dictionary.md"] = head("Data dictionary") + _table(["Field", "Level", "PIC", "Line", "Copybook", "Used by rules"], [
        [f["name"] + (" (typed in)" if f["name"] in reads else ""), f["level"], f["pic"], f["line"], f["copybook"], [r["rule_id"] for r in rules if f["name"] in r["inputs"] + r["outputs"]]] for f in a["fields"]])
    fixes = store.versions(pid, "fix")
    origins = {"generated": "Written by the model", "regenerated": "Corrected by the model", "engineer": "Written or changed by a person", "reference": "Bundled reference", "planted_bug": "Testing fixture with a planted mistake"}
    docs["migration_report.md"] = head("Migration report") + "## Versions of the code\n\n" + _table(["Version", "How", "State", "From source", "Corrects", "Instruction"], [
        [x["version"], origins[x["origin"]], x["state"], x["source_revision"], x["parent_version"], x["instructions"]] for x in reversed(convert.listing(pid))]) + "\n\n## Warnings about the current code\n\n" + _bullets(
        c["warnings"] if c else []) + "\n\n## Corrections that the tests confirm\n\n" + _table(["Fix", "Looked like", "Rules", "Correction", "Accepted by"], [[f["artifact_id"], f["category"], f["rule_ids"], f["correction"], f["approved_by"]] for f in fixes]) + (
        "\n\n## Risk\n\n" + ("```json\n" + json.dumps(ready["risk"], indent=1) + "\n```" if ready["risk"] else "Not assessed: the knowledge service is not connected.")) + "\n\n## Must be solved before approval\n\n" + _bullets(ready["blocking"]) + "\n\n## Open points\n\n" + _bullets(
        ready["open"]) + "\n\n## Known limits\n\n" + _bullets(ready["limits"]) + "\n\n## Final decision\n\n" + (f"{last['decision']} by {last['actor']} on {last['created_at'][:10]}. {'It still counts.' if last['valid'] else 'It no longer counts: ' + ' and '.join(last['changed']) + ' changed.'}\n\n{last['comment']}" if last else "None yet.")
    text = head("Parity report") + "Each test ran on the original program (GnuCOBOL) and on the generated Python, with the same input. The original decides the expected output; no model does.\n\n"
    if p:
        q = p["metrics"]
        text += ("**This comparison is out of date: " + " and ".join(p["stale"]) + " changed.**\n\n" if p["stale"] else "") + _table(["Measure", "Count", "Percent"], [
            ["Tests that match", f"{q['passed']} of {q['comparable']} comparable", _pct(q["parity_pct"])], ["Tests that ran on both", f"{q['executed']} of {q['total']}", _pct(q["execution_pct"])],
            ["Rules that a test reaches", f"{q['rules_tested']} of {q['rules']}", _pct(q["rule_pct"])], ["Stopped with an error", q["execution_errors"], ""], ["Could not run", q["unsupported"] + q["blocked"], ""], ["Not decided", q["inconclusive"], ""]])
        text += f"\n\nCompared: {p['policy_text']} What is printed to the error stream is shown and not compared.\n\n## Tests\n\n" + _table(["Test", "What it is for", "Kind", "Rules reached", "Result", "First difference"], [
            [t["test_id"], t["title"], t["category"], t["business_rule_ids"], t["comparison_status"], f"{t['differences'][0]['field'] or t['differences'][0]['where']}: {t['differences'][0]['expected'].strip()} / {t['differences'][0]['actual'].strip()}" if t["differences"] else ""] for t in p["tests"]])
        if any(t["comparison_status"] not in ("passed", "inconclusive") for t in p["tests"]) and p["basis"]["conversion"]:
            text += "\n\n## What did not match\n\nThe causes are suspicions until a corrected version passes.\n\n" + _table(["Test", "Looks like", "Suspected cause", "COBOL lines"], [
                [d["test_id"], d["category"], d["suspected_cause"], [str(e["line"]) for e in d["cobol_evidence"]]] for d in validate.failures(project, p["basis"]["conversion"])[2]])
        r = store.latest(pid, "regression")
        text += "\n\n## New inputs\n\n" + (f"{r['passed']} of {r['run']} inputs that no test holds gave the same result (code version {r['basis']['conversion']})." if r else "Not tried yet.") + f"\n\n{validate.NOTE}"
    else:
        text += "The two programs were not compared yet."
    docs["parity_report.md"] = text
    docs["traceability_matrix.md"] = head("Traceability matrix") + _table(["COBOL lines", "Rule", "Review", "Code lines", "Outcomes tested", "Tests", "Result", "Final decision"], [
        [f"{r['source_file']} {r['source_lines']}", f"{r['rule_id']} v{r['rule_version']}" if r["rule_id"] else r["rule_title"], r["review_status"] + (f" by {r['reviewer']}" if r["reviewer"] else ""), r["target_lines"] or r["mapping"], r["outcomes_tested"], r["tests"], r["result"], r["approval"]] for r in m["rows"]]) + (
        "\n\n## Code without a COBOL source\n\n" + _bullets(f"{x['name']}, lines {_span(x['start'], x['end'])}" for x in m["unmapped_code"])) + "\n\nA rule counts as reached when the run of the original executed one of its lines."
    return {k: v.rstrip() + "\n" for k, v in docs.items()}


# --- storing and downloading --------------------------------------------------------------------------------------

def _basis(project: dict) -> dict:
    now = validate.basis(project)
    p, d = validate.latest_parity(project, now), store.latest(project["project_id"], "approval")
    return {**now, "parity": p and p["version"], "approval": d and d["version"]}


def generate(project: dict, actor: str = "system", run: str | None = None) -> dict:
    base, old = _basis(project), store.latest(project["project_id"], "documentation")
    if old and old["basis"] == base:
        return {**old, "stale": []}
    d = store.add(project["project_id"], "documentation", {"basis": base, "files": write(project)})
    store.emit(project["project_id"], "DOCUMENTATION_GENERATED", "documentation", "documentation", d["version"], actor, run, files=list(d["files"]))
    return {**d, "stale": []}


def listing(project: dict) -> list[dict]:
    now = _basis(project)
    return [{**d, "stale": validate.changed(d["basis"], now)} for d in reversed(store.versions(project["project_id"], "documentation"))]


def get(project: dict, version: int | None = None) -> dict:
    d = next((d for d in listing(project) if version in (None, d["version"])), None)
    if not d:
        raise Problem("There are no documents yet. Generate them first.")
    return d


def package(project: dict) -> bytes:
    """Everything about the current version in one file."""
    pid, c, p, d = project["project_id"], convert.current(project["project_id"]), store.latest(project["project_id"], "parity"), get(project)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        note = f"The documents are out of date: {' and '.join(d['stale'])} changed. Generate them again.\n\n" if d["stale"] else ""
        z.writestr("README.txt", f"{project['name']}: modernization package from LegacyGuard\n\n{note}original/ the COBOL source\nconverted/ the Python program\ndocuments/ seven Markdown documents\n"
                   f"tests.json inputs with what both programs did\ntraceability.csv the matrix\naudit.json every event\n\n{validate.NOTE}\n")
        for f in project["files"]:
            z.writestr("original/" + re.sub(r"[^\w.-]", "_", f["file_name"]), f["content"])
        for f in c["generated_files"] if c else []:
            z.writestr("converted/" + f["file_name"], f["content"])
        for name, text in d["files"].items():
            z.writestr("documents/" + name, text)
        z.writestr("tests.json", json.dumps(p and {k: p[k] for k in ("basis", "policy", "metrics", "tests")}, indent=1))
        z.writestr("traceability.csv", as_csv(matrix(project)))
        z.writestr("audit.json", json.dumps(store.events(pid, limit=100_000), indent=1))
    return out.getvalue()
