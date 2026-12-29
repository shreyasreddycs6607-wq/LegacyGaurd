"""LegacyGuard REST API (shapes in docs/contracts.md)."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, Response

from api import pipeline, report_html, report_pdf, signin
from api.knowledge import router as knowledge_router
from api.samples import router as samples_router
from engine import accounts, chat, cobolbot, config, db, gemini_client, loop, translate
from engine.analyze import analyze, out_path
from engine.pipeline import execute
from engine.generate import encode_inputs
from engine.cobol_module import recognise
from runner import anylang, coverage, genrun, languages, programs, trace
from runner.build import CompileError, build, cobc_version
from runner.paths import CPY, ROOT, SOURCE
from runner.mutate import NOTE as MUTATION_NOTE
from runner.parity import check, comparable, translations_for
from engine.suggest_fix import suggest_fix, translation_source as translation_text
from engine import modules as registry

app = FastAPI(title="LegacyGuard API")
app.include_router(knowledge_router)
app.include_router(samples_router)
app.include_router(signin.router)
app.add_middleware(signin.Gate)  # added first, so it is the innermost and sees answers before they are compressed
app.add_middleware(GZipMiddleware, minimum_size=10_000)  # records are mostly spaces
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"], allow_credentials=True)
app.include_router(pipeline.router)
app.add_exception_handler(pipeline.Problem, pipeline.problem)
JOBS: dict[str, dict] = {}


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status, self.code, self.message = status, code, message


@app.exception_handler(ApiError)
async def api_error(_: Request, e: ApiError):
    return JSONResponse(status_code=e.status, content={"error": e.code, "message": e.message})


@app.exception_handler(gemini_client.GeminiUnavailable)
async def gemini_down(_: Request, e):
    return JSONResponse(status_code=503, content={"error": "gemini_unavailable", "message": str(e)})


@app.exception_handler(gemini_client.ReplayMiss)
async def replay_miss(_: Request, e):
    return JSONResponse(status_code=409, content={"error": "replay_miss", "message": str(e)})


@app.exception_handler(404)
async def not_found(request: Request, e):
    # Screen URLs such as /generate belong to the React router: serve the app so a reload or shared link works.
    index = ROOT / "web" / "dist" / "index.html"
    if request.method == "GET" and not request.url.path.startswith("/api") and index.exists():
        return HTMLResponse(index.read_text(encoding="utf8"))
    return JSONResponse(status_code=404, content={"error": "not_found", "message": "No such endpoint."})


@app.exception_handler(RequestValidationError)
async def bad_body(_: Request, e):
    return JSONResponse(status_code=400, content={"error": "invalid_input", "message": "Invalid request body: send JSON as described in docs/contracts.md."})


def _module(mid: str, ready: bool = True) -> dict:
    """Registry row for mid. With ready=True the module must be able to run, else a plain-English error."""
    m = registry.get(mid)
    if not m:
        raise ApiError(404, "not_found", f"Module {mid} is not loaded. Load the CBACT04C sample or upload a program first.")
    if ready and m["status"] != "ready":
        code = "compile_error" if m["status"] == "failed" else "invalid_input"
        raise ApiError(400, code, f"{mid} cannot run here: {m['reason']}")
    return m


def _debug() -> bool:
    """LG_DEBUG=1 shows the demo switches. Off by default: anyone who opens the app could otherwise flip them."""
    return os.getenv("LG_DEBUG", "0") == "1"


@app.get("/api/health")
def health():
    return {"gemini_key_loaded": gemini_client.key_loaded(), "cobc_version": cobc_version(),
            "replay_mode": gemini_client.replay_mode(), "gemini_calls_today": gemini_client.calls_today(),
            "simulate_429": os.getenv("LG_SIMULATE_429", "0") == "1", "code_edit": CODE_EDIT, "debug": _debug(),
            "backend": gemini_client.provider(), "backend_problem": gemini_client.backend_problem(),
            "models": {"analysis": config.ANALYSIS_MODEL, "generation": config.generation_model()}}


@app.get("/api/system")
def system():
    """For the Settings page: what is stored, how programs are shut in, and whether keys are there. Never a key, a path or a name."""
    rows = lambda table: db.query(f"SELECT COUNT(*) AS n FROM {table}")[0]["n"] if db.query("SELECT 1 FROM sqlite_master WHERE name=?", (table,)) else 0
    file = db.DB_PATH.stat().st_size if db.DB_PATH.exists() else 0
    return {"storage": {"database_bytes": file, "disk_free_bytes": shutil.disk_usage(db.DB_PATH.parent if db.DB_PATH.parent.exists() else ROOT).free,
                        "projects": rows("pl_projects"), "artifacts": rows("pl_artifacts"), "events": rows("pl_events"), "tests": rows("tests")},
            "security": {"own_code": anylang.own_code(), "code_edit": CODE_EDIT, "debug": _debug(), "sign_in": accounts.on(), "isolation": execute.isolation()},
            "limits": {"source_characters": pipeline.MAX_SOURCE, "upload_bytes": MAX_UPLOAD_BYTES, "copybooks": 50},
            "domain_model": bool(os.getenv("LG_DOMAIN_MODEL"))}


@app.post("/api/settings")
def settings(body: dict):
    if not _debug():
        raise ApiError(400, "invalid_input", "Demo switches are off on this server. Set LG_DEBUG=1 and restart to use them.")
    if "replay_mode" not in body or not isinstance(body["replay_mode"], bool):
        raise ApiError(400, "invalid_input", 'Body must be {"replay_mode": true|false}.')
    gemini_client.set_replay(body["replay_mode"])
    return health()


MAX_UPLOAD_BYTES = 1_000_000


def _read_text(raw: bytes, label: str) -> str:
    if 0 in raw:
        raise ApiError(400, "invalid_input", f"{label} is not a text COBOL source file.")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1")  # legacy sources often carry Latin-1 accents in comments


@app.get("/api/modules")
def list_modules():
    return {"modules": registry.list_modules()}


@app.post("/api/modules")
async def load_module(request: Request):
    ctype = request.headers.get("content-type", "")
    if ctype.startswith("multipart/"):
        form = await request.form()
        f = form.get("file")
        if not isinstance(f, UploadFile) and not hasattr(f, "read"):
            raise ApiError(400, "invalid_input", "Attach the program as form field 'file'.")
        name = f.filename or "upload"
        if not name.lower().endswith((".cbl", ".cob")):
            raise ApiError(400, "invalid_input", f"{name} is not a COBOL file. Upload a .cbl or .cob source file.")
        raw = await f.read()
        if len(raw) > MAX_UPLOAD_BYTES:
            raise ApiError(400, "invalid_input", f"{name} is larger than {MAX_UPLOAD_BYTES // 1_000_000} MB.")
        text = _read_text(raw, name)
        if not re.search(r"PROCEDURE\s+DIVISION", text, re.I) or not re.search(r"IDENTIFICATION\s+DIVISION|ID\s+DIVISION", text, re.I):
            raise ApiError(400, "invalid_input", f"{name} does not look like a COBOL program "
                           "(no IDENTIFICATION DIVISION or PROCEDURE DIVISION).")
        if registry.upload_id(name, text) in registry.BUNDLED:
            raise ApiError(400, "invalid_input", f"{registry.upload_id(name, text)} is a bundled CardDemo program. "
                           "Change the PROGRAM-ID of your program, or load the bundled one instead.")
        cpys = {}
        for c in form.getlist("copybooks"):
            if hasattr(c, "read"):
                cpys[c.filename or "copy.cpy"] = _read_text(await c.read(), c.filename or "copybook")
        m = registry.register_upload(name, text, cpys)
        if m["status"] != "ready":
            raise ApiError(400, "compile_error" if m["status"] == "failed" else "invalid_input", m["reason"])
        return {"module_id": m["id"], "status": m["status"]}
    try:
        body = await request.json()
    except Exception:
        body = {}
    mid = str(body.get("sample") or "").upper()
    m = registry.get(mid) if mid else None
    if mid not in registry.BUNDLED and not (m and m["status"] == "ready"):  # an upload that runs can be reloaded
        raise ApiError(400, "invalid_input", 'Send {"sample": "CBACT04C"} (or another bundled program) or upload a .cbl file.')
    _module(mid)
    try:
        build() if mid == "CBACT04C" else genrun.build(mid)
    except CompileError as e:
        raise ApiError(400, "compile_error", str(e))
    return {"module_id": mid, "status": "ready"}


@app.get("/api/modules/{mid}/source")
def source(mid: str):
    m = _module(mid, ready=False)
    if mid in registry.BUNDLED:  # the source GnuCOBOL compiles: compatibility patches are visible as such
        return {"module": mid, "source": programs.patched_source(mid)}
    return {"module": mid, "source": Path(m["source_path"]).read_text(errors="replace").replace("\r\n", "\n")}


@app.post("/api/modules/{mid}/analyze")
def do_analyze(mid: str, refresh: bool = False):
    _module(mid)
    path = out_path(mid)
    if path.exists() and not refresh:
        a = json.loads(path.read_text())
        if not a.get("gemini_error"):
            return a
    return analyze(mid=mid)


@app.post("/api/modules/{mid}/generate")
def start_generate(mid: str):
    _module(mid)
    if any(j["status"] in ("queued", "running") for j in JOBS.values()):
        raise ApiError(409, "invalid_input", "A generation job is already running.")
    if not out_path(mid).exists():
        analyze(mid=mid)
    job = loop.new_job(mid)
    JOBS[job["job_id"]] = job
    threading.Thread(target=loop.run, args=(job,), kwargs={"quiet": True}, daemon=True).start()
    return {"job_id": job["job_id"]}


JOB_KEYS = ("job_id", "status", "round", "max_rounds", "line_pct", "arm_pct", "stop_reason", "log",
            "rounds", "model", "error", "lines_hit", "executable", "arms_covered", "gemini_calls", "mutation")


def _cut_short(row: dict) -> dict:
    """What to say of a job the table still calls running although this server is not running it."""
    if row["status"] not in ("queued", "running"):
        return {}
    return {"status": "failed", "stop_reason": "error", "error": "The server restarted while this job ran. The tests it had made are kept; start it again to go on."}


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    job = JOBS.get(job_id)
    if not job:
        row = db.query("SELECT * FROM jobs WHERE job_id=?", (job_id,))
        if not row:
            raise ApiError(404, "not_found", f"No job {job_id}.")
        r = row[0]
        if r.get("snapshot"):
            return {k: json.loads(r["snapshot"]).get(k) for k in JOB_KEYS}
        return {**r, "round": r["rounds"], "max_rounds": config.MAX_ROUNDS, "log": [], "rounds": [], **_cut_short(r)}
    return {k: job.get(k) for k in JOB_KEYS}


@app.get("/api/modules/{mid}/jobs")
def module_jobs(mid: str):
    """Newest first. A job still running here reports its live status, which the table only gets at the end."""
    _module(mid)
    rows = db.query("SELECT job_id, status, stop_reason, line_pct, arm_pct, created_at FROM jobs"
                    " WHERE module=? ORDER BY job_id DESC LIMIT 20", (mid,))
    live = ("status", "stop_reason", "line_pct", "arm_pct")
    return {"jobs": [{**r, **{k: JOBS[r["job_id"]].get(k) for k in live}} if r["job_id"] in JOBS
                      else {**r, **{k: v for k, v in _cut_short(r).items() if k != "error"}}
                     for r in rows]}


def _test_out(t: dict, run: list[dict] | None = None) -> dict:
    if run is None:
        run = db.query("SELECT * FROM runs WHERE test_id=? ORDER BY run_id DESC LIMIT 1", (t["id"],))
    rr = None
    if run:
        r = run[0]
        outputs = json.loads(r["outputs"])
        outputs.pop("_raw", None)
        rr = {"test_id": t["id"], "run_id": r["run_id"], "rc": r["rc"], "duration_ms": r["duration_ms"],
              "outputs": outputs, "lines_hit": json.loads(r["lines_hit"]), "arms_hit": json.loads(r["arms_hit"]),
              "stdout": r["stdout"], "error": r["error"]}
    inputs = json.loads(t["inputs"])
    sensitive = any(isinstance(rows, list) and rows for k, rows in inputs.items() if k in ("XREFFILE", "ACCTFILE"))
    return {"id": t["id"], "module": t["module"], "round": t["round"], "target_arm": t["target_arm"],
            "rationale": t["rationale"], "inputs": inputs, "status": t["status"], "decision": t["decision"],
            "provenance": {**json.loads(t["provenance"] or "{}"), "run_id": rr and rr["run_id"]},
            "edits": t["edits"], "review_seconds": t["review_seconds"], "sensitive": sensitive, "run": rr}


@app.get("/api/modules/{mid}/tests")
def tests(mid: str):
    _module(mid)
    db.execute("UPDATE tests SET shown_at=? WHERE module=? AND shown_at IS NULL",
               (datetime.now(timezone.utc).isoformat(), mid))
    return _module_tests(mid)


def _module_tests(mid: str) -> list[dict]:
    """Every test with its latest run. Reading them here does not start the review clock."""
    rows = db.query("SELECT * FROM tests WHERE module=? ORDER BY id", (mid,))
    latest = {r["test_id"]: r for r in db.query(  # each test's latest run, in one query
        "SELECT r.* FROM runs r JOIN (SELECT test_id, MAX(run_id) AS m FROM runs GROUP BY test_id) x"
        " ON r.run_id = x.m JOIN tests t ON t.id = r.test_id WHERE t.module=?", (mid,))}
    return [_test_out(t, [latest[t["id"]]] if t["id"] in latest else []) for t in rows]


@app.post("/api/modules/{mid}/tests")
def add_test(mid: str, body: dict):
    """A test the engineer writes: their own inputs, run on GnuCOBOL like any generated test."""
    _module(mid)
    inputs, arm = body.get("inputs"), body.get("target_arm") or ""
    if not isinstance(inputs, dict) or not inputs:
        raise ApiError(400, "invalid_input", 'Body must include "inputs": {FILE: [records]}.')
    if arm and arm not in {a["id"] for a in coverage.module_arms(mid)}:
        raise ApiError(400, "invalid_input", f"Unknown branch arm {arm}. Use an arm id from the analysis, e.g. B01.then.")
    try:
        encode_inputs(inputs, mid)
    except ValueError as e:
        raise ApiError(400, "invalid_input", f"A value does not fit the record layout: {e}")
    test_id = db.next_id("tests", "id", "T", 3)
    prov = {"model": None, "source": "engineer", "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    db.execute("INSERT INTO tests (id, module, job_id, round, target_arm, rationale, inputs, status, provenance)"
               " VALUES (?,?,?,?,?,?,?,?,?)",
               (test_id, mid, None, 0, arm, body.get("rationale") or "Written by an engineer",
                db.dumps(inputs), "unverified", db.dumps(prov)))
    loop.execute_test(test_id, inputs, arm, mid)
    return _test_out(db.query("SELECT * FROM tests WHERE id=?", (test_id,))[0])


@app.patch("/api/tests/{test_id}")
def patch_test(test_id: str, body: dict):
    rows = db.query("SELECT * FROM tests WHERE id=?", (test_id,))
    if not rows:
        raise ApiError(404, "not_found", f"No test {test_id}.")
    t = rows[0]
    if "decision" in body:
        d = {"accept": "accepted", "reject": "rejected", "pending": "pending"}.get(body["decision"])
        if not d:
            raise ApiError(400, "invalid_input", "decision must be accept, reject or pending.")
        secs = None
        if t["shown_at"]:
            secs = (datetime.now(timezone.utc) - datetime.fromisoformat(t["shown_at"])).total_seconds()
        db.execute("UPDATE tests SET decision=?, decided_at=datetime('now'), review_seconds=? WHERE id=?",
                   (d, secs, test_id))
    elif "inputs" in body:
        try:
            encode_inputs(body["inputs"], t["module"])
        except ValueError as e:
            raise ApiError(400, "invalid_input", f"Edited value does not fit the record layout: {e}")
        db.execute("UPDATE tests SET inputs=?, edits=edits+1, decision='pending' WHERE id=?",
                   (db.dumps(body["inputs"]), test_id))
        loop.execute_test(test_id, body["inputs"], t["target_arm"], t["module"])
    else:
        raise ApiError(400, "invalid_input", 'Body must be {"decision": ...} or {"inputs": {...}}.')
    return _test_out(db.query("SELECT * FROM tests WHERE id=?", (test_id,))[0])


@app.get("/api/modules/{mid}/coverage")
def module_coverage(mid: str):
    """Coverage of every test that was not rejected, those written by hand included."""
    _module(mid)
    return loop.suite_coverage(mid)


@app.get("/api/modules/{mid}/trace")
def module_trace(mid: str, translation: str = "correct", language: str = "python"):
    """The COBOL outline, the lines of the translation that belong to each COBOL range, the status of every line, which
    lines each test ran, and the COBOL statements behind each difference parity finds. Read-only."""
    _module(mid)
    source, outline, cov = programs.patched_source(mid), trace.index(mid), loop.suite_coverage(mid)
    tests = [{"id": t["id"], "target_arm": t["target_arm"], "decision": t["decision"], "status": t["status"], "by_hand": t["by_hand"],
              "lines_hit": json.loads(t["lines_hit"] or "[]"), "arms_hit": json.loads(t["arms_hit"] or "[]")}
             for t in db.query("SELECT t.id, t.target_arm, t.decision, t.status, r.lines_hit, r.arms_hit,"
                               " json_extract(t.provenance, '$.source') = 'engineer' AS by_hand FROM tests t JOIN runs r ON r.test_id = t.id"
                               " WHERE t.module=? AND t.decision != 'rejected' AND r.run_id = (SELECT MAX(run_id) FROM runs WHERE test_id = t.id)"
                               " ORDER BY t.id", (mid,))]
    for t in tests:
        t["by_hand"] = bool(t["by_hand"])
    arms = coverage.module_arms(mid)
    status = trace.line_status(source, set(cov["lines_hit"]), set(cov["executable"]), set(cov["arms_covered"]), arms)
    code, failing, run = None, [], None
    if translations_for(mid):
        which = _translation({"translation": translation, "language": language}, mid)
        if language == "python":
            file, text = translation_text(mid, translation)
        else:
            file, text = languages.file_of(language, mid), languages.source_of(language, translation, mid)
        found = trace.anchors(text)
        code = {"translation": translation, "language": language, "file": file, "source": text, "mappings": [
            {**a, "covered_by_tests": [t["id"] for t in tests if any(a["cobol_lines"][0] <= n <= a["cobol_lines"][1] for n in t["lines_hit"])]}
            for a in found]}
        try:
            cases = _parity_cases(mid)
        except ApiError:  # nothing accepted yet: the map is still worth reading
            cases = []
        if cases:
            res = check(which, cases, mod=mid)
            run = {"tests_run": res["tests_run"], "tests_passed": res["tests_passed"]}
            failing = trace.failures(mid, res["diffs"], {c["test_id"]: set(c["lines_hit"]) for c in cases}, found)
    return {"module": mid, "source": source, **{k: outline[k] for k in ("program_id", "sections", "paragraphs", "copies", "fields")},
            "coverage": {k: cov[k] for k in ("tests", "by_hand", "line_pct", "arm_pct")}, "line_status": status, "tests": tests,
            "dead": [{"start": a["start"], "end": a["end"], "why": a["dead"]} for a in arms if a.get("dead") and a["start"]],
            "translation": code, "parity": run, "failing": failing,
            "note": "Evidence within the tested inputs. Lines come from the parser and from GnuCOBOL runs, not from an AI model."}


@app.post("/api/chat")
def copilot(body: dict):
    """A question about the program on screen, answered with COBOL lines that are checked against the parser."""
    mid, question = str(body.get("module") or ""), body.get("question")
    _module(mid)
    if not isinstance(question, str) or not question.strip() or len(question) > chat.MAX_QUESTION:
        raise ApiError(400, "invalid_input", f"question must be 1 to {chat.MAX_QUESTION} characters.")
    try:
        history = chat.clean_history(body.get("history") or [])
    except ValueError as e:
        raise ApiError(400, "invalid_input", str(e))
    t = module_trace(mid, body.get("translation") or "correct", body.get("language") or "python")
    return chat.ask(mid, str(body.get("screen") or "home"), question.strip(), history, t)


@app.post("/api/cobolbot")
def cobolbot_answer(body: dict):
    """A question about the website itself, from the Home screen. No program's source is read or sent."""
    question = body.get("question")
    if not isinstance(question, str) or not question.strip() or len(question) > cobolbot.MAX_QUESTION:
        raise ApiError(400, "invalid_input", f"question must be 1 to {cobolbot.MAX_QUESTION} characters.")
    try:
        history = chat.clean_history(body.get("history") or [], "cobolbot")
    except ValueError as e:
        raise ApiError(400, "invalid_input", str(e))
    return cobolbot.ask(question.strip(), history)


def _accepted_cases(mid: str) -> list[dict]:
    """Every accepted test with what GnuCOBOL produced for it."""
    cases = []
    for t in db.query("SELECT * FROM tests WHERE module=? AND decision='accepted' ORDER BY id", (mid,)):
        run = db.query("SELECT outputs, rc, lines_hit FROM runs WHERE test_id=? ORDER BY run_id DESC LIMIT 1", (t["id"],))
        if not run:
            continue
        raw = json.loads(run[0]["outputs"]).get("_raw")
        cases.append({"test_id": t["id"], "files": encode_inputs(json.loads(t["inputs"]), mid),
                      "golden": {**raw, "rc": run[0]["rc"]}, "lines_hit": json.loads(run[0]["lines_hit"] or "[]")})
    if not cases:
        raise ApiError(400, "invalid_input", "No accepted tests yet. Accept tests on the Review screen first.")
    return cases


def _parity_cases(mid: str) -> list[dict]:
    cases = comparable(_accepted_cases(mid))
    if not cases:
        raise ApiError(400, "invalid_input", "Every accepted test makes a file operation fail, and a translation has no file operations. "
                                             "Accept a test with input data too.")
    return cases


def _not_compared(mid: str) -> int:
    """Accepted tests of the original's I/O error handling, which parity leaves out (runner.parity.comparable)."""
    return db.query("SELECT COUNT(*) AS n FROM tests WHERE module=? AND decision='accepted'"
                    " AND json_extract(inputs, '$.IO_FAULT') IS NOT NULL", (mid,))[0]["n"]


def _translation(body: dict, mid: str = "") -> str:
    """"correct" or "bug", or "java:bug" when the body names a language other than Python."""
    tr, lang = body.get("translation"), body.get("language", "python")
    if tr not in ("correct", "bug"):
        raise ApiError(400, "invalid_input", 'translation must be "correct" or "bug".')
    if lang == "python":
        return tr
    known = languages.reasons(mid)
    if lang not in known:
        raise ApiError(400, "invalid_input", f"There is no translation in {str(lang)[:20]!r} to check here."
                       + (f" Choose python, {', '.join(known)}." if known else " Choose python."))
    if known[lang]:
        raise ApiError(400, "invalid_input", f"The {languages.LANGS[lang].name} translation cannot run: {known[lang]}")
    return f"{lang}:{tr}"


@app.get("/api/modules/{mid}/languages")
def module_languages(mid: str):
    """The languages other than Python this program has been translated to."""
    _module(mid)
    return {"languages": languages.listing(mid)}


@app.post("/api/modules/{mid}/parity")
def parity(mid: str, body: dict):
    _module(mid)
    if not translations_for(mid):
        raise ApiError(400, "invalid_input", f"No Python translation of {mid} has been checked against GnuCOBOL yet.")
    return {**check(_translation(body, mid), _parity_cases(mid), mod=mid), "not_compared": _not_compared(mid)}


@app.post("/api/modules/{mid}/mutation")
def mutation(mid: str):
    """Mutation score of the correct translation against the accepted tests; the latest is kept for the Report."""
    _module(mid)
    if not translations_for(mid):
        raise ApiError(400, "invalid_input", f"No Python translation of {mid} has been checked against GnuCOBOL yet.")
    from runner.mutate import score
    res = score(mid, _parity_cases(mid))
    db.execute("INSERT INTO mutations (module, result) VALUES (?,?)", (mid, db.dumps(res)))
    return res


_COBOL_TRIED: dict[tuple, dict] = {}


@app.post("/api/modules/{mid}/cobol-mutation")
def cobol_mutation(mid: str):
    """Plant single changes in copies of the COBOL and count those the accepted tests notice. It needs no translation.
    Each call tries up to 40 more, for about a minute, and returns the total for the tests accepted now."""
    _module(mid)
    from runner.cobol_mutate import score
    done = _COBOL_TRIED.setdefault(_accepted_key(mid), {})
    res = score(mid, _accepted_cases(mid), done=done)
    db.execute("INSERT INTO cobol_mutations (module, result) VALUES (?,?)", (mid, db.dumps(res)))
    return res


@app.post("/api/modules/{mid}/lost-digits")
def lost_digits(mid: str):
    """The statements at which an accepted test makes the original COBOL drop digits, with those tests."""
    _module(mid)
    from runner.lost_digits import find
    res = find(mid, _accepted_cases(mid))
    db.execute("INSERT INTO lost_digits (module, result) VALUES (?,?)", (mid, db.dumps(res)))
    return res


@app.post("/api/modules/{mid}/drift")
def compiler_drift(mid: str):
    """The accepted tests on the original, compiled with one setting changed at a time."""
    _module(mid)
    from runner.drift import drift
    return drift(mid, _accepted_cases(mid))


@app.get("/api/modules/{mid}/test-pack")
def test_pack(mid: str):
    """The accepted tests as a zip that runs without the app (runner/pack.py)."""
    _module(mid)
    from runner.pack import make
    aims = {t["id"]: t["rationale"] for t in db.query("SELECT id, rationale FROM tests WHERE module=? AND decision='accepted'", (mid,))}
    return Response(make(mid, _accepted_cases(mid), aims), media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="legacyguard-{mid}.zip"'})


# Editing a line runs that Python on the server, so it is off unless the operator turns it on (a local demo).
# Mutants are generated by the server itself and are always allowed.
CODE_EDIT = os.getenv("LG_ALLOW_CODE_EDIT", "0") == "1"


@app.get("/api/modules/{mid}/translation")
def translation_source(mid: str):
    _module(mid)
    if not translations_for(mid):
        raise ApiError(400, "invalid_input", f"No Python translation of {mid} has been checked against GnuCOBOL yet.")
    from runner.mutate import sites, source_of
    src = source_of(mid)
    return {"file": translations_for(mid)["correct"].replace(".", "/") + ".py", "source": src, "code_edit": CODE_EDIT,
            "mutants": [{"id": i, "line": line, "change": what} for i, (line, what) in enumerate(sites(src))]}


@app.post("/api/modules/{mid}/parity/try")
def parity_try(mid: str, body: dict):
    """Accepted tests against one changed copy of the correct translation: a listed mutant, or one edited line."""
    _module(mid)
    if not translations_for(mid):
        raise ApiError(400, "invalid_input", f"No Python translation of {mid} has been checked against GnuCOBOL yet.")
    from runner.mutate import edit_line, mutant, sites, source_of, try_code
    src = source_of(mid)
    if isinstance(body.get("mutant"), int):
        all_m = sites(src)
        if not 0 <= body["mutant"] < len(all_m):
            raise ApiError(400, "invalid_input", f"mutant must be 0-{len(all_m) - 1}.")
        (line, change), code = all_m[body["mutant"]], mutant(src, body["mutant"])
    elif isinstance(body.get("line"), int) and isinstance(body.get("text"), str):
        if not CODE_EDIT:
            raise ApiError(400, "invalid_input", "Editing the translation runs code on the server, so it is off here. "
                                                 "Pick a mutant instead, or set LG_ALLOW_CODE_EDIT=1 on a local server.")
        try:
            code = edit_line(src, body["line"], body["text"][:500])
        except ValueError as e:
            raise ApiError(400, "invalid_input", str(e))
        line, change = body["line"], f"edited to: {body['text'].strip()[:120]}"
    else:
        raise ApiError(400, "invalid_input", 'Body must be {"mutant": <id>} or {"line": <n>, "text": "<new line>"}.')
    return {"line": line, "change": change, **try_code(mid, code, _parity_cases(mid)), "note": "Evidence within the tested inputs. "
            "The change ran in a separate copy; the translation file was not written."}


@app.post("/api/modules/{mid}/parity/suggest-fix")
def parity_suggest_fix(mid: str, body: dict):
    _module(mid)
    if not translations_for(mid):
        raise ApiError(400, "invalid_input", f"No Python translation of {mid} has been checked against GnuCOBOL yet.")
    tr = _translation(body, mid)
    if ":" in tr:
        raise ApiError(400, "invalid_input", "A suggested fix is available for the Python translation only.")
    return suggest_fix(tr, _parity_cases(mid), mid)


@app.post("/api/modules/{mid}/parity/smallest")
def parity_smallest(mid: str, body: dict):
    """The smallest input on which this translation still differs, GnuCOBOL re-run on each smaller one."""
    _module(mid)
    tr = _translation(body, mid)
    if not translations_for(mid):
        raise ApiError(400, "invalid_input", f"No Python translation of {mid} has been checked against GnuCOBOL yet.")
    from runner.shrink import smallest
    small = smallest(mid, tr, _parity_cases(mid))
    if not small:
        raise ApiError(400, "invalid_input", "No accepted test shows a difference that can be repeated, so there is nothing to make smaller.")
    return {**small, "note": "Evidence within the tested inputs. Inputs outside them were not checked."}


@app.post("/api/modules/{mid}/parity/fresh")
def parity_fresh(mid: str, body: dict):
    """The translation against the original on new random inputs that no accepted test holds."""
    _module(mid)
    tr = _translation(body, mid)
    if not translations_for(mid):
        raise ApiError(400, "invalid_input", f"No Python translation of {mid} has been checked against GnuCOBOL yet.")
    from engine.fresh import fresh
    return fresh(mid, tr, _parity_cases(mid))


@app.get("/api/translate")
def translate_options():
    """What can be translated here: the languages, the built-in examples, and whether people may bring their own code."""
    return {"languages": anylang.listing(), "examples": translate.examples(), "own_code": anylang.own_code(), "max_source": translate.MAX_SOURCE}


def _bundled_source(body: dict) -> bool:
    """Whether the program is one of CardDemo's, unchanged."""
    return body.get("source_language") == "cobol" and isinstance(body.get("source"), str) and recognise("program.cbl", body["source"])["match"] == "same"


@app.post("/api/translate/recognise")
def translate_recognise(body: dict):
    """Which program an uploaded file is, and how its conversion would be checked."""
    name, text, books = str(body.get("name") or "")[:200], body.get("source"), body.get("copybooks") or {}
    if not isinstance(text, str) or not text.strip() or "\0" in text or len(text) > MAX_UPLOAD_BYTES:
        raise ApiError(400, "invalid_input", "Send one program as text, up to 1 MB.")
    if not isinstance(books, dict) or len(books) > 50 or not all(isinstance(k, str) and isinstance(v, str) and len(v) <= MAX_UPLOAD_BYTES for k, v in books.items()):
        raise ApiError(400, "invalid_input", "copybooks must map up to 50 file names to their text.")
    return recognise(name, text, books)


@app.post("/api/translate")
def translate_start(body: dict):
    """Translate a program and check it by running both. With target_source, only check that translation."""
    example, target = body.get("example"), body.get("target_source")
    if example is not None and example not in translate.EXAMPLES:
        raise ApiError(400, "invalid_input", f"There is no example {str(example)[:20]!r}. Choose from: {', '.join(translate.EXAMPLES)}.")
    if not anylang.own_code() and (target is not None or (example is None and not _bundled_source(body))):
        raise ApiError(400, "invalid_input", "Running code that people bring is off on this server; the built-in examples work. "
                                             "To use your own code, run LegacyGuard yourself with LG_OWN_CODE=1.")
    source, lang = (translate.example_source(example), translate.EXAMPLES[example][1]) if example else (body.get("source"), body.get("source_language"))
    module, own_source = None, None
    if lang == "cobol" and not example and isinstance(source, str):
        what = recognise("program.cbl", source)
        if not what["check"]:
            raise ApiError(400, "invalid_input", what["reason"])
        if what["check"] == "records":
            module, own_source = what["module"], None if what["match"] in ("same", None) else source
    tests = body.get("tests")
    if tests is not None and not isinstance(tests, list):
        raise ApiError(400, "invalid_input", "tests must be a list.")
    try:
        return {"job_id": translate.start(lang, body.get("target_language"), source, target, tests, module, own_source)}
    except translate.BadRequest as e:
        raise ApiError(400, "invalid_input", str(e))


def _translation_job(job_id: str) -> dict:
    job = translate.JOBS.get(job_id)
    if not job:
        raise ApiError(404, "not_found", "That translation is not on this server any more. Start it again.")
    return job


@app.get("/api/translate/{job_id}")
def translate_job(job_id: str):
    job = _translation_job(job_id)
    return {k: None if k == "result" and job["status"] == "running" else v for k, v in job.items() if not k.startswith("_")}


@app.get("/api/translate/{job_id}/download")
def translate_download(job_id: str):
    job = _translation_job(job_id)
    if job["status"] == "running" or not job["result"]:
        raise ApiError(400, "invalid_input", "There is no translation to download yet.")
    return Response(translate.pack(job), media_type="application/zip", headers={
        "Content-Disposition": f'attachment; filename="translation-{job["source_language"]}-to-{job["target_language"]}.zip"'})


_PARITY_CACHE: dict[tuple, dict] = {}


def _accepted_key(mid: str) -> tuple:
    """Changes whenever a test of the program is accepted, rejected or run again."""
    runs = db.query("SELECT run_id FROM runs WHERE test_id IN (SELECT id FROM tests WHERE module=? AND decision='accepted')"
                    " ORDER BY run_id", (mid,))
    return (str(db.DB_PATH), mid, tuple(r["run_id"] for r in runs))


@lru_cache(maxsize=512)
def _deps(path: str, mtime: int, known: frozenset, mid: str) -> dict:
    return programs.dependencies(Path(path).read_text(encoding="latin-1"), set(known), mid)


def _live_parity(mid: str) -> dict:
    """Correct and bug translation on the accepted tests. The same accepted runs give the same result, so it
    is kept until a test is accepted, rejected or re-run."""
    key = _accepted_key(mid)
    if key not in _PARITY_CACHE:
        try:
            cases = _parity_cases(mid)
            good, bad = check("correct", cases, mod=mid), check("bug", cases, mod=mid)
            _PARITY_CACHE[key] = {"passed": good["tests_passed"], "run": good["tests_run"], "not_compared": _not_compared(mid),
                                  "bug_passed": bad["tests_passed"], "bug_caught": bad["tests_passed"] < bad["tests_run"]}
        except Exception as e:  # one program's failure must not hide the others
            _PARITY_CACHE[key] = {"error": f"{type(e).__name__}: {e}"[:200]}
    return _PARITY_CACHE[key]


def _eval_results() -> dict:
    path = ROOT / "eval" / "results.json"
    return json.loads(path.read_text()) if path.exists() else {"rows": [], "runs": [], "assumptions": []}


def _pdf(data: bytes, name: str) -> Response:
    return Response(data, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{name}"'})


@app.get("/api/portfolio")
def portfolio(format: str = "json"):
    """Every program on one page: status, coverage of its latest finished job, tests, live parity of the
    correct and the bug translation on the accepted tests, the latest mutation score, and what it calls,
    transfers to and copies."""
    rows = {r["id"]: r for r in db.query("SELECT id, source_path, status, reason FROM modules")}
    mods = registry.list_modules()
    known = {m["id"] for m in mods}
    jobs = {r["module"]: r for r in db.query("SELECT module, line_pct, arm_pct, MAX(job_id) FROM jobs WHERE status='done'"
                                             " GROUP BY module")}
    counts = {r["module"]: r for r in db.query("SELECT module, COUNT(*) AS t, SUM(decision='accepted') AS a FROM tests"
                                               " GROUP BY module")}
    muts = {r["module"]: json.loads(r["result"]) for r in db.query("SELECT module, result, MAX(rowid) FROM mutations GROUP BY module")}
    out = []
    for m in mods:
        mid = m["id"]
        job = [jobs[mid]] if mid in jobs else []
        n = counts.get(mid, {"t": 0, "a": 0})
        par = _live_parity(mid) if n["a"] and translations_for(mid) and m["status"] == "ready" else None
        mut = muts.get(mid)
        src = Path(rows[mid]["source_path"]) if mid in rows and rows[mid]["source_path"] else programs.source_path(mid)
        deps = _deps(str(src), src.stat().st_mtime_ns, frozenset(known), mid) if src.is_file() else \
            {"calls": [], "transfers": [], "copies": []}
        out.append({**m, "line_pct": job[0]["line_pct"] if job else None, "arm_pct": job[0]["arm_pct"] if job else None,
                    "tests": n["t"], "accepted": n["a"], "parity": par,
                    "mutation": {"caught": mut["caught"], "mutants": mut["mutants"]} if mut else None,
                    "translation": bool(translations_for(mid)), **deps})
    if format == "pdf":
        return _pdf(report_pdf.portfolio(out, _eval_results()), "legacyguard-portfolio.pdf")
    return {"programs": out, "note": "Parity and mutation figures are evidence within each program's accepted tests."}


@app.get("/api/modules/{mid}/report")
def report(mid: str, format: str = "json"):
    _module(mid)
    res = _eval_results()
    # eval.py measures each module it was run on; show this module's rows, never another module's
    own = next((m for m in res.get("modules", []) if m["module"] == mid), None)
    if own is not None:
        res["rows"], res["runs"] = own["rows"], [r for r in res["runs"] if r.get("module") == mid]
    elif res.get("modules") or mid != "CBACT04C":
        res["rows"], res["runs"] = [], []
    if programs.BATCH.get(mid) == "region":  # eval.py's first assumption is about the 13 batch programs it measured
        res["assumptions"] = ["CICS, DB2, IMS and MQ are LegacyGuard's stand-in, not the IBM products. The translation uses the same "
                              "stand-in, so parity checks the program, not the stand-in"] \
            + [a for a in res["assumptions"] if not a.startswith("Batch programs only")]
    res["run_log"] = db.query("SELECT run_id, test_id, source, rc, duration_ms, error, created_at FROM runs"
                              " WHERE test_id IN (SELECT id FROM tests WHERE module=?) ORDER BY run_id DESC LIMIT 300",
                              (mid,))
    res["jobs"] = db.query("SELECT * FROM jobs WHERE module=? ORDER BY job_id DESC LIMIT 50", (mid,))
    rev = db.query("SELECT decision, COUNT(*) AS n, AVG(review_seconds) AS secs, SUM(edits) AS edits"
                   " FROM tests WHERE module=? GROUP BY decision", (mid,))
    res["review"] = {r["decision"]: {"count": r["n"], "avg_seconds": r["secs"], "edits": r["edits"]} for r in rev}
    res["gemini_calls"] = db.query("SELECT task, model, COUNT(*) AS calls, SUM(cache_hit) AS cached,"
                                   " SUM(tokens_in) AS tokens_in, SUM(tokens_out) AS tokens_out,"
                                   " SUM(retries) AS retries, SUM(error IS NOT NULL) AS errors"
                                   " FROM gemini_calls GROUP BY task, model")
    last = db.query("SELECT result FROM mutations WHERE module=? ORDER BY rowid DESC LIMIT 1", (mid,))
    res["mutation"] = {**json.loads(last[0]["result"]), "note": MUTATION_NOTE} if last else None
    last = db.query("SELECT result FROM cobol_mutations WHERE module=? ORDER BY rowid DESC LIMIT 1", (mid,))
    res["cobol_mutation"] = json.loads(last[0]["result"]) if last else None
    last = db.query("SELECT result FROM lost_digits WHERE module=? ORDER BY rowid DESC LIMIT 1", (mid,))
    res["lost_digits"] = json.loads(last[0]["result"]) if last else None
    res["available"] = bool(res["rows"])
    if format == "html":
        return HTMLResponse(report_html.render(mid, res))
    if format == "pdf":
        tests = db.query("SELECT id, target_arm, rationale, status, provenance FROM tests"
                         " WHERE module=? AND decision='accepted' ORDER BY id", (mid,))
        for t in tests:
            prov = json.loads(t.pop("provenance") or "{}")
            t["source"], t["model"] = prov.get("source") or "gemini", prov.get("model")
        par = _live_parity(mid) if tests and translations_for(mid) else None
        return _pdf(report_pdf.module(mid, res, tests, par), f"legacyguard-{mid}.pdf")
    return res


# Serve the built web app (Docker/Render). Mounted last so /api routes win.
@app.post("/api/modules/{mid}/understand")
def understand_module(mid: str):
    from engine.understand import understand
    _module(mid)
    try:
        return understand(mid)
    except ValueError as e:
        raise ApiError(400, "invalid_input", str(e)) from e


@app.post("/api/modules/{mid}/translate")
def translate_module(mid: str):
    from engine.staged_translation import translate
    _module(mid)
    try:
        return translate(mid, _parity_cases(mid))
    except ValueError as e:
        raise ApiError(400, "invalid_input", str(e)) from e
    except CompileError as e:
        raise ApiError(400, "compile_error", str(e)) from e
    except subprocess.TimeoutExpired as e:
        raise ApiError(400, "invalid_input", "The original program exceeded its execution timeout.") from e


@app.post("/api/modules/{mid}/test")
def test_module(mid: str, body: dict | None = None):
    from engine.staged_translation import staged_code
    from engine.understand import public_module
    _module(mid)
    body = body or {}
    if set(body) - {"translation_id"}:
        raise ApiError(400, "invalid_input", "Only translation_id is supported.")
    try:
        public_module(mid)
        ident = body.get("translation_id")
        if ident is not None and not isinstance(ident, str):
            raise ValueError("translation_id must be a string.")
        code = staged_code(mid, ident) if ident is not None else None
    except ValueError as e:
        raise ApiError(400, "invalid_input", str(e)) from e
    if any(j["status"] in ("queued", "running") for j in JOBS.values()):
        raise ApiError(409, "invalid_input", "A generation job is already running.")
    job = loop.new_job(mid)
    JOBS[job["job_id"]] = job
    threading.Thread(target=loop.run, args=(job,), kwargs={"quiet": True, "translation_code": code}, daemon=True).start()
    return {"job_id": job["job_id"]}


@app.get("/api/modules/{mid}/baseline-eval")
def baseline_eval(mid: str):
    _module(mid)
    results = _eval_results()
    rows = [r for r in results.get("runs", []) if r.get("module") == mid]
    labels = []
    for t in _module_tests(mid):
        provenance = t["provenance"]
        author = "human" if provenance.get("source") == "engineer" else provenance.get("model") or "deterministic"
        sensitive = t["sensitive"] or any(
            value not in (None, "", 0) and any(part in field.upper() for part in ("ACCT", "ACCOUNT", "CARD"))
            for rows in t.get("inputs", {}).values() if isinstance(rows, list)
            for row in rows if isinstance(row, dict) for field, value in row.items())
        labels.append({"id": t["id"], "author": author, "target_arm": t["target_arm"],
                       "claim_vs_run": "Verified" if t["status"] == "verified" else "Unverified",
                       "sensitive": sensitive})
    staged = db.query("SELECT id,result FROM generated_translations WHERE module=? ORDER BY rowid DESC LIMIT 1", (mid,))
    jobs = db.query("SELECT snapshot FROM jobs WHERE module=? AND snapshot IS NOT NULL ORDER BY rowid DESC LIMIT 1", (mid,))
    return {"module": mid, "available": bool(rows), "generated_at": results.get("generated_at"),
            "runs": rows, "tests": labels,
            "translation": json.loads(staged[0]["result"]) if staged else None,
            "translation_parity": json.loads(jobs[0]["snapshot"]).get("translation_parity") if jobs else None,
            "note": "Stored evaluation results; GET does not run Gemini or GnuCOBOL. Evidence within the tested inputs."}


_DIST = ROOT / "web" / "dist"
if _DIST.is_dir():
    from fastapi.staticfiles import StaticFiles
    app.mount("/", StaticFiles(directory=_DIST, html=True), name="web")
