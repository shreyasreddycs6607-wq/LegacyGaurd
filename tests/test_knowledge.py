import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.main import app
from engine import db, gemini_client
from engine.knowledge import bridge, learning, parser, retrieval

BASE = "/api/projects/WITHDRAW"
FILES = {
    p.name: p.read_text() for p in Path(__file__).with_name("fixtures").joinpath("withdrawal").iterdir()
}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "state.db")
    return TestClient(app)


def setup_project(client):
    res = client.post(BASE + "/analyze", json={"files": FILES})
    assert res.status_code == 200, res.text
    return res.json()


def test_parser():
    a = parser.analyze(FILES, "rev")
    assert not a["unresolved_dependencies"]
    assert a["metrics"]["paragraphs"] == 1
    r = next(r for r in a["rules"] if r["condition"])
    assert r["source_refs"][0]["start_line"] == 10
    assert "INSUFFICIENT" in r["else_action"] and "SUCCESS" in r["action"]
    assert "TRANSACTION-STATUS" in r["outputs"]
    assert any(e["relation"] == "COPIES" for e in a["dependencies"])
    assert parser.analyze({"x": FILES["WITHDRAW.cbl"]}, "x")["unresolved_dependencies"]


def test_nested():
    src = """identification division.
program-id. OUTER.
data division.
01 DATA-GROUP.
02 CODE-X PIC 9 VALUE 1.
procedure division.
*> ignored
MAIN.
if CODE-X > 0
  if CODE-X = 1 display "OK" else continue end-if
  evaluate CODE-X
    when 1 perform MAIN
    when other call "UNKNOWN"
  end-evaluate
end-if.
exec sql select * from T end-exec."""
    a = parser.analyze({"a.cbl": src}, "r")
    assert a["metrics"]["max_depth"] == 2
    assert len(a["rules"]) == 3
    assert a["cycle"] and a["unsupported_constructs"]
    assert a["unresolved_dependencies"][0]["name"] == "UNKNOWN"
    assert len(a["rules"][-1]["arms"]) == 2


def test_ml(monkeypatch, tmp_path):
    rows = []
    for i, (label, text) in enumerate(
        [
            ("Banking", "account debit"),
            ("Payroll", "employee salary"),
            ("Banking", "account withdrawal"),
            ("Insurance", "premium claim"),
            ("Inventory", "stock inventory"),
        ]
    ):
        assert learning.classify(text)["label"] == label
        rows.append(dict(project_id=str(i), text=text, domain=label, verified=True))
    assert learning.classify("xyz")["label"] == "Unknown"
    model = learning.train(rows)
    path = tmp_path / "model.json"
    monkeypatch.setenv("LG_DOMAIN_MODEL", str(path))
    assert learning.domain({}, {}).get("warning")
    path.write_text(json.dumps(model))
    assert learning.domain({"x": "stock"}, {})["label"] == "Inventory"
    assert model["evaluation"]["held_out"] == ["0"]
    with pytest.raises(ValueError):
        learning.train([dict(rows[0], verified=False)])
    assert learning.risk(parser.analyze(FILES, "x"), 5)["factors"]["parity_failures"] == 30


def test_endpoints(client):
    s = setup_project(client)
    rev = dict(source_revision=s["source_revision"])
    assert setup_project(client)["analysis_id"] == s["analysis_id"]
    for path in (
        "analysis",
        "dependencies",
        "risk",
        "business-model",
        "business-rules",
        "approved-context",
    ):
        assert client.get(BASE + "/" + path).is_success
    for path in ("knowledge/index", "business-rules/extract"):
        assert client.post(BASE + "/" + path, json=rev).is_success
    assert retrieval.fuse([["a", "b"], ["b", "c"]])[0] == "b"
    for mode in ("hybrid", "semantic", "bm25"):
        payload = dict(rev, mode=mode, query="deduct" if mode == "semantic" else "ACCOUNT-BALANCE")
        result = client.post(BASE + "/knowledge/search", json=payload).json()
        assert result["results"][0]["source_refs"]
        assert not client.post(
            BASE + "/knowledge/search", json=dict(payload, approved_only=True)
        ).json()["results"]
    for q in ("risk", "failed parity", "modified", "withdrawal", "zzzzzz"):
        assert client.post(BASE + "/knowledge/ask", json=dict(rev, query=q)).json()["answer"]
    assert client.post("/api/projects/OTHER/knowledge/search", json=payload).status_code == 404


def test_review(client):
    s = setup_project(client)
    rev = dict(source_revision=s["source_revision"])
    path = BASE + "/business-rules/BR-001"
    change = dict(rev, reviewer_id="eng", version=1, decision="approved", explanation="Checked")
    assert client.post(path + "/review", json=change).is_success
    assert client.get(BASE + "/approved-context").json()["approved_rules"]
    edit = dict(
        change, decision="edit", changes={"description": "liquidity limit"}, explanation="Clarified"
    )
    assert client.patch(path, json=edit).is_success
    assert not client.get(BASE + "/approved-context").json()["approved_rules"]
    assert client.post(path + "/review", json=change).status_code == 409
    change["version"] = 2
    for d in ("comment", "scenario", "needs_clarification", "rejected", "approved"):
        assert client.post(BASE + "/feedback?rule_id=BR-001", json=dict(change, decision=d)).is_success
        ctx = client.get(BASE + "/approved-context").json()
        assert bool(ctx["approved_rules"]) == (d == "approved")
    assert (
        client.get(BASE + "/feedback?rule_id=BR-001").json()[0]["metadata"]["previous"]["review_status"]
        == "rejected"
    )
    q = dict(rev, query="liquidity", approved_only=True)
    assert client.post(BASE + "/knowledge/search", json=q).json()["results"]
    client.post(BASE + "/analyze", json={"files": dict(FILES, **{"extra.cpy": "01 VAR-A PIC X."})})
    assert client.post(BASE + "/knowledge/search", json=q).status_code == 409
    assert not client.get(BASE + "/approved-context").json()["approved_rules"]


def test_repository(client):
    s = setup_project(client)
    doc = dict(
        source_revision=s["source_revision"],
        reviewer_id="x",
        document_type="documentation",
        content="Glossary",
        file_id="WITHDRAW.cbl",
        start_line=1,
        end_line=2,
    )
    path = BASE + "/knowledge/ingest"
    assert client.post(path, json=dict(doc, start_line=-1)).status_code == 400
    d = client.post(path, json=doc).json()["documents"][0]
    assert not client.get(BASE + "/approved-context").json()["knowledge_references"]
    assert (
        client.post(path, json=dict(doc, id=d["id"], version=1, approved=True)).json()["documents"][0][
            "version"
        ]
        == 2
    )
    assert client.post(path, json=dict(doc, document_type="business_rule")).json()["rules"][-1]["manual"]


def test_bridge(client, monkeypatch):
    events = []

    class Adapter:
        version = 1

        def emit(self, e):
            events.append(e)

        def current(self, p, r):
            return bridge.Snapshot(
                project_id=p,
                source_revision=r,
                conversion_id="c",
                conversion_version=self.version,
                test_suite_version=1,
                rule_mappings=[
                    dict(rule_id="BR-001", rule_version=1, target_file="a.py", start_line=1, end_line=2)
                ],
                tests=[
                    dict(
                        test_id="TC",
                        conversion_id="c",
                        conversion_version=1,
                        test_suite_version=1,
                        business_rule_ids=["BR-001"],
                        comparison_status="failed",
                    )
                ],
                artifacts=[
                    dict(
                        id="fix",
                        version=1,
                        document_type="verified_fix",
                        content="fix",
                        file_id="WITHDRAW.cbl",
                        start_line=1,
                        end_line=2,
                        verified=True,
                    )
                ],
            )

    port = Adapter()
    monkeypatch.setattr(bridge, "port", port)
    s = setup_project(client)
    assert events and s["failed_tests"] == ["TC"] and len(s["documents"]) == 1
    port.version = 2
    assert not client.get(BASE + "/analysis").json()["failed_tests"]


def test_llm(client, monkeypatch):
    path = "/api/projects/CBACT04C"
    s = client.post(path + "/analyze", json={}).json()
    for response in (
        {"rules": [{}]},
        {"rules": [{"rule_id": "BR-001", "description": "Check supplied balances"}]},
    ):
        monkeypatch.setattr(gemini_client, "call_json", lambda *args, **kwargs: response)
        res = client.post(
            path + "/business-rules/extract?gemini=true", json={"source_revision": s["source_revision"]}
        ).json()
        assert res["rules"][0]["version"] == (2 if response["rules"][0] else 1)


def test_interest_formula_and_file_links(client):
    s = client.post("/api/projects/CBACT04C/analyze", json={}).json()
    formula = next(r for r in s["rules"] if r["action"].startswith("COMPUTE WS-MONTHLY-INT"))
    assert "/ 1200" in formula["action"]
    assert formula["source_refs"][0]["end_line"] == 465
    assert not {"INPUT", "I-O", "OUTPUT", "FD-ACCTFILE-REC", "FD-TRANFILE-REC"} & {
        m["name"] for m in s["static_analysis"]["unresolved_dependencies"]
    }


def test_assistant(client):
    s = setup_project(client)
    assert s["rules"][0]["guards"][0]["arm"] == "then"
    for q, term in [
        ("Which rules depend on BANKREC?", "BR-002"),
        ("What does this program do?", "CHECK-FUNDS"),
        ("How is a withdrawal validated?", "WITHDRAW.cbl"),
    ]:
        answer = client.post(
            BASE + "/knowledge/ask", json=dict(source_revision=s["source_revision"], query=q)
        ).json()
        assert term in answer["answer"]


def test_fixture_evaluation(client):
    from engine.knowledge.evaluation import extraction_metrics, ranking_metrics

    s = setup_project(client)
    gold = {
        "ACCOUNT-BALANCE >= WITHDRAWAL-AMOUNT": ("WITHDRAW.cbl", 10, 15),
        "subtract WITHDRAWAL-AMOUNT from ACCOUNT-BALANCE": ("WITHDRAW.cbl", 11, 11),
    }
    stats = extraction_metrics(s["rules"], gold)
    print("Withdrawal fixture", stats)
    assert stats["attribution_accuracy"] == 1
    judgments = []
    for q, expected in [
        ("deduct", ["WITHDRAW.cbl"]),
        ("transaction-status", ["BANKREC.cpy", "WITHDRAW.cbl"]),
        ("PIC", ["BANKREC.cpy"]),
    ]:
        hits = client.post(
            BASE + "/knowledge/search",
            json=dict(source_revision=s["source_revision"], query=q, top_k=50),
        ).json()["results"]
        judgments.append(([h["file_id"] for h in hits], expected))
    scores = ranking_metrics(judgments, 1)
    print("File-level hybrid", scores)
    assert scores["queries"] == 3 and scores["mrr_at_k"] > 0


def test_audit_retry_and_approval_boundary(client, monkeypatch):
    s = setup_project(client)

    class Offline:
        def current(self, p, r):
            raise OSError()

        def emit(self, e):
            raise OSError()

    monkeypatch.setattr(bridge, "port", Offline())
    change = dict(
        source_revision=s["source_revision"], reviewer_id="QA", version=1, explanation="test note"
    )
    for decision in ("approved", "comment"):
        assert (
            client.post(
                BASE + "/business-rules/BR-001/review", json=dict(change, decision=decision)
            ).json()["audit"]
            == "Audit delivery pending"
        )
    assert "notes" not in client.get(BASE + "/approved-context").json()["approved_rules"][0]
    assert client.get(BASE + "/analysis").json()["rules"][0]["notes"]


def test_related_programs(client):
    files = {
        "ONE.cbl": "program-id. ONE.\nprocedure division.\ncall 'TWO'.",
        "TWO.cbl": "program-id. TWO.\nprocedure division.\ncall 'ONE'.\nadd 1 to N.\nadd 1 to N.",
    }
    s = client.post(BASE + "/analyze", json={"files": files}).json()
    assert set(s["risk_assessment"]["modules"]) == set(files)
    assert s["static_analysis"]["cycle"]
    assert not s["static_analysis"]["unresolved_dependencies"]
    assert "Possible duplicate of BR-001" in s["rules"][1]["reasons"]
