"""Business rules as the pipeline sees them, and their review.

Person 1's service owns extraction and review. While it is not connected, a project can hold rules that an engineer
writes here, and the demonstration program brings three rules of its own, labelled as such. Once it is connected, its
rules are the only ones used, and a review given here is written there.
"""
import json

from pydantic import ValidationError

from engine.pipeline import knowledge, store
from engine.pipeline.contracts import BusinessRule
from engine.pipeline.store import Problem
from runner.paths import SAMPLES

FIXTURE = SAMPLES / "pipeline" / "withdraw_rules.json"
DECISIONS = {"approved": "RULE_APPROVED", "rejected": "RULE_REJECTED", "needs_clarification": "RULE_QUESTIONED"}


def person(name) -> str:
    """The reviewer's name as they gave it. With sign-in on, api/signin.py has already put the signed-in reviewer's ID here."""
    name = " ".join(str(name or "").split())
    if not 2 <= len(name) <= 80:
        raise Problem("Give the name of the engineer who decides.")
    return name


def _lines(files: list[dict], ref: dict) -> list[str] | None:
    f = next((f for f in files if f["file_id"] == ref["file_id"]), None)
    return f and [l.rstrip() for l in f["content"].split("\n")[ref["start_line"] - 1:ref["end_line"]]]


def _still_fits(project: dict, rule: dict) -> bool:
    """Whether the source lines behind a rule read as they did when it was written."""
    then = next((r for r in store.versions(project["project_id"], "source") if r["source_revision"] == rule["source_revision"]), None)
    return bool(then) and all(_lines(then["files"], s) == _lines(project["files"], s) for s in rule["source_refs"])


def listing(project: dict) -> dict:
    """{rules, origin, warnings}. A rule whose source lines changed since is up for review again."""
    pid, rev = project["project_id"], project["source_revision"]
    if knowledge.connected():
        try:
            return {"rules": [r.model_dump() for r in knowledge.rules(pid, rev)], "origin": "knowledge service", "warnings": []}
        except (knowledge.Unavailable, ValidationError) as e:
            return {"rules": [], "origin": "knowledge service", "warnings": [str(e)[:500]]}
    latest: dict[str, dict] = {}
    for v in store.versions(pid, "rule"):
        latest[v["rule"]["rule_id"]] = v
    out, warnings = [], []
    for v in latest.values():
        r = dict(v["rule"])
        if r["source_revision"] != rev and r["review_status"] != "rejected" and not _still_fits(project, r):
            r |= {"review_status": "pending", "evidence_status": "source changed"}
            warnings.append(f"The source lines of {r['rule_id']} changed. It needs a new review.")
        out.append(r)
    origin = "demonstration rules" if any(v["origin"] == "demonstration" for v in latest.values()) else "written by an engineer" if out else "none"
    return {"rules": sorted(out, key=lambda r: r["rule_id"]), "origin": origin, "warnings": warnings + ([] if out else [knowledge.WHY_NOT])}


def key(rules: list[dict]) -> str:
    """Changes whenever the rules a conversion may rely on change."""
    return store.short_hash(sorted((r["rule_id"], r["version"]) for r in rules if r["review_status"] == "approved"))


def _theirs():
    """The service when it keeps the rules and takes reviews; None when they are kept here."""
    if not knowledge.takes_reviews():
        raise Problem("The knowledge service keeps the rules now. Review them on its screen.", 409)
    return knowledge.service()


def _one(project: dict, rid: str | None) -> dict:
    rules = listing(project)["rules"]
    return next((r for r in rules if r["rule_id"] == rid), None) if rid else rules[-1]


def add(project: dict, body: dict, actor: str, origin: str = "engineer", run: str | None = None) -> dict:
    """Write a rule, or a new version of one. Either way it starts as pending."""
    if s := _theirs():
        if body.get("rule_id"):
            s.edit(project, body["rule_id"], body, actor)
        else:
            try:
                ref = body["source_refs"][0]
                s.add(project, {k: str(body.get(k) or "").strip() for k in ("title", "condition", "action", "else_action", "description")},
                      {"file_name": ref.get("file_name") or project["files"][0]["file_name"], "start_line": int(ref["start_line"]), "end_line": int(ref["end_line"])}, actor)
            except (KeyError, IndexError, TypeError, ValueError) as e:
                if isinstance(e, Problem):
                    raise
                raise Problem("A rule needs the source lines it comes from.") from None
        return _one(project, body.get("rule_id"))
    pid = project["project_id"]
    have = {v["rule"]["rule_id"]: v["rule"] for v in store.versions(pid, "rule")}
    rid = body.get("rule_id") or f"BR-{max((int(i[3:]) for i in have if i[3:].isdigit()), default=0) + 1:03d}"
    names = {f["file_name"]: f["file_id"] for f in project["files"]}
    total = {f["file_id"]: len(f["content"].split("\n")) for f in project["files"]}
    try:
        refs = [{"file_id": names[s.get("file_name") or project["files"][0]["file_name"]], "file_name": s.get("file_name") or project["files"][0]["file_name"],
                 "start_line": s["start_line"], "end_line": s["end_line"]} for s in body.get("source_refs", [])]
        rule = BusinessRule(**{**{k: v for k, v in body.items() if k in BusinessRule.model_fields}, "rule_id": rid, "project_id": pid, "source_revision": project["source_revision"],
                               "version": have[rid]["version"] + 1 if rid in have else 1, "source_refs": refs, "review_status": "pending", "reviewer_id": None, "reviewed_at": None}).model_dump()
    except (ValidationError, KeyError, TypeError, AttributeError) as e:
        raise Problem(f"That is not a complete rule: {str(e)[:300]}") from None
    if not refs or any(not 1 <= s["start_line"] <= s["end_line"] <= total[s["file_id"]] for s in refs):
        raise Problem("A rule needs the source lines it comes from, inside the file.")
    store.add(pid, "rule", {"rule": rule, "origin": origin}, rid)
    store.emit(pid, "RULE_EDITED" if rid in have else "RULE_EXTRACTED" if origin == "demonstration" else "RULE_CREATED", "business_rule", rid, rule["version"], actor, run, origin=origin,
               **({"before": {k: have[rid][k] for k in ("title", "condition", "action", "else_action", "review_status")}} if rid in have else {}))
    return rule


def add_fixture(project: dict, run: str | None = None) -> int:
    data = json.loads(FIXTURE.read_text(encoding="utf8"))
    for r in data["rules"]:
        add(project, r, "system", "demonstration", run)
    return len(data["rules"])


def review(project: dict, rid: str, status: str, actor: str, comment: str = "") -> dict:
    theirs = _theirs()
    if status not in DECISIONS:
        raise Problem(f"A review ends in one of: {', '.join(DECISIONS)}.")
    actor = person(actor)
    if theirs:
        theirs.review(project, rid, status, actor, comment[:1000])
        return _one(project, rid)
    now = next((r for r in listing(project)["rules"] if r["rule_id"] == rid), None)
    if not now:
        raise Problem(f"There is no rule {rid[:40]}.", 404, "not_found")
    origin = store.latest(project["project_id"], "rule", rid)["origin"]
    if now["source_revision"] != project["source_revision"]:  # looked at again, on the source as it is now
        now |= {"source_revision": project["source_revision"], "evidence_status": "supported"}
    rule = {**now, "review_status": status, "reviewer_id": actor, "reviewed_at": store.now()}
    store.add(project["project_id"], "rule", {"rule": rule, "origin": origin, "comment": comment[:1000]}, rid)
    store.emit(project["project_id"], DECISIONS[status], "business_rule", rid, rule["version"], actor, comment=comment[:1000], identity="stated, not signed in", before=now["review_status"])
    return rule
