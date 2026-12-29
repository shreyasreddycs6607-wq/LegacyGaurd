"""The state of a project, the comparison of both programs, regression, verified fixes and the final decision.

What is out of date is worked out here: every result keeps the versions it was made from, and those are compared with
the versions that count now.
"""
import random

from engine import accounts, translate
from engine.pipeline import convert, diagnose, execute, knowledge, program, rules as rulebook, store, testgen
from engine.pipeline.store import Problem

NOTE = "Evidence within the tested inputs. Inputs outside them were not checked."
FRESH = 24


# --- versions that count now --------------------------------------------------------------------------------------

def basis(project: dict, rules: list[dict] | None = None, conversion: dict | None = None) -> dict:
    """The versions that count now: {source_revision, rules, conversion, suite}."""
    pid = project["project_id"]
    conversion = conversion or convert.current(pid)
    suite = testgen.suite(pid)
    return {"source_revision": project["source_revision"], "rules": rulebook.key(rulebook.listing(project)["rules"] if rules is None else rules),
            "conversion": conversion and conversion["version"], "suite": suite and suite["version"]}


WHAT = {"source_revision": "the COBOL source", "rules": "the approved rules", "conversion": "the converted code", "suite": "the tests", "parity": "the comparison", "approval": "the final decision"}


def changed(then: dict, now: dict) -> list[str]:
    """What changed since, in words. Empty when a result still counts."""
    return [WHAT[k] for k, v in then.items() if now.get(k) != v]


def latest_parity(project: dict, now: dict | None = None) -> dict | None:
    """The newest comparison of the code that counts, with `stale`: what changed since."""
    pid, now = project["project_id"], now or basis(project)
    p = next((p for p in reversed(store.versions(pid, "parity")) if p["basis"]["conversion"] == now["conversion"]), None) or store.latest(pid, "parity")
    return p and {**p, "stale": changed(p["basis"], now)}


# --- comparing ----------------------------------------------------------------------------------------------------

def tests_for(project: dict) -> dict:
    suite = testgen.suite(project["project_id"])
    if not suite or not execute.runnable(suite):
        raise Problem("There are no tests yet. Generate them first.")
    return suite


def original(project: dict, suite: dict, actor: str = "system", run: str | None = None, again: bool = False) -> dict:
    """The original on this suite; an earlier run of the same source and suite is used again."""
    e = store.latest(project["project_id"], "execution", "cobol")
    if e and not again and e["source_revision"] == project["source_revision"] and e["test_suite_version"] == suite["version"] and e["status"] == "completed":
        return e
    return execute.run_original(project, suite, actor, run)


def translated(project: dict, conversion: dict, suite: dict, actor: str = "system", run: str | None = None, again: bool = False) -> dict:
    for e in reversed([] if again else store.versions(project["project_id"], "execution", "python")):
        if e["source_revision"] == project["source_revision"] and e["test_suite_version"] == suite["version"] and e["conversion_version"] == conversion["version"] and e["status"] == "completed":
            return e
    return execute.run_python(project, conversion, suite, actor, run)


def parity(project: dict, version: int | None = None, policy=None, actor: str = "system", run: str | None = None, again: bool = False) -> dict:
    """Compare R1, the original's results, with R2, the generated program's, test by test."""
    pid, conversion, suite = project["project_id"], convert.get(project["project_id"], version), tests_for(project)
    policy = execute.check_policy(project, policy)
    if conversion["source_revision"] != project["source_revision"]:
        raise Problem("This version was converted from an older source. Convert the current source first.")
    rules = rulebook.listing(project)["rules"]
    base = basis(project, rules, conversion)
    if not again and (old := next((p for p in reversed(store.versions(pid, "parity")) if p["basis"] == base and p["policy"] == policy), None)):
        return {**old, "stale": []}
    r1, r2 = original(project, suite, actor, run, again), translated(project, conversion, suite, actor, run, again)
    tests = []
    for t in execute.runnable(suite):
        status, diffs, a, b = execute.compare(project, t, r1, r2, policy)
        side = lambda r: {k: r[k] for k in ("execution_id", "status", "stdout", "stderr", "exit_code")}
        ran = testgen.rule_ids(rules, a.get("lines_hit") or [])
        tests.append({"test_id": t["test_id"], "project_id": pid, "source_revision": project["source_revision"], "conversion_id": conversion["conversion_id"], "conversion_version": conversion["version"],
                      "test_suite_version": suite["version"], "business_rule_ids": ran if a.get("lines_hit") else t["business_rule_ids"], "category": t["category"],
                      "input_data": t["input_data"], "cobol_execution": side(a), "python_execution": side(b), "comparison_status": status, "differences": diffs, "comparison_policy": policy["name"],
                      "title": t["title"], "stdin": t["stdin"], "input_files": t["input_files"], "files": {"cobol": a["files"], "python": b["files"]}, "lines_hit": a.get("lines_hit") or [],
                      "duration_ms": {"cobol": a["duration_ms"], "python": b["duration_ms"]},
                      "engineer_expected": None if t["expected_output"] is None else {"text": t["expected_output"], "original_agrees": execute._prepare(t["expected_output"], {"name": "lines"}) == execute._prepare(a["stdout"], {"name": "lines"})}})
    m = execute.metrics(tests, suite, rules)
    p = store.add(pid, "parity", {"basis": base, "policy": policy, "policy_text": execute.POLICIES[policy["name"]], "tests": tests, "metrics": m, "note": NOTE,
                                  "errors": [{"runtime": r["runtime"], "status": r["status"], "text": r["error"], "diagnostics": r["diagnostics"]} for r in (r1, r2) if r["error"]]})
    store.emit(pid, "PARITY_PASSED" if m["all_match"] else "PARITY_FAILED", "parity", "parity", p["version"], actor, run, conversion=conversion["version"], suite=suite["version"],
               passed=m["passed"], comparable=m["comparable"], total=m["total"], policy=policy["name"])
    record_fix(project, conversion, p, run)
    tell(project)
    return {**p, "stale": []}


def regression(project: dict, actor: str = "system", run: str | None = None) -> dict:
    """Both programs on new inputs that no test holds. What differs joins the suite for good, and everything runs again."""
    pid, conversion, suite = project["project_id"], convert.get(project["project_id"], None), tests_for(project)
    policy, seed = execute.default_policy(project), random.randrange(10 ** 6)
    plain = [{"why": t["title"], "stdin": t["stdin"], "files": {f["name"]: f["content"] for f in t["input_files"]}} for t in execute.runnable(suite)]
    if why := execute._why_blocked(project, "cobol") or execute._why_blocked(project, "python"):
        raise Problem(why[1])
    with execute.open_original(project) as old, execute.Program("python", conversion["generated_files"][0]["content"]) as new:
        fresh = translate.new_inputs(plain, FRESH, seed) if project["kind"] == "console" else old.new_inputs(plain, FRESH, seed)
        tests = [{"title": "Found by regression: " + t["why"], "category": "regression", "business_rule_ids": [], "input_data": {}, "stdin": t["stdin"], "input_files": [{"name": n, "content": c} for n, c in t["files"].items()],
                  "expected_output": None, "expected_output_source": None, "created_by": "regression", "review_status": "pending"} for t in fresh]
        first, second, theirs = execute._all(old, tests), execute._all(old, tests), execute._all(new, tests)
    good = [(t, a, b) for t, a, again, b in zip(tests, first, second, theirs) if a["status"] == again["status"] == "completed" and not execute.differences(project, a, again, policy)]
    wrong = [t for t, a, b in good if b["status"] != "completed" or execute.differences(project, a, b, policy)]
    if wrong:
        kept = suite["tests"][:testgen.MOST - 4]  # room for what was found
        testgen.save(pid, kept + wrong[:4], actor, f"{len(wrong)} new inputs gave a difference", run)
    r = store.add(pid, "regression", {"basis": basis(project), "run": len(good), "passed": len(good) - len(wrong), "added": len(wrong[:4]), "seed": seed, "note": NOTE})
    store.emit(pid, "REGRESSION_COMPLETED", "regression", "regression", r["version"], actor, run, run_inputs=len(good), passed=r["passed"], added=r["added"], conversion=conversion["version"])
    return r


# --- failures and fixes -------------------------------------------------------------------------------------------

def failures(project: dict, version: int | None = None, only: list[str] | None = None) -> tuple[dict, dict, list[dict]]:
    """(conversion, its newest comparison, a diagnosis of every test that did not pass)"""
    pid, conversion = project["project_id"], convert.get(project["project_id"], version)
    p = next((p for p in reversed(store.versions(pid, "parity")) if p["basis"]["conversion"] == conversion["version"]), None)
    if not p:
        raise Problem(f"Version {conversion['version']} was not compared yet. Run the comparison first.")
    rules, tests = rulebook.listing(project)["rules"], {t["test_id"]: t for v in store.versions(pid, "suite") for t in v["tests"]}
    bad = [t for t in p["tests"] if t["comparison_status"] not in ("passed", "inconclusive") and (not only or t["test_id"] in only)]
    return conversion, p, [diagnose.one(project, conversion, tests[t["test_id"]], t, rules) for t in bad]


def regenerate(project: dict, version: int | None, instructions: str, actor: str, only: list[str] | None = None, log=lambda m: None) -> dict:
    conversion, p, found = failures(project, version, only)
    if not found and not instructions:
        raise Problem("Nothing differs in this version. Say what should change.")
    by = {t["test_id"]: t for t in p["tests"]}
    text = diagnose.as_text(found, by, by)
    store.emit(project["project_id"], "CORRECTION_SUGGESTED", "conversion", conversion["conversion_id"], conversion["version"], actor, tests=[d["test_id"] for d in found], instructions=instructions[:1000])
    return convert.regenerate(project, conversion, text or "Every test matches. The engineer asks for a change.", instructions, actor, log)


def record_fix(project: dict, conversion: dict, p: dict, run: str | None = None) -> dict | None:
    """Keep a correction that an engineer accepted and every test confirms: once, and in the knowledge repository too."""
    pid = project["project_id"]
    if not conversion["parent_version"] or not p["metrics"]["all_match"] or convert.state(pid, conversion) != "accepted" or store.latest(pid, "fix", f"FIX-{conversion['version']}"):
        return None
    before = next((x for x in reversed(store.versions(pid, "parity")) if x["basis"]["conversion"] == conversion["parent_version"] and not x["metrics"]["all_match"]), None)
    if not before:
        return None
    _, _, found = failures(project, conversion["parent_version"])
    d, decision = found[0] if found else None, store.latest(pid, "conversion_decision", str(conversion["version"]))
    if not d:
        return None
    fix = store.add(pid, "fix", {"verified": True, "category": d["category"], "failure": {"tests": [x["test_id"] for x in found], "observed": d["observed"][:3], "suspected_cause": d["suspected_cause"]},
                                 "rule_ids": sorted({r["rule_id"] for x in found for r in x["rules"]}), "correction": conversion["instructions"] or next(iter(conversion["notes"]), d["suggested_correction"]),
                                 "change": convert.changes(convert.get(pid, conversion["parent_version"]), conversion)[:6000], "supporting_source": d["cobol_evidence"],
                                 "regression": {k: p["metrics"][k] for k in ("total", "passed")}, "approved_by": decision and decision["actor"], "project_id": pid, "source_revision": project["source_revision"],
                                 "conversion_versions": [conversion["parent_version"], conversion["version"]]}, f"FIX-{conversion['version']}")
    store.emit(pid, "CORRECTION_VERIFIED", "fix", fix["artifact_id"], fix["version"], "system", run, category=d["category"], conversion=conversion["version"])
    share_fixes(project, run)
    return fix


def tell(project: dict) -> bool:
    """Tell the knowledge service which code, tests and fixes count now. False when there is nothing to tell or nobody to hear it."""
    pid, now, c = project["project_id"], basis(project), convert.current(project["project_id"])
    p = latest_parity(project, now)
    if not knowledge.connected() or not c or not p or p["stale"]:
        return False
    code, main = c["generated_files"][0], project["files"][0]["file_name"]
    fixes = [f for f in store.versions(pid, "fix") if f["verified"] and f["approved_by"] and f["source_revision"] == project["source_revision"]]
    at = lambda f: [e["line"] for e in f["supporting_source"]] or [1]
    try:
        knowledge.ask("results", project, {
            "conversion_id": c["conversion_id"], "conversion_version": c["version"], "test_suite_version": p["basis"]["suite"],
            "rule_mappings": convert.mappings(project, code["content"], rulebook.listing(project)["rules"], code["file_name"])[0],
            "tests": [{k: t[k] for k in ("test_id", "conversion_id", "conversion_version", "test_suite_version", "business_rule_ids", "comparison_status", "differences")} for t in p["tests"]],
            "artifacts": [{"id": f"{pid}:{f['artifact_id']}", "version": f["version"], "document_type": "verified_fix", "content": f"{f['category']}. {f['failure']['suspected_cause']} Correction: {f['correction']}",
                           "file_id": main, "start_line": min(at(f)), "end_line": max(at(f)), "verified": True} for f in fixes],
            "conversion_failures": int(any(e["runtime"] == "python" for e in p["errors"])), "parity_failures": p["metrics"]["failed"]})
    except knowledge.Unavailable:
        return False  # its stages say what is wrong with the service
    return True


def share_fixes(project: dict, run: str | None = None) -> dict:
    """Hand verified fixes to Person 1's repository. {shared, waiting, reason}"""
    pid, waiting, reason = project["project_id"], 0, ""
    for f in store.versions(pid, "fix"):
        if store.latest(pid, "fix_shared", f["artifact_id"]):
            continue
        try:
            knowledge.ask("ingest", pid, {"document_type": "verified_fix", "approval_status": "approved" if f["approved_by"] else None, **f})
            store.add(pid, "fix_shared", {}, f["artifact_id"])
            store.emit(pid, "KNOWLEDGE_UPDATED", "fix", f["artifact_id"], f["version"], "system", run)
        except knowledge.Unavailable as e:
            waiting, reason = waiting + 1, str(e)
    return {"shared": len({s["artifact_id"] for s in store.versions(pid, "fix_shared")}), "waiting": waiting, "reason": reason}


# --- the final decision -------------------------------------------------------------------------------------------

def readiness(project: dict) -> dict:
    """What an engineer should know before deciding. `blocking` stops an approval; `open` must be acknowledged."""
    pid, listed, a = project["project_id"], rulebook.listing(project), program.analyze(project)
    rules, now, c = listed["rules"], basis(project), convert.current(pid)
    p, blocking, open_ = latest_parity(project, now), [], []
    count = lambda *s: sum(r["review_status"] in s for r in rules)
    if not c:
        blocking.append("There is no converted code.")
    elif why := changed({"source_revision": c["source_revision"], "rules": c["rules_key"]}, now):
        blocking.append(f"The converted code is out of date: {' and '.join(why)} changed.")
    if not p:
        blocking.append("The two programs were not compared.")
    elif p["stale"]:
        blocking.append(f"The comparison is out of date: {' and '.join(p['stale'])} changed.")
    else:
        m = p["metrics"]
        if not m["all_match"]:
            blocking.append(f"{m['passed']} of {m['total']} tests match: {m['failed']} differ, {m['execution_errors']} stopped with an error, {m['blocked'] + m['unsupported']} could not run, {m['inconclusive']} could not be decided.")
        if m["untested_rules"]:
            open_.append(f"No test reaches {', '.join(m['untested_rules'])}.")
        wrong = [t["test_id"] for t in p["tests"] if t["engineer_expected"] and not t["engineer_expected"]["original_agrees"]]
        if wrong:
            open_.append(f"The original does not do what the engineer expected in {', '.join(wrong)}.")
        if p["policy"]["name"] not in ("exact", "records"):
            open_.append(f"The comparison was not exact: {p['policy_text']}")
    if c and c["origin"] == "planted_bug":
        blocking.append("The code is a testing fixture with a planted mistake.")
    if a["unsupported"]:
        blocking.append(f"The program uses {', '.join(a['unsupported'])}, which cannot run here.")
    if n := count("pending", "needs_clarification"):
        blocking.append(f"{n} business rules are not decided yet.")
    if not rules:
        open_.append("No business rules were recorded for this program.")
    if n := count("rejected"):
        open_.append(f"{n} business rules were rejected.")
    r = store.latest(pid, "regression")
    if not r or changed(r["basis"], now):
        open_.append("New inputs were not tried on this version.")
    if a["unresolved"]:
        open_.append(f"Missing: {', '.join(a['unresolved'])}.")
    if c and c["warnings"]:
        open_.append(f"{len(c['warnings'])} warnings about the converted code.")
    try:
        risk = knowledge.ask("assess", project)
    except knowledge.Unavailable as e:
        risk = None
        open_.append(f"No risk assessment. {e}")
    if risk and (risk.get("risk_assessment") or {}).get("level") == "high":
        open_.append("The knowledge service rates this program as high risk.")
    last = decision(project, now)
    return {"basis": now, "conversion_version": now["conversion"], "metrics": p and p["metrics"], "rules": {"approved": count("approved"), "pending": count("pending", "needs_clarification"), "rejected": count("rejected"), "origin": listed["origin"]},
            "risk": risk, "blocking": blocking, "open": open_, "decision": last, "limits": [NOTE, "GnuCOBOL is not the IBM mainframe. Compare with the mainframe's own output before going live.",
                                                                                          "The ID on a decision comes from sign-in. Accounts are made on this server; nobody checks who holds one." if accounts.on() else "Sign-in is off on this server: the name of who decides is as stated."]}


def decision(project: dict, now: dict | None = None) -> dict | None:
    """The last decision, with `valid`: whether it still speaks about the versions that count now."""
    d = store.latest(project["project_id"], "approval")
    if not d:
        return None
    why = changed(d["basis"], now or basis(project))
    return {**d, "valid": not why, "changed": why}


def decide(project: dict, verdict: str, actor: str, comment: str = "", acknowledge: bool = False) -> dict:
    kinds = {"approved": "FINAL_APPROVAL_GRANTED", "rejected": "FINAL_APPROVAL_REJECTED", "changes_requested": "CHANGES_REQUESTED"}
    if verdict not in kinds:
        raise Problem(f"The decision is one of: {', '.join(kinds)}.")
    actor, ready = rulebook.person(actor), readiness(project)
    if verdict == "approved" and ready["blocking"]:
        raise Problem("This version cannot be approved yet. " + " ".join(ready["blocking"]), 409)
    if verdict == "approved" and ready["open"] and not acknowledge:
        raise Problem("Confirm that you read the open points first: " + " ".join(ready["open"]), 409)
    if verdict != "approved" and not comment.strip():
        raise Problem("Say what has to change.")
    parity_ = latest_parity(project, ready["basis"])
    d = store.add(project["project_id"], "approval", {"decision": verdict, "basis": ready["basis"], "parity_version": parity_ and parity_["version"], "actor": actor, "comment": comment[:2000],
                                                      "open_points": ready["open"], "metrics": ready["metrics"]})
    store.emit(project["project_id"], kinds[verdict], "approval", "approval", d["version"], actor, comment=comment[:2000], open_points=ready["open"], identity="stated, not signed in", **{"basis": ready["basis"]})
    return decision(project)
