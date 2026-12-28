"""Additive project routes. No changes to module or translation contracts."""

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from fastapi import Path as Param
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from engine import modules
from engine.knowledge import policies, retrieval
from engine.knowledge import service as svc

router = APIRouter(prefix="/api/projects/{project_id}", tags=["Knowledge"])
Project = Annotated[str, Param(pattern=r"^[\w.-]{1,100}$")]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
Status = Literal["pending", "approved", "rejected", "needs_clarification"]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Analyze(Body):
    files: dict[str, str] | None = None
    reviewer_id: Text = "local"


class Scope(Body):
    source_revision: Text


class Query(Scope):
    query: Text
    mode: Literal["hybrid", "bm25", "semantic"] = "hybrid"
    top_k: int = Field(default=5, ge=1, le=50)
    document_types: list[str] = []
    approved_only: bool = False


class Change(Scope):
    reviewer_id: Text
    version: int = Field(ge=1)
    decision: Literal["approved", "rejected", "needs_clarification", "comment", "scenario", "edit"]
    explanation: Text
    changes: dict[
        Literal["title", "description", "condition", "action", "else_action", "business_process"], Text
    ] = {}


class Document(Scope):
    reviewer_id: Text
    document_type: Literal[
        "documentation", "terminology", "lesson", "workflow", "test_case", "business_rule"
    ]
    content: Text
    file_id: Text
    start_line: int
    end_line: int
    approved: bool = False
    id: str | None = None
    version: int | None = None


class Policy(Scope):
    reviewer_id: Text
    name: Annotated[str, StringConstraints(pattern=r"^[\w .-]{1,100}$")]
    content: Annotated[str, StringConstraints(min_length=1, max_length=50_000)]


class PolicyDecision(Scope):
    reviewer_id: Text
    check_id: Text
    decision: Literal["preserve", "change", "clarify"]
    reason: Text


class Output(BaseModel):
    model_config = ConfigDict(extra="allow")


class Rule(Output):
    project_id: str
    source_revision: str
    version: int
    rule_id: str
    description: str
    condition: str
    action: str
    else_action: str
    source_refs: list[dict]
    review_status: Status
    review_priority: str


class Analysis(Output):
    project_id: str
    source_revision: str
    analysis_id: str
    static_analysis: dict
    domain: dict
    risk_assessment: dict
    rules: list[Rule]
    files: dict[str, str]


class Context(Output):
    approved_rules: list[Rule]
    pending_rules: list[Rule]
    rejected_rules: list[Rule]
    review_complete: bool


class Results(Output):
    results: list[dict]
    warnings: list[str]


def current(p, rev=None):
    with svc.session(True) as c:
        s = svc.read(c, p, rev)
        if svc.bridge.port or s["integration"] == "connected":
            svc.save(c, s)
    s["audit"] = svc.flush(p)
    return s


@router.post("/analyze")
def analyze(project_id: Project, body: Analyze) -> Analysis:
    files = body.files
    if files is None:
        m = modules.get(project_id)
        if not m or not Path(m["source_path"]).is_file():
            raise HTTPException(404, "Module source unavailable")
        f = Path(m["source_path"])
        files = {f.name: f.read_text(errors="replace")}
        books = {x.stem.upper(): x for x in Path(m["copy_dir"]).glob("*") if x.is_file()}
        queue = list(files.values())
        while queue:
            for tok in re.findall(r"""\bCOPY\s+['"]?([\w-]+)""", queue.pop(), re.I):
                book = books.get(tok.upper())
                if book and book.name not in files:
                    files[book.name] = book.read_text(errors="replace")
                    queue.append(files[book.name])
    if (
        not files
        or len(files) > 100
        or sum(map(len, files.values())) > 1_000_000
        or any(
            not re.fullmatch(r"[\w .-]{1,160}", f) or not t.strip() or "\x00" in t
            for f, t in files.items()
        )
    ):
        raise HTTPException(400, "Provide up to 100 nonempty text files totaling at most 1M characters")
    svc.analyze(project_id, files, body.reviewer_id)
    return current(project_id)


@router.get("/analysis")
def analysis(project_id: Project) -> Analysis:
    return current(project_id)


@router.get("/risk")
def risk(project_id: Project) -> dict:
    return current(project_id)["risk_assessment"]


@router.get("/dependencies")
def dependencies(project_id: Project) -> dict:
    return current(project_id)["static_analysis"]


@router.get("/business-rules")
def rules(project_id: Project) -> list[Rule]:
    return current(project_id)["rules"]


@router.get("/approved-context")
@router.get("/business-model")
def model(project_id: Project, source_revision: str | None = None) -> Context:
    return svc.context(current(project_id, source_revision))


@router.post("/business-rules/extract")
def extract(project_id: Project, body: Scope, gemini: bool = False) -> Analysis:
    if not gemini:
        return current(project_id, body.source_revision)
    with svc.session() as c:
        s = svc.read(c, project_id, body.source_revision)
    import copy

    before = copy.deepcopy(s["rules"])
    note = svc.explain(s)
    if before != s["rules"]:
        with svc.session(True) as c:
            live = svc.read(c, project_id, body.source_revision)
            if live["rules"] != before:
                raise HTTPException(409, "Rules changed during explanation")
            live["rules"] = s["rules"]
            svc.save(c, live)
            for prev, r in zip(before, live["rules"]):
                if prev["version"] != r["version"]:
                    svc.event(c, s, "RULE_EXPLAINED", "Gemini", prev, r)
    return dict(current(project_id), notice=note)


@router.post("/knowledge/index")
def index(project_id: Project, body: Scope) -> Analysis:
    with svc.session(True) as c:
        svc.save(c, svc.read(c, project_id, body.source_revision))
    return current(project_id)


@router.post("/knowledge/search")
def search(project_id: Project, body: Query) -> Results:
    current(project_id, body.source_revision)
    with svc.session() as c:
        svc.read(c, project_id, body.source_revision)
        return retrieval.search(c, project_id, **body.model_dump())


@router.post("/knowledge/ask")
def ask(project_id: Project, body: Query) -> Results:
    s = current(project_id, body.source_revision)
    q = body.query.lower()
    overview = bool(re.search(r"what does (this|the) program do|summari[sz]e|overview", q))
    if overview:
        body = body.model_copy(
            update={"query": " ".join([project_id, *[r["business_process"] for r in s["rules"][:5]]])}
        )
    result = search(project_id, body)
    hits = result["results"]
    if overview:
        steps = list(
            dict.fromkeys(n["name"] for n in s["static_analysis"]["nodes"] if n["kind"] == "paragraph")
        )
        approved = [
            r["rule_id"] + " • " + r["description"]
            for r in s["rules"]
            if r["review_status"] == "approved"
        ]
        answer = "\n".join(approved[:5]) or (
            "Source paragraphs • " + ", ".join(steps[:12])
            if steps and not body.approved_only
            else "Insufficient approved evidence."
        )
    elif "depend" in q or "copybook" in q:
        links = [
            r["rule_id"] + " (" + r["review_status"] + ") • " + ", ".join(r["dependencies"])
            for r in s["rules"]
            if (not body.approved_only or r["review_status"] == "approved")
            and any(
                dep.lower() in q or dep.split()[-1].rstrip(".").lower() in q
                for dep in r["dependencies"]
                if dep.split()
            )
        ]
        answer = "\n".join(links) or "No matching explicit rule dependencies."
    elif "risk" in q:
        risk = s["risk_assessment"]
        answer = f"{project_id} • {risk['level']} risk by {risk['method']}. Factors {risk['factors']}"
        answer += "\n" + "\n".join(
            f"{name} • {m['level']} ({m['score']})" for name, m in risk.get("modules", {}).items()
        )
    elif "parity" in q or "failed" in q:
        answer = (
            ", ".join(
                r["rule_id"] + " • " + t["test_id"]
                for r in s["rules"]
                if not body.approved_only or r["review_status"] == "approved"
                for t in r["tests"]
                if t["comparison_status"] == "failed"
            )
            or "No current linked failures available."
        )
    elif re.search(r"modif|chang|correct|edit", q):
        evidence = [
            r["rule_id"] + " • " + r["correction"]
            for r in s["rules"]
            if r.get("correction")
            and r["review_status"] == "approved"
            and (not re.search(r"br-\d+", q) or r["rule_id"].lower() in q)
        ]
        answer = "\n".join(evidence) or "Insufficient approved correction evidence."
    elif hits:
        answer = "Evidence excerpts\n" + "\n".join(
            f"{h['file_id']} L{h['source_refs'][0]['start_line']} • " + h["content"][:300]
            for h in hits[:3]
        )
    else:
        answer = "Insufficient evidence for this question."
    return dict(result, answer=answer)


@router.post("/knowledge/ingest")
def ingest(project_id: Project, body: Document) -> Analysis:
    with svc.session(True) as c:
        s = svc.read(c, project_id, body.source_revision)
        ref = svc.evidence(s, body.file_id, body.start_line, body.end_line)
        if body.document_type == "business_rule":
            rid = f"BR-{len(s['rules']) + 1:03}"
            item = dict(
                rule_id=rid,
                version=1,
                project_id=project_id,
                source_revision=body.source_revision,
                title=body.content[:80],
                description=body.content,
                business_domain=s["domain"]["label"],
                business_process="Engineer submission",
                action="",
                else_action="",
                condition="",
                manual=True,
                inputs=[],
                outputs=[],
                dependencies=[],
                source_refs=[ref],
                review_status="pending",
                evidence_status="inferred",
                reviewer_id=None,
                reviewed_at=None,
            )
            s["rules"].append(item)
            svc.event(c, s, "RULE_ADDED", body.reviewer_id, None, item)
        else:
            old = next((d for d in s["documents"] if d["id"] == body.id and not d.get("external")), None)
            if body.id and (not old or old["version"] != body.version):
                raise HTTPException(409, "Document changed")
            item = dict(
                id=body.id or uuid4().hex,
                version=old["version"] + 1 if old else 1,
                document_type=body.document_type,
                content=body.content,
                source_refs=[ref],
                reviewer_id=body.reviewer_id,
                approval_status="approved" if body.approved else "pending",
            )
            if old:
                s["documents"].remove(old)
            s["documents"].append(item)
            svc.event(c, s, "KNOWLEDGE_UPDATED", body.reviewer_id, old, item, "knowledge")
        svc.save(c, s)
    return current(project_id)


@router.post("/policies")
def add_policy(project_id: Project, body: Policy) -> Analysis:
    """A policy in Markdown with a Limits table; see engine/knowledge/policies.py."""
    if not policies.parse(body.content)["limits"]:
        raise HTTPException(400, "No limits found. Add a table with the columns Limit, Value, Name in the program.")
    with svc.session(True) as c:
        s = svc.read(c, project_id, body.source_revision)
        if d := policies.document(s, body.name, body.content, body.reviewer_id):
            svc.event(c, s, "KNOWLEDGE_UPDATED", body.reviewer_id, None, d, "knowledge")
            svc.save(c, s)
    return current(project_id)


@router.post("/policies/decide")
def decide_policy(project_id: Project, body: PolicyDecision) -> Analysis:
    with svc.session(True) as c:
        s = svc.read(c, project_id, body.source_revision)
        before = s.get("policy_decisions", {}).get(body.check_id)
        try:
            made = policies.decide(
                s, body.check_id, body.decision, body.reason, body.reviewer_id, datetime.now(timezone.utc).isoformat()
            )
        except ValueError as e:
            raise HTTPException(404, str(e)) from None
        svc.save(c, s)
        svc.event(c, s, "POLICY_DECIDED", body.reviewer_id, before, made, "policy")
    return current(project_id)


@router.post("/feedback")
@router.patch("/business-rules/{rule_id}")
@router.post("/business-rules/{rule_id}/review")
def review(project_id: Project, rule_id: str, body: Change) -> Analysis:
    with svc.session(True) as c:
        s = svc.read(c, project_id, body.source_revision)
        r = next((r for r in s["rules"] if r["rule_id"] == rule_id), None)
        if not r or r["version"] != body.version:
            raise HTTPException(409, "Rule changed. Refresh first.")
        before = r.copy()
        if body.decision == "edit":
            if not body.changes:
                raise HTTPException(400, "No edits supplied")
            r.update(body.changes)
            if {"action", "else_action", "condition"} & body.changes.keys():
                r["arms"] = [
                    dict(label="action", action=r["action"]),
                    dict(label="otherwise", action=r["else_action"]),
                ]
            r.update(
                version=r["version"] + 1,
                review_status="pending",
                reviewed_at=None,
                reviewer_id=None,
                correction=body.explanation,
                evidence_status="inferred",
            )
        elif body.changes:
            raise HTTPException(400, "Submit edits separately")
        elif body.decision in ("scenario", "comment"):
            r["notes"] = [
                *r.get("notes", []),
                dict(kind=body.decision, text=body.explanation, actor=body.reviewer_id),
            ]
        else:
            r.update(
                review_status=body.decision,
                reviewer_id=body.reviewer_id,
                reviewed_at=datetime.now(timezone.utc).isoformat(),
            )
        svc.save(c, s)
        svc.event(
            c,
            s,
            "RULE_" + body.decision.upper(),
            body.reviewer_id,
            before,
            dict(r, explanation=body.explanation),
        )
    return current(project_id)


@router.get("/feedback")
def history(
    project_id: Project, rule_id: str | None = None, source_revision: str | None = None
) -> list[dict]:
    import json

    with svc.session() as c:
        events = [
            json.loads(row[0])
            for row in c.execute(
                "SELECT event FROM ki_events WHERE project=? ORDER BY seq DESC", (project_id,)
            )
        ]
    return [
        e
        for e in events
        if (not rule_id or e["artifact_id"] == rule_id)
        and (not source_revision or e["source_revision"] == source_revision)
    ]
