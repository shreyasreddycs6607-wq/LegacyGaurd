"""The 24 stages from the uploaded program to a decided modernization, kept in the database.

A stage uses what is already there and still counts, so starting again after a stop, a restart or a decision goes on
from where it was. A stage that cannot be done says why; it is never shown as done.
"""
import json
import logging
import threading
import uuid

from engine import db
from engine.guard import lifecycle, policy
from engine.gemini_client import GeminiUnavailable, ReplayMiss
from engine.pipeline import convert, documents, execute, knowledge, program, rules as rulebook, store, testgen, validate
from engine.pipeline.store import Problem

STAGES = [  # id, title, who provides it, what its result depends on
    ("created", "Project created", "LegacyGuard", ()), ("uploaded", "COBOL uploaded", "LegacyGuard", ("source_revision",)),
    ("analysis", "Static analysis", "LegacyGuard parser", ("source_revision",)), ("dependencies", "Dependencies resolved", "LegacyGuard parser", ("source_revision",)),
    ("indexing", "Knowledge indexed", "Knowledge service", ("source_revision",)), ("risk", "Domain and risk assessed", "Knowledge service", ("source_revision",)),
    ("rules", "Business rules extracted", "Knowledge service", ("source_revision",)), ("model", "Business model generated", "Knowledge service", ("source_revision",)),
    ("review", "Mainframe engineer review", "Engineer", ("source_revision", "rules")), ("context", "Approved context prepared", "LegacyGuard", ("source_revision", "rules")),
    ("conversion", "Code conversion", "AI model", ("source_revision", "rules", "conversion")), ("tests", "Test generation", "LegacyGuard", ("source_revision", "suite")),
    ("compile", "COBOL compilation", "GnuCOBOL", ("source_revision",)), ("cobol", "COBOL execution", "GnuCOBOL", ("source_revision", "suite")),
    ("python", "Python execution", "Python", ("source_revision", "conversion", "suite")), ("parity", "Behavioral parity comparison", "LegacyGuard", ("source_revision", "conversion", "suite")),
    ("diagnosis", "Failure diagnosis", "LegacyGuard", ("source_revision", "conversion", "suite")), ("correction", "Engineer-guided correction", "Engineer", ("source_revision", "conversion", "suite")),
    ("regeneration", "Code regeneration", "AI model", ("source_revision", "conversion")), ("regression", "Regression testing", "LegacyGuard", ("source_revision", "conversion", "suite")),
    ("approval", "Final engineer approval", "Engineer", ("source_revision", "rules", "conversion", "suite")), ("documents", "Documentation generation", "LegacyGuard", ("source_revision", "rules", "conversion", "suite")),
    ("knowledge", "Knowledge repository update", "Knowledge service", ("source_revision", "conversion")), ("done", "Modernization completed", "LegacyGuard", ("source_revision", "rules", "conversion", "suite"))]
IDS = [s[0] for s in STAGES]
STOPS = ("failed", "blocked", "requires_review")
_LIVE: dict[str, dict] = {}      # runs this server works on now
_CANCEL: set[str] = set()
_ONE = threading.Lock()          # one pipeline at a time: a run compiles and starts dozens of programs


class Stage:
    """Raised by a step to end in another status than completed."""

    def __init__(self, status: str, detail: str, go_on: bool = False):
        self.status, self.detail, self.go_on = status, detail, go_on


def _service(method, *args):
    try:
        return knowledge.ask(method, *args), None
    except knowledge.Unavailable as e:
        return None, Stage("skipped", str(e), True)


# --- the steps; each returns a sentence, or a Stage ---------------------------------------------------------------

def _created(p, run, log):
    return p["name"]


def _uploaded(p, run, log):
    return f"{', '.join(f['file_name'] for f in p['files'])} ({p['source_revision']})"


def _analysis(p, run, log):
    a = program.analyze(p)
    if not any(e["event_type"] == "ANALYSIS_COMPLETED" and e["artifact_id"] == p["source_revision"] for e in store.events(p["project_id"], "ANALYSIS_COMPLETED")):
        store.emit(p["project_id"], "ANALYSIS_COMPLETED", "analysis", p["source_revision"], None, "system", run, paragraphs=len(a["paragraphs"]), conditions=len(a["branches"]))
    return f"{len(a['paragraphs'])} paragraphs, {len(a['branches'])} conditions, {len(a['fields'])} fields." + (" " + " ".join(a["warnings"]) if a["warnings"] else "")


def _dependencies(p, run, log):
    a = program.analyze(p)
    if a["unsupported"]:
        return Stage("blocked", f"The program uses {', '.join(a['unsupported'])}. GnuCOBOL cannot run that, so a conversion could not be checked.")
    if a["unresolved"]:
        return Stage("blocked", f"Missing: {', '.join(a['unresolved'])}. Add the files in a new version of the source.")
    return f"{len(a['dependencies'])} copybooks and called programs, all found." if a["dependencies"] else "Depends on nothing else."


def _indexing(p, run, log):
    got, off = _service("index", p)
    if off:
        return off
    store.emit(p["project_id"], "KNOWLEDGE_INDEXED", "source", p["source_revision"], None, "knowledge service", run)
    return f"{got.get('indexed', 'All')} pieces indexed."


def _risk(p, run, log):
    got, off = _service("assess", p)
    if off:
        return off
    r, top = got.get("risk_assessment") or {}, sorted(((got.get("risk_assessment") or {}).get("factors") or {}).items(), key=lambda f: -f[1])[:3]
    return f"Domain: {(got.get('domain') or {}).get('label', 'not known')}. Risk: {r.get('level', 'not known')}" + (f", {r['score']} of 100 points by {r.get('method', 'their method')}" if "score" in r else "") + (f", most from {', '.join(k.replace('_', ' ') for k, _ in top)}." if top else ".")


def _rules(p, run, log):
    have = rulebook.listing(p)
    if knowledge.connected() and not have["rules"]:
        got, off = _service("extract_rules", p)
        if off:
            return off
        store.emit(p["project_id"], "RULE_EXTRACTED", "business_rule", p["source_revision"], None, "knowledge service", run, rules=len(got))
        have = rulebook.listing(p)
    if not have["rules"] and p["example"] == "withdraw" and not knowledge.connected():
        rulebook.add_fixture(p, run)
        have = rulebook.listing(p)
    if not have["rules"]:
        return Stage("skipped", " ".join([*have["warnings"], "No rules were found."][:1]) + " Engineers can write rules by hand under Rules.", True)
    return f"{len(have['rules'])} rules, {have['origin']}." + (" They came with the example; they were not extracted by AI." if have["origin"] == "demonstration rules" else "")


def _model(p, run, log):
    got, off = _service("business_model", p)
    if off:
        off.detail += " The documents show a diagram drawn by the parser instead."
    return off or got.get("summary") or "The business model is ready."


def _review(p, run, log):
    rules = rulebook.listing(p)["rules"]
    if not rules:
        return Stage("skipped", "There are no rules to review. The conversion uses the source only.", True)
    left = [r["rule_id"] for r in rules if r["review_status"] in ("pending", "needs_clarification")]
    if left:
        return Stage("requires_review", f"An engineer has to decide on {', '.join(left)}.")
    return f"{sum(r['review_status'] == 'approved' for r in rules)} of {len(rules)} rules approved."


def _context(p, run, log):
    c, warnings = convert.approved_context(p)
    return f"{len(c['approved_rules'])} approved rules, {len(c['engineer_corrections'])} earlier corrections."


def _conversion(p, run, log):
    c, now = convert.current(p["project_id"]), validate.basis(p)
    if not c or c["source_revision"] != now["source_revision"] or c["rules_key"] != now["rules"]:
        c = convert.generate(p, "system", run, log)
    return f"Version {c['version']}, {c['origin'].replace('_', ' ')}. {c['label']}".strip()


def _tests(p, run, log):
    s, rules = testgen.suite(p["project_id"]), rulebook.listing(p)["rules"]
    if s and s["source_revision"] == p["source_revision"] and s["tests"]:
        return f"Suite {s['version']}: {len(s['tests'])} tests."
    if p["kind"] == "records":
        with execute.open_original(p) as old:
            found = testgen.generate(p, program.analyze(p), rules, old, log=log)
    else:
        found = testgen.generate(p, program.analyze(p), rules, log=log)
        if not [t for t in found if t["stdin"] or t["input_files"]]:  # it reads in a way the parser does not follow
            found = testgen.generate(p, program.analyze(p), rules, use_model=True, log=log)
    s = testgen.refresh(p["project_id"], found, "system", run)
    return f"Suite {s['version']}: {len(s['tests'])} tests."


def _compile(p, run, log):
    r = execute.compile_original(p)
    if r["status"] != "completed":
        return Stage("blocked" if r["status"] in ("unsupported", "blocked") else "failed", r["error"][:1500])
    return f"Compiled by {execute.runtimes()['cobol']['version']}."


def _side(e):
    if e["status"] != "completed":
        return Stage("blocked" if e["status"] in ("unsupported", "blocked") else "failed", e["error"][:1500])
    n = {}
    for r in e["results"].values():
        n[r["status"]] = n.get(r["status"], 0) + 1
    return ", ".join(f"{v} {k.replace('_', ' ')}" for k, v in n.items()) + "."


def _cobol(p, run, log):
    return _side(validate.original(p, validate.tests_for(p), "system", run))


def _python(p, run, log):
    out = _side(validate.translated(p, convert.get(p["project_id"], None), validate.tests_for(p), "system", run))
    if isinstance(out, Stage):
        out.go_on = out.status == "failed"  # code that does not compile is a failed comparison, to be diagnosed like one
    return out


def _parity(p, run, log):
    m = validate.parity(p, None, None, "system", run)["metrics"]
    text = f"{m['passed']} of {m['total']} tests match." + (f" {m['execution_errors']} stopped with an error." if m["execution_errors"] else "")
    return text if m["all_match"] else Stage("failed", text, True)


def _diagnosis(p, run, log):
    found = validate.failures(p)[2]
    if not found:
        return Stage("skipped", "Nothing differs.", True)
    return f"{len(found)} tests. Looks like: {', '.join(sorted({d['category'] for d in found}))}. Suspected, not confirmed."


def _correction(p, run, log):
    waiting = [c for c in convert.listing(p["project_id"]) if c["state"] == "proposed" and c["source_revision"] == p["source_revision"]]
    m = validate.latest_parity(p)["metrics"]
    if m["all_match"]:
        return Stage("skipped", "Nothing to correct.", True)
    if waiting:
        return Stage("requires_review", f"Version {waiting[0]['version']} is proposed. Accept or refuse it under Failures.")
    return Stage("requires_review", f"{m['total'] - m['passed']} tests do not match. Ask for a corrected version under Failures.")


def _regeneration(p, run, log):
    c = convert.current(p["project_id"])
    return f"Version {c['version']} corrects version {c['parent_version']}." if c["parent_version"] else Stage("skipped", "The first version was not corrected.", True)


def _regression(p, run, log):
    r = store.latest(p["project_id"], "regression")
    if not r or r["basis"] != validate.basis(p):
        r = validate.regression(p, "system", run)
    if r["passed"] < r["run"]:
        validate.parity(p, None, None, "system", run)
        return Stage("failed", f"{r['passed']} of {r['run']} new inputs match. {r['added']} that differ were added to the tests.")
    return f"{r['passed']} of {r['run']} new inputs match. {validate.NOTE}"


def _approval(p, run, log):
    d = validate.decision(p)
    if d and d["valid"] and d["decision"] == "approved":
        return f"Approved by {d['actor']}."
    return Stage("requires_review", "An engineer decides under Approval." if not d else "The last decision no longer counts. Decide again." if not d["valid"] else f"Last decision: {d['decision'].replace('_', ' ')} by {d['actor']}.")


def _documents(p, run, log):
    d = documents.generate(p, "system", run)
    return f"Version {d['version']}: {len(d['files'])} documents."


def _knowledge(p, run, log):
    s = validate.share_fixes(p, run)
    if s["waiting"]:
        return Stage("skipped", f"{s['waiting']} verified fixes are kept here. {s['reason']}", True)
    return f"{s['shared']} verified fixes shared." if s["shared"] else Stage("skipped", "There are no verified fixes to share.", True)


def _done(p, run, log):
    return "Approved. " + validate.NOTE


STEPS = {i: globals()["_" + i] for i in IDS}


# --- running ------------------------------------------------------------------------------------------------------

def _save(run: dict) -> None:
    db.execute("INSERT INTO pl_runs VALUES (?,?,?,?) ON CONFLICT(pipeline_run_id) DO UPDATE SET body=excluded.body",
               (run["pipeline_run_id"], run["project_id"], db.dumps(run), run["created_at"]))


def runs(pid: str) -> list[dict]:
    """Newest first. A run the table calls running although this server does not know it was cut off."""
    out = []
    for r in db.query("SELECT body FROM pl_runs WHERE project_id=? ORDER BY rowid DESC", (pid,)):
        b = json.loads(r["body"])
        b = _LIVE.get(b["pipeline_run_id"], b)
        if b["status"] == "running" and b["pipeline_run_id"] not in _LIVE:
            b |= {"status": "interrupted", "stages": [{**s, "status": "pending", "detail": "Cut off when the server stopped."} if s["status"] == "running" else s for s in b["stages"]]}
        out.append(b)
    return out


def status(project: dict) -> dict:
    """The latest run, with stages whose sources changed since shown as stale."""
    got, now = runs(project["project_id"]), validate.basis(project)
    info = {i: {"id": i, "title": t, "by": by} for i, t, by, _ in STAGES}
    needs = {i: d for i, _, _, d in STAGES}
    if not got:
        return {"pipeline_run_id": None, "status": "pending", "stages": [{**info[i], "status": "pending", "detail": "", "started_at": None, "finished_at": None} for i in IDS], "log": [], "current_stage": None, "basis": now, "history": []}
    run = got[0]
    stages = []
    for s in run["stages"]:
        old = s["status"] in ("completed", "failed", "requires_review", "blocked") and s.get("basis") and run["status"] != "running" and [k for k in needs[s["id"]] if s["basis"].get(k) != now[k]]
        stages.append({**info[s["id"]], **{k: v for k, v in s.items() if k != "basis"}, **({"status": "stale", "detail": f"Out of date: {' and '.join(validate.WHAT[k] for k in old)} changed. Was: {s['detail']}"} if old else {})})
    return {**run, "stages": stages, "basis": now, "history": [{k: r[k] for k in ("pipeline_run_id", "status", "created_at", "current_stage")} for r in got[:20]]}


def _go(run: dict, first: int) -> None:
    pid = run["project_id"]
    try:
        for n in range(first, len(IDS)):
            stage = run["stages"][n]
            if pid in _CANCEL:
                run["status"] = "cancelled"
                run["log"].append("Stopped as you asked. What was finished is kept.")
                store.emit(pid, "PIPELINE_CANCELLED", "pipeline", run["pipeline_run_id"], None, "system", run["pipeline_run_id"], stage=stage["id"])
                return
            stage |= {"status": "running", "detail": "", "started_at": store.now(), "finished_at": None}
            run["current_stage"] = stage["id"]
            _save(run)
            try:
                got = STEPS[stage["id"]](store.project(pid), run["pipeline_run_id"], lambda m, s=stage: (run["log"].append(m), s.update(detail=m)))
            except (Problem, GeminiUnavailable, ReplayMiss) as e:
                got = Stage("failed", str(e))
            except Exception as e:
                logging.exception("pipeline %s failed at %s", run["pipeline_run_id"], stage["id"])
                got = Stage("failed", f"An unexpected error: {type(e).__name__}: {str(e)[:500]}")
            got = got if isinstance(got, Stage) else Stage("completed", got, True)
            stage |= {"status": got.status, "detail": got.detail, "finished_at": store.now(), "basis": validate.basis(store.project(pid))}
            run["log"].append(f"{STAGES[n][1]}: {got.status.replace('_', ' ')}. {got.detail}"[:600])
            if not got.go_on:
                run["status"] = "waiting" if got.status == "requires_review" else got.status
                return
        run["status"] = "completed"
        store.emit(pid, "MODERNIZATION_COMPLETED", "pipeline", run["pipeline_run_id"], None, "system", run["pipeline_run_id"])
    finally:
        if run["status"] == "running":
            run["status"] = "failed"
        _CANCEL.discard(pid)
        _save(run)
        _LIVE.pop(run["pipeline_run_id"], None)
        _ONE.release()
        lifecycle.after_run(pid)


def start(project: dict, from_stage: str | None = None, actor: str = "system", wait: bool = False) -> str:
    """Start, or go on. Every stage is looked at again, and one whose result still counts takes no time."""
    if from_stage is not None and from_stage not in IDS:
        raise Problem(f"There is no stage {str(from_stage)[:40]}.")
    pid, got = project["project_id"], runs(project["project_id"])
    if not _ONE.acquire(blocking=False):
        raise Problem("Another pipeline is running on this server. Try again when it has finished.", 409)
    try:
        run = got[0] if got and got[0]["status"] != "completed" else None
        first = IDS.index(from_stage) if from_stage and run else 0
        if run and any(s["status"] in ("pending", "running") for s in run["stages"][:first]):
            raise Problem("The stages before this one did not run yet.")
        blank = lambda i: {"id": i, "status": "pending", "detail": "", "started_at": None, "finished_at": None}
        if not run:
            run = {"pipeline_run_id": "R-" + uuid.uuid4().hex[:10], "project_id": pid, "created_at": store.now(), "log": [], "stages": [blank(i) for i in IDS]}
        run |= {"status": "running", "current_stage": IDS[first], "stages": run["stages"][:first] + [blank(i) for i in IDS[first:]], "log": run["log"][-200:]}
        _CANCEL.discard(pid)
        _LIVE[run["pipeline_run_id"]] = run
        _save(run)
        store.emit(pid, "PIPELINE_STARTED", "pipeline", run["pipeline_run_id"], None, actor, run["pipeline_run_id"], stage=IDS[first], source_revision=project["source_revision"])
    except BaseException:
        _ONE.release()
        raise
    if wait:
        _go(run, first)
    else:
        threading.Thread(target=policy.carry(_go), args=(run, first), daemon=True).start()
    return run["pipeline_run_id"]


def cancel(project: dict) -> bool:
    """Stops after the stage that is running now."""
    if not any(r["project_id"] == project["project_id"] for r in _LIVE.values()):
        return False
    _CANCEL.add(project["project_id"])
    return True


def busy(project: dict) -> bool:
    return any(r["project_id"] == project["project_id"] for r in _LIVE.values())
