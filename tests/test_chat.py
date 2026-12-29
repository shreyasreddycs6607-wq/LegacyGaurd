"""The Copilot: grounded prompt, checked citations, no promises, and honest answers when no model can reply."""
import pytest
from fastapi.testclient import TestClient

from api import main
from engine import analyze, chat, config, db, gemini_client as gc
from engine.generate import WORKED_EXAMPLE
from runner import programs, trace


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(gc, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    monkeypatch.setattr(analyze, "OUT", tmp_path / "analysis.json")
    monkeypatch.setattr(gc, "sleep", lambda s: None)
    monkeypatch.setattr(config, "CHAT_MODEL", "big")
    monkeypatch.setattr(config, "GENERATION_MODEL", "small")
    monkeypatch.setenv("LG_REPLAY", "0")
    monkeypatch.setenv("LG_SIMULATE_429", "0")
    yield TestClient(main.app)
    gc._client = None


def says(text, seen=None):
    def fake(model, prompt, schema, timeout=None):
        if seen is not None:
            seen.append((model, prompt, timeout))
        return {"answer": text}, 10, 5
    return fake


def ask(client, question="What does 1300-COMPUTE-INTEREST do?", **more):
    return client.post("/api/chat", json={"module": "CBACT04C", "screen": "parity", "question": question, **more})


def test_the_prompt_holds_the_program_its_outline_and_the_rules(client):
    seen = []
    gc._client = says("Interest. [Lines 462-470, 1300-COMPUTE-INTEREST]", seen)
    r = ask(client, history=[{"role": "user", "text": "earlier question"}]).json()
    assert r["source"] == "model" and r["model"] == "big" and r["problem"] is None
    assert r["citations"] == [{"text": "[Lines 462-470, 1300-COMPUTE-INTEREST]", "start": 462, "end": 470,
                               "paragraph": "1300-COMPUTE-INTEREST", "ok": True, "problem": None}]
    model, prompt, timeout = seen[0]
    for part in (" 464 ", "COMPUTE WS-MONTHLY-INT", "462-470 1300-COMPUTE-INTEREST", "PIC S9(09)V99", "translations/cbact04c.py", "earlier question",
                 '"Behavior verification"', "evidence within the tested inputs", "What does 1300-COMPUTE-INTEREST do?"):
        assert part in prompt, part
    assert timeout == chat.TIMEOUT


def test_wrong_citations_are_marked(client):
    gc._client = says("See [Lines 142–158, 1050-UPDATE-ACCOUNT], [Line 9999] and [L464-L465].")
    c = ask(client).json()["citations"]
    assert [x["ok"] for x in c] == [False, False, True]
    assert "1050-UPDATE-ACCOUNT is lines" in c[0]["problem"] and c[0]["text"] == "[Lines 142-158, 1050-UPDATE-ACCOUNT]" and "652 lines" in c[1]["problem"]
    assert c[2]["paragraph"] == "1300-COMPUTE-INTEREST"


def test_several_ranges_in_one_bracket_are_split(client):
    gc._client = says("Rates [Lines 415-440, 1200-GET-INTEREST-RATE, 443-460, 1200-A-GET-DEFAULT-INT-RATE]. Tests [Lines 13-14, Behavior verification].")
    r = ask(client).json()
    assert "[Lines 415-440, 1200-GET-INTEREST-RATE], [Lines 443-460, 1200-A-GET-DEFAULT-INT-RATE]" in r["answer"]
    assert [(c["start"], c["ok"]) for c in r["citations"]] == [(415, True), (443, True), (13, False)]


def test_promises_are_taken_out():
    out = chat.tidy("It cuts off digits. The code is guaranteed equivalent! It proves the translation correct.\n- The Python equivalent is `run`.")
    assert not chat.PROMISE.search(out) and out.count(chat.EVIDENCE) == 1
    assert out.startswith("It cuts off digits.") and "The Python counterpart is `run`." in out


def test_the_lighter_model_answers_when_the_first_is_out_of_quota(client):
    asked = []

    def fake(model, prompt, schema, timeout=None):
        asked.append(model)
        if model == "big":
            raise gc.RetryableError(429, "20 requests per day")
        return {"answer": "ok"}, 1, 1
    gc._client = fake
    r = ask(client).json()
    assert asked == ["big", "small"] and r["model"] == "small" and r["source"] == "model"


def test_without_a_key_the_usual_questions_are_answered_and_the_reason_is_true(client, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_USE_VERTEX", raising=False)
    monkeypatch.setattr(config, "LOCAL", False)
    monkeypatch.setattr(config, "OPENAI_BACKEND", False)
    for q, part in (("Explain this COBOL module & its paragraphs", "[Lines 462-470, 1300-COMPUTE-INTEREST]"), ("Why did the parity test fail?", "no test is accepted yet"),
                    ("Which lines are still uncovered?", "No test has run yet"), ("Walk me through running a verification", "**Generate tests** next")):
        r = ask(client, q).json()
        assert r["source"] == "facts" and part in r["answer"], q
        assert "GEMINI_API_KEY" in r["problem"] and "quota" not in r["problem"].lower()
        assert all(c["ok"] for c in r["citations"])
    r = ask(client, "Which currency is this?")
    assert r.status_code == 503 and "GEMINI_API_KEY" in r.json()["message"] and "quota" not in r.json()["message"].lower()


def test_an_overload_is_not_called_a_quota_problem(client):
    def busy(model, prompt, schema, timeout=None):
        raise gc.RetryableError(503, "overloaded")
    gc._client = busy
    assert "not your quota" in ask(client, "Which currency is this?").json()["message"]


def test_replay_mode_says_so(client, monkeypatch):
    monkeypatch.setenv("LG_REPLAY", "1")
    r = ask(client, "Which lines are still uncovered?").json()
    assert r["source"] == "facts" and r["problem"].startswith("Replay mode is on")
    assert ask(client, "Which currency is this?").json()["error"] == "replay_miss"


def test_a_failing_check_is_explained_with_its_lines(client, monkeypatch):
    gc._client = lambda *a, **k: ({"answer": ""}, 0, 0)
    t = client.post("/api/modules/CBACT04C/tests", json={"inputs": WORKED_EXAMPLE["inputs"]}).json()
    client.patch(f"/api/tests/{t['id']}", json={"decision": "accept"})
    r = ask(client, "Why did the parity test fail?", translation="bug").json()
    assert "`12.50` in COBOL and `12.51`" in r["answer"] and "[Lines 464-465, 1300-COMPUTE-INTEREST]" in r["answer"]
    assert "no ROUNDED" in r["answer"] and "sent an empty answer" in r["problem"]
    assert "Nothing failed" in ask(client, "Why did the parity test fail?").json()["answer"]
    gaps = ask(client, "Which lines are still uncovered?").json()
    assert "No input can reach it" in gaps["answer"] and "Decisions with an outcome no test takes" in gaps["answer"]
    assert "1 accepted tests" in ask(client, "Walk me through running a verification").json()["answer"]


@pytest.mark.parametrize("body", [{"question": ""}, {"question": "x" * 1001}, {"question": 5}, {"history": "x"}, {"history": [{"role": "system", "text": "x"}]},
                                  {"translation": "other"}, {"language": "cobol"}])
def test_bad_requests_are_refused(client, body):
    gc._client = says("ok")
    r = client.post("/api/chat", json={"module": "CBACT04C", "question": "hi", **body})
    assert r.status_code == 400 and r.json()["error"] == "invalid_input"
    assert client.post("/api/chat", json={"module": "NOPE", "question": "hi"}).status_code in (400, 404)


def test_a_long_program_is_cut_to_the_paragraphs_asked_about():
    src = programs.patched_source("COACTUPC")
    t = {"source": src, **trace.index("COACTUPC"), "line_status": {}, "failing": []}
    p = t["paragraphs"][-1]
    text = chat._source_for(t, f"What does {p['name']} do?")
    assert len(text.split("\n")) <= chat.MAX_LINES + len(t["paragraphs"]) + 1 and f"{p['start']:4d} " in text


def test_small_helpers():
    assert trace.ranges([5, 3, 4, 9]) == [(3, 5), (9, 9)]
    assert chat.cite(4) == "[Line 4]" and chat.cite(4, 9, "A-B") == "[Lines 4-9, A-B]"
    assert len(chat.clean_history([{"role": "user", "text": "x" * 5000}] * 9)) == chat.MAX_TURNS
