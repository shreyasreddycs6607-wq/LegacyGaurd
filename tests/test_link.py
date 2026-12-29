"""The knowledge workspace and the pipeline together: one record of each rule, seen and decided on from both screens."""
import pytest

from engine.knowledge import bridge
from engine.pipeline import convert, documents, knowledge, link, store
from tests.test_pipeline import RIGHT, WHO, WRONG, api, approve_rules, clean, example, go, model  # noqa: F401

EQUAL = "BR-005"  # IF ACCOUNT-BALANCE >= WITHDRAWAL-AMOUNT


@pytest.fixture(autouse=True)
def joined(clean, monkeypatch):  # noqa: F811
    monkeypatch.setattr(bridge, "port", link.Port())
    knowledge.connect(link.SERVICE)


def rules_of(pid):
    return {r["rule_id"]: r for r in api.get(f"/api/projects/{pid}/rules").json()["rules"]}


def module_project(module="CBACT04C"):
    p = store.project(api.post("/api/projects", json={"module": module}).json()["project_id"])
    link.SERVICE.index(p)
    return p


def test_their_rules_and_risk_reach_the_pipeline_and_the_example_brings_none_of_its_own(model):  # noqa: F811
    pid = example()
    s, st = go(pid)
    assert [st[i]["status"] for i in ("indexing", "risk", "rules", "model")] == ["completed"] * 4 and st["review"]["status"] == "requires_review"
    assert "Risk: low" in st["risk"]["detail"] and "knowledge service" in st["rules"]["detail"] and "data items" in st["model"]["detail"]
    r = api.get(f"/api/projects/{pid}/rules").json()
    assert next(p for p in api.get("/api/projects").json()["projects"] if p["project_id"] == pid)["knowledge_project"] == pid
    assert r["editable"] and r["knowledge_project"] == pid and r["origin"] == "knowledge service"
    rule = rules_of(pid)[EQUAL]
    assert (rule["source_refs"][0]["start_line"], rule["source_refs"][0]["end_line"]) == (31, 36) and rule["source_revision"] == store.project(pid)["source_revision"]


def test_a_rule_inside_a_condition_says_so():
    pid = example()
    link.SERVICE.index(store.project(pid))
    assert rules_of(pid)["BR-003"]["condition"] == "ACCOUNT-BALANCE >= WITHDRAWAL-AMOUNT"
    assert link._guard({"guards": [{"condition": "A > B", "arm": "else"}, {"condition": "X", "arm": "then"}]}) == "NOT (A > B) AND X"


def test_a_review_counts_on_both_sides_and_is_in_the_history_once():
    pid = example()
    p = store.project(pid)
    link.SERVICE.index(p)
    assert api.post(f"/api/projects/{pid}/rules/{EQUAL}/review", json={"status": "approved", "actor": WHO}).json()["reviewer_id"] == WHO
    theirs = next(r for r in api.get(f"/api/projects/{pid}/analysis").json()["rules"] if r["rule_id"] == EQUAL)
    assert theirs["review_status"] == "approved" and theirs["reviewer_id"] == WHO
    body = {"source_revision": theirs["source_revision"], "version": 1, "reviewer_id": "Ravi", "decision": "rejected", "explanation": "Wrong limit"}
    assert api.post(f"/api/projects/{pid}/business-rules/BR-004/review", json=body).status_code == 200
    assert rules_of(pid)["BR-004"]["review_status"] == "rejected"
    [event] = store.events(pid, "RULE_REJECTED")
    assert event["actor_id"] == "Ravi" and event["metadata"]["comment"] == "Wrong limit"
    bridge.port.emit({"event_id": event["event_id"].split(":")[0], "project_id": pid, "event_type": "RULE_REJECTED", "actor_id": "Ravi", "artifact_type": "business_rule",
                      "artifact_id": "BR-004", "artifact_version": 1, "metadata": {"updated": {}, "previous": None}})
    assert len(store.events(pid, "RULE_REJECTED")) == 1


def test_an_edit_goes_to_them_and_needs_a_new_review():
    pid = example()
    link.SERVICE.index(store.project(pid))
    url = f"/api/projects/{pid}/rules"
    approve_rules(pid)
    before = rules_of(pid)[EQUAL]
    after = api.post(url, json={**before, "description": "Taking out the whole balance is allowed.", "actor": WHO}).json()
    assert after["version"] == before["version"] + 1 and after["review_status"] == "pending" and "whole balance" in after["description"]
    assert store.events(pid, "RULE_EDITED")
    assert "Nothing changed" in api.post(url, json={**after, "actor": WHO}).json()["message"]
    assert "cannot be made empty" in api.post(url, json={**after, "action": "", "actor": WHO}).json()["message"]
    inside = rules_of(pid)["BR-003"]
    assert "has to start with" in api.post(url, json={**inside, "condition": "ALWAYS", "actor": WHO}).json()["message"]
    assert api.post(url, json={**inside, "condition": inside["condition"] + " AND X = 1", "actor": WHO}).json()["condition"] == inside["condition"] + " AND X = 1"
    assert api.post(url + "/BR-999/review", json={"status": "approved", "actor": WHO}).status_code == 404


def test_a_rule_written_by_hand_is_kept_by_them():
    pid = example()
    link.SERVICE.index(store.project(pid))
    url = f"/api/projects/{pid}/rules"
    new = api.post(url, json={"title": "Cents count", "condition": "", "action": "Keep two decimals", "source_refs": [{"start_line": 9, "end_line": 10}], "actor": WHO}).json()
    assert new["rule_id"] == "BR-006" and new["review_status"] == "pending" and "two decimals" in new["description"] and new["source_refs"][0]["start_line"] == 9
    assert api.post(url, json={"title": "No lines", "actor": WHO}).status_code == 400
    assert api.post(url, json={"title": "Past the end", "source_refs": [{"start_line": 900, "end_line": 901}], "actor": WHO}).status_code == 400


def test_results_and_verified_fixes_go_back_to_them(model):  # noqa: F811
    model[1].extend([WRONG, RIGHT])
    pid = example()
    url = f"/api/projects/{pid}"
    go(pid)
    approve_rules(pid)
    go(pid)
    assert "ACCOUNT-BALANCE >= WITHDRAWAL-AMOUNT" in model[0][0] and EQUAL in model[0][0]
    seen = api.get(url + "/analysis").json()
    rule = next(r for r in seen["rules"] if r["rule_id"] == EQUAL)
    assert seen["integration"] == "connected" and rule["mappings"] and "Failed parity" in rule["reasons"] and rule["review_priority"] == "high" and seen["failed_tests"]
    assert "parity_failures" in link.SERVICE.assess(store.project(pid))["risk_assessment"]["factors"]
    api.post(url + "/regenerate", json={"actor": WHO})
    api.post(url + "/conversions/2/decision", json={"accept": True, "actor": WHO})
    s, st = go(pid)
    assert st["approval"]["status"] == "requires_review"
    seen = api.get(url + "/analysis").json()
    assert not seen["failed_tests"] and not any("Failed parity" in r["reasons"] for r in seen["rules"])
    found = knowledge.search(pid, store.project(pid)["source_revision"], "correction of the balance comparison", document_types=["verified_fix"])
    assert found.results and found.results[0].approval_status == "approved"
    assert store.latest(pid, "fix_shared") and convert.current(pid)["version"] == 2
    assert "knowledge service extracted" in documents.write(store.project(pid))["business_logic.md"]


def test_a_carddemo_program_shares_the_rules_of_the_knowledge_screen():
    seen = api.post("/api/projects/CBACT04C/analyze", json={}).json()
    first = seen["rules"][0]
    api.post(f"/api/projects/CBACT04C/business-rules/{first['rule_id']}/review", json={"source_revision": seen["source_revision"], "version": 1, "reviewer_id": "Ravi", "decision": "approved", "explanation": "Checked"})
    p = module_project()
    got = rules_of(p["project_id"])
    assert len(got) == len(seen["rules"]) > 40 and got[first["rule_id"]]["review_status"] == "approved" and got[first["rule_id"]]["reviewer_id"] == "Ravi"
    api.post(f"/api/projects/{p['project_id']}/rules/BR-002/review", json={"status": "rejected", "actor": WHO})
    assert next(r for r in api.get("/api/projects/CBACT04C/business-rules").json() if r["rule_id"] == "BR-002")["review_status"] == "rejected"


def test_reviews_of_another_source_are_never_thrown_away():
    api.post("/api/projects/CBACT04C/analyze", json={"files": {"OTHER.cbl": "       PROCEDURE DIVISION.\n       A.\n           STOP RUN."}})
    p = store.project(api.post("/api/projects", json={"module": "CBACT04C"}).json()["project_id"])
    with pytest.raises(knowledge.Unavailable, match="another source"):
        knowledge.ask("extract_rules", p)
    assert "another source" in api.get(f"/api/projects/{p['project_id']}/rules").json()["warnings"][0]
    assert list(api.get("/api/projects/CBACT04C/analysis").json()["files"]) == ["OTHER.cbl"]


def test_a_changed_source_gets_new_rules_and_a_new_review(monkeypatch):
    monkeypatch.setenv("LG_OWN_CODE", "1")
    pid = example()
    link.SERVICE.index(store.project(pid))
    approve_rules(pid)
    p = store.project(pid)
    r = api.post(f"/api/projects/{pid}/source", json={"source": p["source"].replace("<= 0", "<= 1"), "reason": "limit", "actor": WHO})
    assert r.status_code == 200 and not rules_of(pid)
    link.SERVICE.extract_rules(store.project(pid))
    assert {x["review_status"] for x in rules_of(pid).values()} == {"pending"} and any("<= 1" in x["condition"] for x in rules_of(pid).values())
