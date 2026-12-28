"""Run the original on GnuCOBOL and the generated Python on the same inputs, and compare R1 with R2.

Both run through runner/anylang.py and engine/cobol_module.py: never inside the server process, each test in a folder
of its own, with limits on time, memory, processes and output, and without the server's settings or keys.
"""
import ast
import difflib
import os
import re
import shutil
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

from engine import cobol_module
from engine.pipeline import program, store
from engine.pipeline.store import Problem
from runner import anylang
from runner.anylang import LANGS, BuildError, Program
from runner.build import CompileError, cobc_version

POLICIES = {
    "exact": "Printed text, files and exit code, character by character.",
    "lines": "Line by line. Spaces at the end of a line and empty lines at the end do not count.",
    "decimal": "Line by line, with numbers compared by value: 7.50 and 7.5 are the same.",
    "fields": "Lines of the form NAME: value as named fields, every other line as it is.",
    "normalized": "Line by line after the changes you choose: outer spaces, runs of spaces, upper and lower case.",
    "records": "Every output record field by field, with the layout of its copybook. Fields that hold the time of day do not count.",
}
NORMALIZE = {"outer_spaces": str.strip, "runs_of_spaces": lambda l: re.sub(r"\s+", " ", l), "case": str.upper}
MOST_DIFFERENCES = 20
CRASHED = re.compile(r"Traceback \(most recent call last\)|^libcob: error|^attempt to reference unallocated|\bcaught signal\b", re.M | re.I)


# --- what can run here --------------------------------------------------------------------------------------------

def isolation() -> dict:
    """How well a program is shut in on this machine. `safe` is whether the pipeline runs anything at all."""
    if anylang._namespaces():
        return {"level": "namespaces", "safe": True, "text": "Own network, process and file view; a user without rights; limits on time, memory, processes and file size. No network."}
    if anylang._root() and shutil.which("prlimit"):
        return {"level": "separate user", "safe": True, "text": "A user of its own without rights or keys; limits on time, memory, processes and file size. "
                "This server cannot switch the network off for a program, so only bundled programs and code generated for them run unless LG_OWN_CODE=1."}
    weak = os.getenv("LG_WEAK_ISOLATION", "0") == "1"
    return {"level": "limits only", "safe": weak, "text": ("LG_WEAK_ISOLATION=1: programs run as the server's own user, with limits only. For tests and your own machine."
            if weak else "Programs would run as the server's own user, so nothing is run. Start the server as root in its container (the Dockerfile does), or in WSL as root. "
            "To accept limits only on your own machine, set LG_WEAK_ISOLATION=1.")}


def runtimes() -> dict:
    cobc, py = shutil.which("cobc"), anylang.missing_tool("python")
    return {"cobol": {"ready": bool(cobc), "version": cobc_version() if cobc else None, "reason": "" if cobc else "cobc (GnuCOBOL) is not installed on this server."},
            "python": {"ready": not py, "version": "Python 3" if not py else None, "reason": f"{py} is not installed." if py else ""}, "isolation": isolation(),
            "note": "GnuCOBOL runs standalone batch programs. It is not the IBM mainframe: CICS, DB2, IMS, VSAM and JCL behave differently there or are missing."}


NO_WORKER = ("Uploaded programs do not run on this server: it has no isolated worker for other people's code. Reading, rules, review, conversion and documents still work. "
             "To run the tests, start LegacyGuard on your own machine with LG_OWN_CODE=1.")


def may_run(project: dict) -> bool:
    """Bundled programs run everywhere. Somebody's own program, and code written for it, only where the operator allows it."""
    return not project["own"] or anylang.own_code()


def must_run(project: dict) -> None:
    if not may_run(project):
        raise Problem(NO_WORKER, 409, "worker_required")


def _why_blocked(project: dict, side: str) -> tuple[str, str] | None:
    if not may_run(project):
        return "blocked", NO_WORKER
    r = runtimes()
    if project["kind"] == "unsupported":
        return "unsupported", "It uses " + (", ".join(program.analyze(project)["unsupported"]) or "something GnuCOBOL does not have") + ". The pipeline runs standalone batch programs only."
    if not r[side]["ready"]:
        return "blocked", r[side]["reason"]
    return None if r["isolation"]["safe"] else ("blocked", r["isolation"]["text"])


# --- one side ------------------------------------------------------------------------------------------------------

TRACE_FILE = "lg-trace.txt"


class Traced(Program):
    """The original once more, built so that GnuCOBOL notes the number of every line it runs."""

    def __init__(self, source: str, include: dict[str, str]):
        spec = LANGS["cobol"]
        self._traced = spec._replace(build=[spec.build[0], "-ftraceall", *spec.build[1:]],
                                     run=["env", "COB_SET_TRACE=Y", "COB_TRACE_FORMAT=%L", f"COB_TRACE_FILE={TRACE_FILE}", *spec.run])
        super().__init__("cobol", source, include)

    def _build(self) -> None:
        self.spec = self._traced
        super()._build()


def _lines_hit(result: dict) -> list[int]:
    """Takes the note out of the result: it is not something the program wrote."""
    return sorted({int(n) for n in re.findall(r"^\s*(\d+)\s*$", result["files"].pop(TRACE_FILE, ""), re.M)})


def open_original(project: dict):
    """The compiled original; use it with `with`. BuildError or CompileError when GnuCOBOL refuses it."""
    must_run(project)
    if project["kind"] == "records":
        return cobol_module.CobolModule(project["module"], project["source"] if project["own"] else None)
    return Program("cobol", project["source"], program.copybooks(project))


def diagnostics(message: str) -> list[dict]:
    """[{line, text}] from what cobc said, so that the screen can point at the source."""
    return [{"line": int(m[1]), "text": m[2].strip()} for m in re.finditer(r"^[^\s:]+:(\d+):\s*(.+)$", message, re.M)][:30]


def _run(prog, test: dict) -> dict:
    files, t0 = {f["name"]: f["content"] for f in test["input_files"]}, time.perf_counter()
    r = prog.run(test["stdin"], files) if isinstance(prog, Program) else prog.run({"stdin": test["stdin"], "files": files})
    crash = r["exit_code"] is not None and CRASHED.search(r["error"])
    return {"execution_id": "E-" + uuid.uuid4().hex[:12], "status": "timed_out" if r["exit_code"] is None else "runtime_error" if crash else "completed",
            "stdout": r["stdout"], "stderr": r["error"], "exit_code": r["exit_code"], "files": r["files"], "duration_ms": round((time.perf_counter() - t0) * 1000)}


def _all(prog, tests: list[dict]) -> list[dict]:
    with ThreadPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        return list(pool.map(lambda t: _run(prog, t), tests))


def _save(project: dict, runtime: str, body: dict, actor: str, run: str | None) -> dict:
    done = store.add(project["project_id"], "execution", {"runtime": runtime, "source_revision": project["source_revision"], **body}, runtime)
    counts = {}
    for r in body["results"].values():
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    store.emit(project["project_id"], "EXECUTION_COMPLETED" if body["status"] == "completed" else "EXECUTION_FAILED", "execution", runtime, done["version"], actor, run,
               status=body["status"], results=counts, suite=body["test_suite_version"], conversion=body.get("conversion_version"))
    return done


def _begin(project, runtime, suite, actor, run, **more):
    store.emit(project["project_id"], "EXECUTION_STARTED", "execution", runtime, None, actor, run, suite=suite["version"], tests=len(suite["tests"]), **more)


def runnable(suite: dict) -> list[dict]:
    return [t for t in suite["tests"] if t["review_status"] != "rejected"]


def compile_original(project: dict) -> dict:
    """{status, error, diagnostics}"""
    if why := _why_blocked(project, "cobol"):
        return {"status": why[0], "error": why[1], "diagnostics": []}
    try:
        with open_original(project):
            return {"status": "completed", "error": "", "diagnostics": []}
    except (BuildError, CompileError) as e:
        return {"status": "compilation_error", "error": str(e), "diagnostics": diagnostics(str(e))}


def run_original(project: dict, suite: dict, actor: str, run: str | None = None) -> dict:
    """Every test on GnuCOBOL, twice: a program that answers differently the second time cannot be compared with."""
    body = {"test_suite_version": suite["version"], "status": "completed", "error": "", "diagnostics": [], "results": {}}
    _begin(project, "cobol", suite, actor, run)
    if why := _why_blocked(project, "cobol"):
        return _save(project, "cobol", {**body, "status": why[0], "error": why[1]}, actor, run)
    try:
        with open_original(project) as old:
            tests = runnable(suite)
            first = _all(old, tests)
            if project["kind"] == "records":
                second = _all(old, tests)
            else:
                with Traced(project["source"], program.copybooks(project)) as noted:
                    second = _all(noted, tests)
                for a, b in zip(first, second):
                    a["lines_hit"] = _lines_hit(b)
    except (BuildError, CompileError) as e:
        return _save(project, "cobol", {**body, "status": "compilation_error", "error": str(e), "diagnostics": diagnostics(str(e))}, actor, run)
    policy = default_policy(project)
    for t, a, b in zip(tests, first, second):
        body["results"][t["test_id"]] = {**a, "stable": a["status"] == b["status"] and not differences(project, a, b, policy)}
    return _save(project, "cobol", body, actor, run)


def python_problem(code: str) -> str:
    """The syntax error in the code, or nothing. Reads the code; does not run it."""
    try:
        ast.parse(code)
        return ""
    except (SyntaxError, ValueError) as e:
        return f"Line {getattr(e, 'lineno', None)}: {e.args[0]}" if isinstance(e, SyntaxError) else str(e)


def run_python(project: dict, conversion: dict, suite: dict, actor: str, run: str | None = None) -> dict:
    body = {"conversion_version": conversion["version"], "test_suite_version": suite["version"], "status": "completed", "error": "", "diagnostics": [], "results": {}}
    _begin(project, "python", suite, actor, run, conversion=conversion["version"])
    if why := _why_blocked(project, "python"):
        return _save(project, "python", {**body, "status": why[0], "error": why[1]}, actor, run)
    code = conversion["generated_files"][0]["content"]
    if bad := python_problem(code):
        return _save(project, "python", {**body, "status": "compilation_error", "error": bad}, actor, run)
    with Program("python", code) as new:
        tests = runnable(suite)
        body["results"] = {t["test_id"]: r for t, r in zip(tests, _all(new, tests))}
    return _save(project, "python", body, actor, run)


# --- comparing ----------------------------------------------------------------------------------------------------

def default_policy(project: dict) -> dict:
    return {"name": "records" if project["kind"] == "records" else "exact", "options": []}


def check_policy(project: dict, policy) -> dict:
    policy = {"name": policy, "options": []} if isinstance(policy, str) else policy or default_policy(project)
    if not isinstance(policy, dict) or policy.get("name") not in POLICIES or not set(policy.get("options") or []) <= set(NORMALIZE):
        raise Problem(f"Choose a comparison: {', '.join(POLICIES)}. The normalized one takes options: {', '.join(NORMALIZE)}.")
    if (policy["name"] == "records") != (project["kind"] == "records"):
        raise Problem("This program is compared by the fields of its records." if project["kind"] == "records" else "Only a program that works on record files is compared by records.")
    return {"name": policy["name"], "options": sorted(policy.get("options") or [])}


def _numbers(line: str) -> str:
    def plain(m):
        n = Decimal(m[0]).normalize()
        return f"{n if n else 0:f}"
    return re.sub(r"(?<![\w.])[+-]?\d+(?:\.\d+)?(?![\w.])", plain, re.sub(r"\s+", " ", line.strip()))


def _prepare(text: str, policy: dict) -> list[str]:
    name = policy["name"]
    if name == "exact":
        return text.split("\n")
    lines = [l.rstrip() for l in text.replace("\r\n", "\n").rstrip().split("\n")]
    if name == "decimal":
        return [_numbers(l) for l in lines]
    for o in policy["options"] if name == "normalized" else ():
        lines = [NORMALIZE[o](l) for l in lines]
    return lines


def label(line: str | None) -> str | None:
    """NAME of a line that reads NAME: value or NAME = value."""
    m = re.match(r"\s*([A-Za-z][\w -]{0,38}?)\s*[:=]", line or "")
    return m[1] if m else None


def _text_differences(where: str, a: str, b: str, policy: dict) -> list[dict]:
    x, y, out = _prepare(a, policy), _prepare(b, policy), []
    if policy["name"] == "fields":
        fx, fy = ({label(l): l.split(":" if ":" in l else "=", 1)[1].strip() for l in side if label(l)} for side in (x, y))
        for k in dict.fromkeys([*fx, *fy]):
            if fx.get(k) != fy.get(k):
                out.append({"where": where, "line": None, "field": k, "expected": fx.get(k, "(not printed)"), "actual": fy.get(k, "(not printed)")})
        x, y = ([l for l in side if not label(l)] for side in (x, y))
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, x, y, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        for k in range(max(i2 - i1, j2 - j1)):
            l, r = x[i1 + k] if i1 + k < i2 else None, y[j1 + k] if j1 + k < j2 else None
            out.append({"where": where, "line": i1 + k + 1, "field": label(l) or label(r), "expected": "(no line)" if l is None else l[:500], "actual": "(no line)" if r is None else r[:500]})
    return out


def differences(project: dict, a: dict, b: dict, policy: dict) -> list[dict]:
    """Everything that differs between two finished runs: [{where, line, field, expected, actual}], at most 20."""
    if policy["name"] == "records":
        m = cobol_module.CobolModule.__new__(cobol_module.CobolModule)  # its comparison needs only the program's name
        m.mid = project["module"]
        d = m.difference(*({"stdout": r["stdout"], "files": r["files"], "exit_code": r["exit_code"], "error": r["stderr"]} for r in (a, b)))
        return [{"field": None, **d}] if d else []
    out = _text_differences("output", a["stdout"], b["stdout"], policy)
    for n in sorted(a["files"].keys() | b["files"].keys()):
        if n in a["files"] and n in b["files"]:
            out += _text_differences(n, a["files"][n], b["files"][n], policy)
        else:
            out.append({"where": n, "line": None, "field": None, "expected": "written" if n in a["files"] else "not written", "actual": "written" if n in b["files"] else "not written"})
    if a["exit_code"] != b["exit_code"]:
        out.append({"where": "exit code", "line": None, "field": None, "expected": str(a["exit_code"]), "actual": str(b["exit_code"])})
    return out[:MOST_DIFFERENCES]


NOT_RUN = {"execution_id": "", "status": "not_run", "stdout": "", "stderr": "", "exit_code": None, "files": {}, "duration_ms": 0, "lines_hit": []}


def compare(project: dict, test: dict, cobol: dict, python: dict, policy: dict) -> tuple[str, list[dict], dict, dict]:
    """(comparison status, differences, R1, R2) of one test from the two stored executions."""
    a, b = (e["results"].get(test["test_id"], {**NOT_RUN, "status": e["status"] if e["status"] != "completed" else "not_run", "stderr": e["error"]}) for e in (cobol, python))
    for side in (cobol, python):
        if side["status"] != "completed":
            return side["status"], [], a, b
    if a["status"] != "completed":
        return a["status"], [], a, b  # the original itself did not finish: nothing to compare with
    if not a["stable"]:
        return "inconclusive", [], a, b
    if b["status"] != "completed":
        return b["status"] if b["status"] != "not_run" else "blocked", [], a, b
    d = differences(project, a, b, policy)
    return "failed" if d else "passed", d, a, b


def metrics(tests: list[dict], suite: dict, rules: list[dict]) -> dict:
    """Counts first, then percentages; a percentage is null when there is nothing to divide by."""
    n = {s: sum(t["comparison_status"] == s for t in tests) for s in ("passed", "failed", "compilation_error", "runtime_error", "timed_out", "unsupported", "blocked", "inconclusive")}
    ran = [t for t in tests if t["cobol_execution"]["status"] not in ("not_run", "blocked", "unsupported", "compilation_error")
           and t["python_execution"]["status"] not in ("not_run", "blocked", "unsupported", "compilation_error")]
    comparable, total = n["passed"] + n["failed"], len(suite["tests"])
    applicable = {r["rule_id"] for r in rules if r["review_status"] != "rejected"}
    tested = applicable & {i for t in ran for i in t["business_rule_ids"]}
    pct = lambda a, b: round(100 * a / b, 1) if b else None
    return {"total": total, "executed": len(ran), "comparable": comparable, "passed": n["passed"], "failed": n["failed"],
            "execution_errors": n["compilation_error"] + n["runtime_error"] + n["timed_out"], "unsupported": n["unsupported"], "blocked": n["blocked"], "inconclusive": n["inconclusive"],
            "rules": len(applicable), "rules_tested": len(tested), "untested_rules": sorted(applicable - tested),
            "parity_pct": pct(comparable and n["passed"], comparable), "execution_pct": pct(len(ran), total), "rule_pct": pct(len(tested), len(applicable)),
            "all_match": bool(tests) and n["passed"] == len(tests)}
