"""Routes of the modernization pipeline: /api/projects/... (docs/pipeline-contracts.md)."""
import re

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from engine import samples
from engine.cobol_module import recognise
from engine.guard import accounts, detect, lifecycle, policy
from engine.pipeline import anomaly, convert, diagnose, documents, execute, flow, knowledge, link, program, rules as rulebook, store, testgen, validate
from engine.pipeline.store import Problem
from runner import anylang, programs
from runner.paths import SAMPLES

router = APIRouter(prefix="/api/projects")
MAX_SOURCE = 600_000
BATCH = sorted(set(programs.BATCH) - set(programs.SUBROUTINE_OF))
OWN_CODE_OFF = "Running code that people bring is off on this server. The example and the unchanged CardDemo programs work. To use your own code, run LegacyGuard yourself with LG_OWN_CODE=1."


async def problem(_: Request, e: Problem):
    return JSONResponse(status_code=e.status, content={"error": e.code, "message": str(e)})


def _text(body: dict, key: str, most: int = 2000) -> str:
    v = body.get(key) or ""
    if not isinstance(v, str) or len(v) > most:
        raise Problem(f"{key} must be text of up to {most} characters.")
    return v


def _int(body: dict, key: str) -> int | None:
    v = body.get(key)
    if v is not None and (not isinstance(v, int) or isinstance(v, bool)):
        raise Problem(f"{key} must be a whole number.")
    return v


def _free(p: dict) -> dict:
    if flow.busy(p):
        raise Problem("The pipeline of this project is running. Wait until it stops, or cancel it.", 409)
    return p


def _files(body: dict) -> list[dict]:
    source, name, books = body.get("source"), body.get("file_name") or "PROGRAM.cbl", body.get("copybooks") or {}
    if not isinstance(source, str) or not source.strip() or "\0" in source or len(source) > MAX_SOURCE:
        raise Problem("Send the COBOL program as text, up to 600,000 characters.")
    if not isinstance(books, dict) or len(books) > 50 or not all(isinstance(k, str) and isinstance(v, str) and len(v) <= MAX_SOURCE for k, v in books.items()):
        raise Problem("copybooks must map up to 50 file names to their text.")
    if any(not isinstance(n, str) or not re.fullmatch(r"[\w .()-]{1,80}", n) for n in (name, *books)):
        raise Problem("A file name has letters, digits, spaces, points and dashes only.")
    return [{"file_name": name, "kind": "source", "content": source.replace("\r\n", "\n")}, *({"file_name": k, "kind": "copybook", "content": v.replace("\r\n", "\n")} for k, v in books.items())]


def _reads_typed_input(files: list[dict]) -> bool:
    """A program with copybooks that reads standard input, has no files and calls nothing. It runs like one without copybooks."""
    a = program.analyze({"source": files[0]["content"], "files": files})
    given = {f["file_name"].rsplit(".", 1)[0].upper() for f in files[1:]}
    copies = {d["name"] for d in a["dependencies"] if d["kind"] == "copybook"}
    return bool(copies) and copies <= given and len(copies) == len(a["dependencies"]) and not a["files"] and not a["unsupported"] and bool(a["program_id"]) \
        and not re.search(r"PROCEDURE\s+DIVISION\s+USING|^\s+SELECT\s", files[0]["content"], re.I | re.M) and bool(re.search(r"\bACCEPT\s", files[0]["content"], re.I))


def _know(files: list[dict]) -> tuple[str, str | None, bool]:
    """(kind, module, own): how this program can be run, and whether it is somebody's own code."""
    if _reads_typed_input(files):
        return "console", None, True
    w = recognise(files[0]["file_name"], files[0]["content"], {f["file_name"]: f["content"] for f in files[1:]})
    if w["language"] != "cobol":
        raise Problem("That is not a COBOL program: it has no IDENTIFICATION DIVISION with a PROGRAM-ID.")
    if w["check"] is None and not (w["kind"] or "").startswith(("online", "batch program (")):
        raise Problem(w["reason"] or "This program cannot be run here.", 400, "compile_error")
    return {"records": "records", "console": "console"}.get(w["check"], "unsupported"), w["module"], w["match"] != "same"


def same_as_bundled(text: str) -> bool:
    """Whether this is a CardDemo program, unchanged. Only compares; recognise() would also try to build an unknown one."""
    from engine.cobol_module import _which
    return _which(text)[1] == "same"


def _know_unrun(files: list[dict]) -> tuple[str, str | None, bool]:
    """As _know, on a server that may not run people's code: nothing is built or started to find out."""
    if same_as_bundled(files[0]["content"]):
        return _know(files)
    if not re.search(r"\bPROGRAM-ID\b", files[0]["content"], re.I) or not re.search(r"\bPROCEDURE\s+DIVISION\b", files[0]["content"], re.I):
        raise Problem("That is not a COBOL program: it has no PROGRAM-ID or no PROCEDURE DIVISION.")
    return "console", None, True


def _register(pid: str, files: list[dict], own: bool, public: bool, actor: str) -> None:
    """Whose project it is and how sensitive. Secrets that were found count more than the word of the person who uploads."""
    user, found = policy.SCOPE.get().get("user"), detect.classify({f["file_name"]: f["content"] for f in files})
    kind = "public" if not own or (public and found["classification"] == "unknown") else found["classification"]
    try:
        lifecycle.register(pid, user and user["workspace_id"], kind, found["findings"] if own else [], actor if own and kind == "public" else None)
    except Problem:
        store.db.execute("DELETE FROM pl_projects WHERE project_id=?", (pid,))
        raise


def _view(p: dict) -> dict:
    """A project with the state of everything that belongs to it."""
    pid, now = p["project_id"], validate.basis(p)
    a, c, s, e = program.analyze(p), convert.current(pid), testgen.suite(pid), validate.latest_parity(p, now)
    return {**{k: p[k] for k in ("project_id", "name", "kind", "module", "example", "created_at", "source_revision", "files")}, "analysis": a, "basis": now,
            "conversion": c and {k: c[k] for k in ("version", "origin", "label", "source_revision")} | {"stale": validate.changed({"source_revision": c["source_revision"], "rules": c["rules_key"]}, now)},
            "suite": s and {"version": s["version"], "tests": len(s["tests"]), "stale": validate.changed({"source_revision": s["source_revision"]}, now)},
            "parity": e and {"version": e["version"], "metrics": e["metrics"], "stale": e["stale"]}, "approval": validate.decision(p, now),
            "revisions": [{k: r[k] for k in ("source_revision", "created_at", "reason")} for r in reversed(store.versions(pid, "source"))], "busy": flow.busy(p)}


# --- projects -----------------------------------------------------------------------------------------------------

@router.get("")
def list_projects():
    user = policy.SCOPE.get().get("user")
    out, hidden = [], accounts.hidden_projects(user)
    for r in store.projects():
        if r["project_id"] in hidden:
            continue
        try:
            p = store.project(r["project_id"])
        except Problem:  # deleted a moment ago
            continue
        run, e = (flow.runs(p["project_id"]) or [None])[0], validate.latest_parity(p)
        out.append({**{k: p[k] for k in ("project_id", "name", "kind", "example", "created_at", "source_revision")}, "status": run and run["status"], "current_stage": run and run["current_stage"],
                    "metrics": e and not e["stale"] and e["metrics"] or None})
    return {"projects": out, "runtimes": execute.runtimes(), "own_code": anylang.own_code(), "accounts": accounts.on(), "signed_in": user and user["login"], "programs": [m for m in BATCH if not programs.classify_needs(programs.source_path(m).read_text(encoding="latin-1"))], "knowledge": {"connected": knowledge.connected(), "reason": "" if knowledge.connected() else knowledge.WHY_NOT}}


@router.post("")
def create_project(body: dict):
    """{example: "withdraw"}, {module: "CBACT04C"}, {sample: "banking/WITHDRAW"} or {source, file_name, copybooks}; name is optional."""
    actor, example, module = _text(body, "actor", 80) or "not given", body.get("example"), body.get("module")
    if example is not None:
        if example != "withdraw":
            raise Problem("The only example is withdraw.")
        files, kind, mid, own = [{"file_name": "WITHDRAW.cbl", "kind": "source", "content": (SAMPLES / "pipeline" / "WITHDRAW.cbl").read_text(encoding="utf8")}], "console", None, False
    elif sample := _text(body, "sample", 80):
        try:
            name, source, books = samples.program(sample)
        except KeyError:
            raise Problem("Choose a program of the sample companies that runs on its own.", 404, "not_found") from None
        files, kind, mid, own = _files({"source": source, "file_name": name, "copybooks": books}), "console", None, False
    else:
        if module is not None:
            if module not in BATCH:
                raise Problem("Choose a CardDemo batch program that runs on its own.")
            body = {**body, "source": programs.source_path(module).read_text(encoding="latin-1"), "file_name": f"{module}.cbl"}
        files = _files(body)
        user = policy.SCOPE.get().get("user")
        if user:  # a private project. It can be read, reviewed and documented here also where its code may not run
            accounts.need(user, accounts.WRITE)
            kind, mid, own = _know_unrun(files) if not anylang.own_code() else _know(files)
        elif not anylang.own_code() and module is None and not same_as_bundled(files[0]["content"]):
            raise Problem(OWN_CODE_OFF)
        elif accounts.on() and module is None and not same_as_bundled(files[0]["content"]):
            raise Problem("Sign in under Privacy to bring your own program. Then only your workspace sees it.", 401, "unauthorized")
        else:
            kind, mid, own = _know(files)
    pid = store.new_project(_text(body, "name", 100) or files[0]["file_name"].rsplit(".", 1)[0], kind, mid, example)
    if own or policy.SCOPE.get().get("user"):
        _register(pid, files, own, body.get("public") is True, actor)
    store.emit(pid, "PROJECT_CREATED", "project", pid, None, actor, kind=kind)
    store.add_source(pid, files, actor, own=own)
    return _view(store.project(pid))


@router.get("/{pid}")
def get_project(pid: str):
    return _view(store.project(pid))


@router.post("/{pid}/source")
def change_source(pid: str, body: dict):
    """A new version of the COBOL. Earlier ones stay; results made from them are shown as out of date."""
    p = _free(store.project(pid))
    files = _files({"file_name": p["files"][0]["file_name"], "copybooks": {f["file_name"]: f["content"] for f in p["files"][1:]}, **body})
    private = bool((accounts.owner(pid) or {}).get("workspace_id"))
    if files[0]["content"] not in {v["files"][0]["content"] for v in store.versions(pid, "source")} and not anylang.own_code() and not private:
        raise Problem(OWN_CODE_OFF)
    kind, mid, own = _know(files) if anylang.own_code() or not private else _know_unrun(files)
    _reclassify(pid, files, own)
    store.add_source(pid, files, _text(body, "actor", 80) or "not given", _text(body, "reason"), own)
    store.set_kind(pid, kind, mid)
    return _view(store.project(pid))


def _reclassify(pid: str, files: list[dict], own: bool) -> None:
    """A new version is looked at again. What it holds can make a project more sensitive, never less."""
    found = detect.classify({f["file_name"]: f["content"] for f in files})
    o = accounts.owner(pid)
    if not o:
        if own:
            lifecycle.register(pid, None, found["classification"], found["findings"])
        return
    more = max(o["classification"], found["classification"] if own else "public", key=detect.CLASSES.index)
    kind = more if more != "unknown" or o["classification"] != "public" else "public"  # nothing was found: the earlier decision stays
    store.db.execute("UPDATE gd_projects SET classification=?, findings=?, decided_by=CASE WHEN classification=? THEN decided_by END WHERE project_id=?",
                     (kind, store.db.dumps(found["findings"][:200] if own else []), kind, pid))


# --- pipeline -----------------------------------------------------------------------------------------------------

@router.post("/{pid}/pipeline/start")
def pipeline_start(pid: str, body: dict | None = None):
    body = body or {}
    return {"pipeline_run_id": flow.start(store.project(pid), body.get("from_stage"), _text(body, "actor", 80) or "not given")}


@router.get("/{pid}/pipeline/status")
def pipeline_status(pid: str):
    return flow.status(store.project(pid))


@router.post("/{pid}/pipeline/cancel")
def pipeline_cancel(pid: str):
    return {"cancelling": flow.cancel(store.project(pid))}


# --- rules --------------------------------------------------------------------------------------------------------

def _knowledge_project(p: dict) -> str | None:
    """Where the Knowledge screen shows these rules, when they are kept there."""
    return link.project_id(p) if knowledge.service() is link.SERVICE else None


@router.get("/{pid}/rules")
def list_rules(pid: str):
    return {**rulebook.listing(store.project(pid)), "editable": knowledge.takes_reviews(), "knowledge_project": _knowledge_project(store.project(pid))}


@router.post("/{pid}/rules")
def write_rule(pid: str, body: dict):
    p = _free(store.project(pid))
    return rulebook.add(p, body, rulebook.person(body.get("actor")))


@router.post("/{pid}/rules/{rule_id}/review")
def review_rule(pid: str, rule_id: str, body: dict):
    return rulebook.review(_free(store.project(pid)), rule_id, body.get("status"), body.get("actor"), _text(body, "comment"))


@router.get("/{pid}/context")
def conversion_context(pid: str):
    context, warnings = convert.approved_context(store.project(pid))
    return {"context": context, "warnings": warnings}


# --- conversion ---------------------------------------------------------------------------------------------------

@router.post("/{pid}/convert")
def convert_project(pid: str, body: dict | None = None):
    """Without a body the model writes a version. {bundled: "reference" | "planted_bug"} or {source} bring one."""
    body, p = body or {}, _free(store.project(pid))
    actor = _text(body, "actor", 80) or "not given"
    if body.get("target_language", "python") != "python":
        raise Problem("The pipeline checks Python. For the other languages use Convert code.")
    if body.get("bundled"):
        return convert.bundled(p, body["bundled"], actor)
    if "source" in body:
        return convert.provided(p, body["source"], actor, _int(body, "parent_version"), _text(body, "note"))
    return convert.generate(p, actor)


@router.get("/{pid}/conversions")
def conversions(pid: str):
    return {"conversions": convert.listing(store.project(pid)["project_id"])}


@router.get("/{pid}/conversions/{version}/changes")
def conversion_changes(pid: str, version: int, against: int | None = None):
    new = convert.get(pid, version)
    old = against or new["parent_version"]
    return {"version": version, "against": old, "diff": convert.changes(convert.get(pid, old), new) if old else ""}


@router.post("/{pid}/conversions/{version}/decision")
def conversion_decision(pid: str, version: int, body: dict):
    p = _free(store.project(pid))
    if not isinstance(body.get("accept"), bool):
        raise Problem("Send accept: true or false.")
    c = convert.decide(p, version, body["accept"], body.get("actor"), _text(body, "comment"))
    e = validate.latest_parity(p)
    if body["accept"] and e and not e["stale"]:
        validate.record_fix(p, c, e)
    validate.tell(p)
    return c


# --- tests --------------------------------------------------------------------------------------------------------

@router.get("/{pid}/tests")
def list_tests(pid: str):
    p = store.project(pid)
    s = testgen.suite(pid)
    return {"suite_version": s and s["version"], "tests": [{**t, "project_id": pid, "test_suite_version": s["version"]} for t in s["tests"]] if s else [],
            "stale": validate.changed({"source_revision": s["source_revision"]}, validate.basis(p)) if s else [], "versions": [{k: v[k] for k in ("version", "why", "created_at")} | {"tests": len(v["tests"])} for v in reversed(store.versions(pid, "suite"))]}


@router.post("/{pid}/tests/generate")
def generate_tests(pid: str, body: dict | None = None):
    p, use_model = _free(store.project(pid)), bool((body or {}).get("use_model"))
    execute.must_run(p)
    rules, a = rulebook.listing(p)["rules"], program.analyze(p)
    if p["kind"] == "unsupported":
        raise Problem("This program cannot run here, so tests for it would show nothing.")
    if p["kind"] == "records":
        with execute.open_original(p) as old:
            found = testgen.generate(p, a, rules, old)
    else:
        found = testgen.generate(p, a, rules, use_model=use_model)
    testgen.refresh(pid, found, _text(body or {}, "actor", 80) or "not given")
    return list_tests(pid)


@router.post("/{pid}/tests")
def write_test(pid: str, body: dict):
    """Add a test, or change one ({test_id}). expected_output is what the engineer expects; the original still decides."""
    p, actor = _free(store.project(pid)), rulebook.person(body.get("actor"))
    s = testgen.suite(pid) or {"tests": []}
    old = next((t for t in s["tests"] if t["test_id"] == body.get("test_id")), None)
    if body.get("test_id") and not old:
        raise Problem(f"There is no test {str(body['test_id'])[:20]}.", 404, "not_found")
    files = {f.get("name"): f.get("content") for f in body.get("input_files", []) if isinstance(f, dict)} if "input_files" in body else {f["name"]: f["content"] for f in (old or {}).get("input_files", [])}
    t = testgen.translate.clean_test({"why": body.get("title") or (old or {}).get("title"), "stdin": body.get("stdin", (old or {}).get("stdin", "")), "files": files})
    expected = body.get("expected_output", (old or {}).get("expected_output"))
    if t is None or (expected is not None and (not isinstance(expected, str) or len(expected) > 100_000)):
        raise Problem("A test needs stdin as text, and input_files with plain names and text.")
    status = body.get("review_status", "approved")
    if status not in ("pending", "approved", "rejected", "needs_clarification"):
        raise Problem("review_status is pending, approved, rejected or needs_clarification.")
    changed = not old or (t["stdin"], t["files"]) != (old["stdin"], {f["name"]: f["content"] for f in old["input_files"]})
    known = {r["rule_id"] for r in rulebook.listing(p)["rules"]}
    new = {"title": t["why"], "category": _text(body, "category", 40) or (old or {}).get("category", "engineer"), "business_rule_ids": [r for r in body.get("business_rule_ids", (old or {}).get("business_rule_ids", [])) if r in known],
           "input_data": {} if changed else old["input_data"], "stdin": t["stdin"], "input_files": [{"name": n, "content": c} for n, c in t["files"].items()], "expected_output": expected or None,
           "expected_output_source": "engineer" if expected else None, "created_by": "engineer" if changed else old["created_by"], "review_status": status}
    if not old and any(testgen._same(x) == testgen._same(new) for x in s["tests"]):
        raise Problem("A test with this input is there already.")
    testgen.save(pid, [{**new, "test_id": x["test_id"]} if x is old else x for x in s["tests"]] + ([] if old else [new]), actor, f"{'Changed' if old else 'Added'} by {actor}")
    return list_tests(pid)


# --- execution and comparison -------------------------------------------------------------------------------------

@router.get("/{pid}/executions")
def executions(pid: str):
    store.project(pid)
    return {"executions": [{k: e.get(k) for k in ("runtime", "version", "created_at", "status", "error", "diagnostics", "source_revision", "conversion_version", "test_suite_version")} | {"tests": len(e["results"])}
                           for e in reversed(store.versions(pid, "execution"))][:50], "runtimes": execute.runtimes()}


@router.post("/{pid}/execute/cobol")
def execute_cobol(pid: str, body: dict | None = None):
    p = _free(store.project(pid))
    return validate.original(p, validate.tests_for(p), _text(body or {}, "actor", 80) or "not given", again=True)


@router.post("/{pid}/execute/python")
def execute_python(pid: str, body: dict | None = None):
    p, body = _free(store.project(pid)), body or {}
    return validate.translated(p, convert.get(pid, _int(body, "conversion_version")), validate.tests_for(p), _text(body, "actor", 80) or "not given", again=True)


@router.post("/{pid}/parity/run")
def parity_run(pid: str, body: dict | None = None):
    """{conversion_version, policy: name or {name, options}, again}"""
    body, p = body or {}, _free(store.project(pid))
    return validate.parity(p, _int(body, "conversion_version"), body.get("policy"), _text(body, "actor", 80) or "not given", again=bool(body.get("again")))


@router.get("/{pid}/parity/results")
def parity_results(pid: str, version: int | None = None):
    """The newest comparison of the code that counts, or comparison `version`."""
    p, all_ = store.project(pid), store.versions(pid, "parity")
    one = next((x for x in all_ if x["version"] == version), None) if version else validate.latest_parity(p)
    if version and not one:
        raise Problem(f"There is no comparison {version}.", 404, "not_found")
    return {"result": one and {**one, "stale": validate.changed(one["basis"], validate.basis(p))}, "policies": execute.POLICIES if p["kind"] != "records" else {"records": execute.POLICIES["records"]},
            "normalize": list(execute.NORMALIZE), "history": [{"version": x["version"], "created_at": x["created_at"], "conversion": x["basis"]["conversion"], "suite": x["basis"]["suite"], "policy": x["policy"]["name"], "metrics": x["metrics"]} for x in reversed(all_)][:50],
            "regression": store.latest(pid, "regression")}


@router.post("/{pid}/regression")
def regression(pid: str, body: dict | None = None):
    return validate.regression(_free(store.project(pid)), _text(body or {}, "actor", 80) or "not given")


@router.get("/{pid}/anomalies")
def anomalies(pid: str):
    store.project(pid)
    return anomaly.check(pid)


@router.post("/{pid}/diagnose")
def diagnose_failures(pid: str, body: dict | None = None):
    """Simple checks for every failed test; with {test_id, use_model: true} also a model's explanation of that one."""
    body, p = body or {}, store.project(pid)
    c, e, found = validate.failures(p, _int(body, "conversion_version"), [body["test_id"]] if body.get("test_id") else None)
    if body.get("use_model") and body.get("test_id") and found:
        found = [diagnose.explain(p, c, found[0])]
    return {"conversion_version": c["version"], "parity_version": e["version"], "stale": validate.changed(e["basis"], validate.basis(p, conversion=c)), "failures": found, "fixes": list(reversed(store.versions(pid, "fix")))}


@router.post("/{pid}/regenerate")
def regenerate(pid: str, body: dict | None = None):
    """A corrected version as a proposal: {conversion_version, instructions, test_ids}."""
    body, only = body or {}, (body or {}).get("test_ids")
    if only is not None and (not isinstance(only, list) or not all(isinstance(i, str) for i in only)):
        raise Problem("test_ids must be a list of test ids.")
    return validate.regenerate(_free(store.project(pid)), _int(body, "conversion_version"), _text(body, "instructions"), _text(body, "actor", 80) or "not given", only)


# --- evidence -----------------------------------------------------------------------------------------------------

def _download(text, media: str, name: str) -> Response:
    return Response(text, media_type=media, headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/{pid}/traceability")
def traceability(pid: str, format: str = "json"):
    p = store.project(pid)
    if format == "csv":
        return _download(documents.as_csv(documents.matrix(p)), "text/csv; charset=utf-8", "traceability.csv")
    if format == "md":
        return _download(documents.write(p)["traceability_matrix.md"], "text/markdown; charset=utf-8", "traceability_matrix.md")
    return documents.matrix(p)


@router.get("/{pid}/audit")
def audit(pid: str, event_type: str = "", actor: str = "", artifact_type: str = "", limit: int = 500):
    store.project(pid)
    return {"events": store.events(pid, event_type, actor, artifact_type, max(1, min(limit, 2000))), "types": sorted({e["event_type"] for e in store.events(pid, limit=100_000)})}


@router.get("/{pid}/approval")
def approval_state(pid: str):
    return {**validate.readiness(store.project(pid)), "history": list(reversed(store.versions(pid, "approval")))}


@router.post("/{pid}/approval")
def approve(pid: str, body: dict):
    p = _free(store.project(pid))
    validate.decide(p, body.get("decision"), body.get("actor"), _text(body, "comment"), body.get("acknowledge") is True)
    return approval_state(pid)


@router.get("/{pid}/documentation")
def documentation(pid: str, version: int | None = None):
    p = store.project(pid)
    all_ = documents.listing(p)
    d = next((d for d in all_ if version in (None, d["version"])), None)
    return {"document": d, "versions": [{k: x[k] for k in ("version", "created_at", "stale")} for x in all_]}


@router.post("/{pid}/documentation/generate")
def make_documentation(pid: str, body: dict | None = None):
    documents.generate(_free(store.project(pid)), _text(body or {}, "actor", 80) or "not given")
    return documentation(pid)


@router.get("/{pid}/documentation/download")
def download_document(pid: str, file: str, version: int | None = None):
    d = documents.get(store.project(pid), version)
    if file not in d["files"]:
        raise Problem(f"Choose one of: {', '.join(d['files'])}.", 404, "not_found")
    return _download(d["files"][file], "text/markdown; charset=utf-8", file)


@router.get("/{pid}/export")
def export(pid: str):
    p = store.project(pid)
    return _download(documents.package(p), "application/zip", f"legacyguard-{re.sub(r'[^A-Za-z0-9-]+', '-', p['name'])[:40]}.zip")
