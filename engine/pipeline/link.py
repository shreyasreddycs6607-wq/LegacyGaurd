"""Joins Person 1's knowledge workspace (engine/knowledge, api/knowledge.py) to the pipeline, in both directions.

SERVICE answers knowledge.py: rules, risk, context and search come from their store, and a review given in Modernize is
written there. Port hands them the pipeline's mappings, test results and verified fixes, and brings their events into
the history. Both sides keep one record of each rule, theirs.

A bundled CardDemo program has one knowledge project, named after the module, as on the Knowledge screen. Every other
program has its own, named after the pipeline project.
"""
import json
from contextlib import closing

from fastapi import HTTPException
from pydantic import ValidationError

from engine import db
from engine.guard import blobs
from engine.knowledge import bridge, retrieval
from engine.knowledge import service as theirs
from engine.pipeline import store
from engine.pipeline.contracts import BusinessRule, RetrievalChunk
from engine.pipeline.store import Problem

EVENTS = {"RULE_EDIT": "RULE_EDITED", "RULE_NEEDS_CLARIFICATION": "RULE_QUESTIONED", "RULE_ADDED": "RULE_CREATED"}
WORDING = ("title", "description", "condition", "action", "else_action")


def project_id(p: dict) -> str:
    """The knowledge project of a pipeline project."""
    return p["module"] if p["module"] and not p["own"] and not p["example"] else p["project_id"]


def _state(p: dict) -> dict | None:
    """What they hold on this source; None before the first analysis and after the source changed."""
    with theirs.session() as c:
        row = c.execute("SELECT body FROM ki_state WHERE project=?", (project_id(p),)).fetchone()
    s = json.loads(row[0]) if row else None
    if s and all(s["files"].get(f["file_name"]) == f["content"] for f in p["files"]):
        return s
    if s and project_id(p) != p["project_id"]:  # never throw away reviews of a source that somebody else put there
        raise ValueError(f"The Knowledge screen holds another source for {project_id(p)}. Analyze the bundled {project_id(p)} there first.")
    return None


def _need(p: dict) -> dict:
    if not (s := _state(p)):
        raise ValueError("This source was not analyzed for its rules yet. Run the pipeline from Knowledge indexing.")
    return s


def _analyzed(p: dict) -> dict:
    if s := _state(p):
        return s
    if project_id(p) != p["project_id"]:
        from api.knowledge import Analyze, analyze  # their route finds the module's copybooks
        analyze(project_id(p), Analyze(reviewer_id="system"))
    else:
        theirs.analyze(p["project_id"], {f["file_name"]: f["content"] for f in p["files"]}, "system")
        theirs.flush(p["project_id"])
    return _need(p)


def _guard(r: dict) -> str:
    """The conditions around a rule. Without them a guarded statement would read as if it always happened."""
    return " AND ".join(g["condition"] if g["arm"] == "then" else f"NOT ({g['condition']})" if g["arm"] == "else" else f"{g['condition']} is {g['arm']}" for g in r.get("guards", []))


def _rule(p: dict, r: dict) -> dict:
    """Their rule in the shared shape, on the pipeline's ids."""
    ids = {f["file_name"]: f["file_id"] for f in p["files"]}
    return BusinessRule(**{**{k: v for k, v in r.items() if k in BusinessRule.model_fields}, "project_id": p["project_id"], "source_revision": p["source_revision"],
                           "title": " ".join(r["title"].split())[:200] or r["rule_id"], "condition": " AND ".join(x for x in (_guard(r), r["condition"]) if x),
                           "source_refs": [{**{k: s[k] for k in ("file_name", "start_line", "end_line")}, "file_id": ids.get(s["file_name"]) or store.file_id(s["file_name"])} for s in r["source_refs"]]}).model_dump()


def _change(p: dict, call) -> None:
    """Run one of their routes; what it refuses is told in our error format."""
    try:
        call()
    except HTTPException as e:
        raise Problem(str(e.detail), e.status_code) from None
    except ValidationError as e:
        raise Problem(f"The Knowledge workspace did not take that: {e.errors()[0]['msg']}") from None


class Service:
    def index(self, p):
        s = _analyzed(p)
        with theirs.session() as c:
            return {"indexed": c.execute("SELECT COUNT(*) FROM ki_chunks WHERE project=? AND revision=?", (s["project_id"], s["source_revision"])).fetchone()[0]}

    def assess(self, p):
        s = _need(p)
        return {"domain": s["domain"], "risk_assessment": s["risk_assessment"]}

    def extract_rules(self, p):
        return [_rule(p, r) for r in _analyzed(p)["rules"]]

    def rules(self, pid, revision):
        p = store.project(pid)
        return [_rule(p, r) for r in (_state(p) or {"rules": []})["rules"]]

    def business_model(self, p):
        c = theirs.context(_need(p))
        return {"summary": f"{len(c['business_entities'])} data items and {len(c['business_processes'])} steps. See Business model on the Knowledge screen, project {project_id(p)}."}

    def approved_context(self, p):
        c = theirs.context(_need(p))
        fixes = [f["correction"] for f in store.versions(p["project_id"], "fix") if f["verified"]]
        return {**c, "project_id": p["project_id"], "source_revision": p["source_revision"], **{k: [_rule(p, r) for r in c[k]] for k in ("approved_rules", "pending_rules", "rejected_rules")},
                "engineer_corrections": [f"{r['rule_id']}: {r['correction']}" for r in c["engineer_corrections"]] + fixes}

    def search(self, q):
        s = _need(store.project(q["project_id"]))
        with theirs.session() as c:
            found = retrieval.search(c, **{**q, "project_id": s["project_id"], "source_revision": s["source_revision"]})
        # Their standing note on the search method is left out: here it would read as a warning about the converted code.
        return {"results": [{k: r[k] for k in RetrievalChunk.model_fields} for r in found["results"]], "warnings": []}

    def results(self, p, snapshot):
        """Keep the pipeline's newest results where Port finds them, and let their priorities and risk follow."""
        s = _need(p)
        store.add(p["project_id"], "knowledge_snapshot", {**snapshot, "project_id": s["project_id"], "source_revision": s["source_revision"]}, s["project_id"])
        with theirs.session(True) as c:
            theirs.save(c, theirs.read(c, s["project_id"], s["source_revision"]))

    def ingest(self, pid, item):
        """A verified fix reaches them with the results. Theirs are approved ones only."""
        from engine.pipeline import validate
        if not item["approved_by"] or not validate.tell(store.project(pid)):
            raise ValueError("The fix waits until an engineer accepted its version and the comparison is up to date.")

    # --- what an engineer does to a rule in Modernize ---

    def review(self, p, rid, status, actor, comment):
        self._write(p, rid, actor, comment or "Decided in Modernize.", status, {})

    def edit(self, p, rid, body, actor):
        old = next((r for r in _need(p)["rules"] if r["rule_id"] == rid), None)
        if not old:
            raise Problem(f"There is no rule {rid[:40]}.", 404, "not_found")
        shown, guard = _rule(p, old), _guard(old)
        new = {k: str(body[k]).strip() for k in WORDING if k in body and str(body[k]).strip() != shown[k].strip()}
        if guard and "condition" in new:  # the conditions around the rule come from the source and stay
            if not new["condition"].startswith(guard):
                raise Problem(f"This rule stands inside a condition, so When has to start with: {guard}")
            new["condition"] = new["condition"][len(guard):].removeprefix(" AND ").strip()
        if not new:
            raise Problem("Nothing changed. The lines and fields of an extracted rule come from the source.")
        if not all(new.values()):
            raise Problem("A part of an extracted rule cannot be made empty.")
        self._write(p, rid, actor, body.get("comment") or "Edited in Modernize.", "edit", new)

    def add(self, p, body, ref, actor):
        from api.knowledge import Document, ingest
        text = ". ".join(x for x in (body["title"], body["condition"] and f"When {body['condition']}", body["action"] and f"Then {body['action']}", body["else_action"] and f"Otherwise {body['else_action']}", body["description"]) if x)
        s = _need(p)
        _change(p, lambda: ingest(s["project_id"], Document(source_revision=s["source_revision"], reviewer_id=actor, document_type="business_rule", content=text,
                                                            file_id=ref["file_name"], start_line=ref["start_line"], end_line=ref["end_line"])))

    def _write(self, p, rid, actor, why, decision, changes):
        from api.knowledge import Change, review
        s = _need(p)
        r = next((r for r in s["rules"] if r["rule_id"] == rid), None)
        if not r:
            raise Problem(f"There is no rule {rid[:40]}.", 404, "not_found")
        _change(p, lambda: review(s["project_id"], rid, Change(source_revision=s["source_revision"], version=r["version"], reviewer_id=actor, decision=decision, explanation=why, changes=changes)))


class Port:
    """What their workspace asks of the pipeline."""

    def current(self, project, revision):
        # They ask inside a write transaction. A plain connection cannot wait on db's lock, which would block both.
        with closing(db.conn()) as c:
            row = c.execute("SELECT project_id, body FROM pl_artifacts WHERE kind='knowledge_snapshot' AND artifact_id=? ORDER BY rowid DESC LIMIT 1", (project,)).fetchone()
            body = blobs.unpack_all(c, row[0], [row[1]])[0] if row else None
        return bridge.Snapshot.model_validate(body) if body and body["source_revision"] == revision else None

    def emit(self, event):
        """Their event in the history of every pipeline project on that program. They may send one again."""
        after, before = event["metadata"]["updated"], event["metadata"]["previous"] or {}
        for row in db.query("SELECT project_id FROM pl_projects WHERE project_id=? OR module=?", (event["project_id"],) * 2):
            p, eid = store.project(row["project_id"]), f"{event['event_id']}:{row['project_id']}"
            if project_id(p) != event["project_id"] or db.query("SELECT 1 FROM pl_events WHERE event_id=?", (eid,)):
                continue
            more = {"comment": after.get("explanation"), "before": before.get("review_status"), "identity": "stated, not signed in"} if event["artifact_type"] == "business_rule" else {}
            store.emit(p["project_id"], EVENTS.get(event["event_type"], event["event_type"]), event["artifact_type"], event["artifact_id"], event["artifact_version"], event["actor_id"], event_id=eid, **{k: v for k, v in more.items() if v})


SERVICE = Service()
bridge.port = Port()
