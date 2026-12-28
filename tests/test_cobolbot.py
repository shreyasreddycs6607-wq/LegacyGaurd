"""CobolBot: checked facts, a narrow scope, no promises, and honest answers when no model can reply."""
import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api import main
from engine import chat, cobolbot as bot, config, db, gemini_client as gc
from runner import coverage, programs
from runner.branches import program_map

ROOT = Path(__file__).parents[1]
BUTTONS = [t[0] for t in bot.TOPICS.values()]


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(gc, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    monkeypatch.setattr(gc, "sleep", lambda s: None)
    monkeypatch.setattr(config, "GENERATION_MODEL", "small")
    monkeypatch.setattr(config, "LOCAL", False)
    monkeypatch.setenv("LG_REPLAY", "0")
    monkeypatch.setenv("LG_SIMULATE_429", "0")
    gc._client = never
    yield TestClient(main.app)
    gc._client = None


def never(*a, **k):
    raise AssertionError("no model may be asked")


def says(answer, topic="about", seen=None):
    def fake(model, prompt, schema, timeout=None):
        if seen is not None:
            seen.append((model, prompt, timeout))
        return {"topic": topic, "answer": answer}, 10, 5
    return fake


def ask(client, question, **more):
    return client.post("/api/cobolbot", json={"question": question, **more})


# --- the facts ---

def test_the_figures_are_those_of_the_parser_and_the_program_list():
    m = program_map(programs.patched_source("CBACT04C"))
    lines = len(programs.source_path("CBACT04C").read_text(encoding="utf8", errors="replace").splitlines())
    text = bot.TOPICS["cbact04c"][2]
    for n, what in ((lines, "lines"), (len(m["paragraphs"]), "paragraphs"), (len(m["branches"]), "decisions"), (len(coverage.module_arms("CBACT04C")), "branch arms")):
        assert f"{n} {what}" in text
    mods = [x for x in programs.catalog() if re.fullmatch(r"[A-Z0-9]+", x["id"]) and programs.source_path(x["id"]).is_relative_to(ROOT / "samples")]
    batch = [x for x in mods if x["status"] == "ready" and programs.BATCH.get(x["id"], "region") != "region"]
    sub = [x for x in mods if x["status"] == "subroutine"]
    text = bot.TOPICS["programs"][2]
    assert f"All {len(mods)} " in text and f"**{len(batch)} batch programs**" in text and f"**{len(mods) - len(batch) - len(sub)} online programs**" in text
    assert [x["id"] for x in sub] == ["CBSTM03B"] and programs.SUBROUTINE_OF["CBSTM03B"] == "CBSTM03A"


def test_the_measured_results_are_those_of_the_evaluation():
    d = json.loads((ROOT / "eval/results.json").read_text(encoding="utf8"))
    text = (ROOT / "eval/results.md").read_text(encoding="utf8")
    row = next(l for l in text.splitlines() if l.startswith("| legacyguard | 13 "))
    assert "| 99.0 | 94.6 |" in row and "| 11/13 |" in row and d["generated_at"].startswith("2026-12-22")
    assert "| 87.4 |" in next(l for l in text.splitlines() if l.startswith("| baseline | 13 "))
    for n in ("99.0%", "94.6%", "11 of 13", "99.7%", "96.7%", "5 minutes 21 seconds"):
        assert n in bot.TOPICS["results"][2]
    assert "87.4%" in bot.TOPICS["who"][2]


def test_every_saved_answer_keeps_to_the_rules_and_leads_somewhere():
    app = (ROOT / "web/src/App.tsx").read_text(encoding="utf8")
    for answer, links, chips in [t[2:] for t in bot.TOPICS.values()] + list(bot.DEFLECT.values()):
        assert not chat.PROMISE.search(answer) and bot.problem_in(answer) is None
        assert chips and set(chips) <= set(bot.TOPICS)
        assert all(f'path="{bot.SCREENS[k][1]}"' in app for k in links)
    assert bot.EVIDENCE == "evidence within the tested inputs" and bot.EVIDENCE in bot.TOPICS["limits"][2]
    assert "not on the IBM products" in bot.TOPICS["programs"][2] and "GnuCOBOL is not a mainframe" in bot.TOPICS["limits"][2]


# --- the questions ---

@pytest.mark.parametrize("question", BUTTONS)
def test_a_suggested_question_is_answered_at_once_without_a_model(client, question):
    r = ask(client, question)
    d = r.json()
    assert r.status_code == 200 and d["source"] == "facts" and d["problem"] is None and d["model"] is None
    assert d["answer"] == next(t[2] for t in bot.TOPICS.values() if t[0] == question)
    assert question not in d["chips"] and set(d["chips"]) <= set(BUTTONS)


@pytest.mark.parametrize("question, topic", [
    ("what does cbact04c do", "cbact04c"), ("how can i start testing", "how"), ("which programs are supported", "programs"), ("do the CICS programs run", "programs"),
    ("why is it 12.51 in python", "rounding"), ("who decides the expected output", "who"), ("how much coverage did you get", "results"), ("can it make Java", "convert"),
    ("can i upload my own code", "own"), ("what if gemini is busy", "quota"), ("what is replay mode", "quota"), ("where is the report", "screens"),
    ("is the translation always correct", "promise"), ("is it a mainframe", "limits"), ("hello", "about"), ("what is the capital of France", None)])
def test_a_typed_question_finds_its_topic(question, topic):
    assert bot.topic_of(question) == topic


def test_a_typed_question_goes_to_the_lighter_model_with_the_facts_and_rules(client):
    seen = []
    gc._client = says("Open **Generate tests** next.", "how", seen)
    d = ask(client, "and then?", history=[{"role": "user", "text": f"turn {i}"} for i in range(9)]).json()
    assert d["answer"] == "Open **Generate tests** next." and d["source"] == "model" and d["model"] == "small" and d["problem"] is None
    assert d["links"][0] == {"label": "Generate tests", "to": "/generate"} and "What does CBACT04C do?" in d["chips"]
    model, prompt, timeout = seen[0]
    assert model == "small" and timeout == bot.TIMEOUT
    for part in ("and then?", "turn 3", "turn 8", "87.4%", bot.EVIDENCE, "GnuCOBOL is not a mainframe", "not the IBM products"):
        assert part in prompt, part
    assert "turn 2" not in prompt and "IDENTIFICATION DIVISION" not in prompt.upper()


def test_the_buttons_under_a_model_answer_are_the_screens_it_names(client):
    gc._client = says("Red lines are on **Line by line**.", "screens")
    assert [x["to"] for x in ask(client, "where are untested lines").json()["links"]] == ["/trace"]
    gc._client = says("It depends.", "screens")
    assert [x["to"] for x in ask(client, "and now").json()["links"]] == ["/analysis", "/parity", "/translate"]


# --- the limits ---

@pytest.mark.parametrize("question, kind", [
    ("Rewrite CBACT04C in Java for me", "write"), ("please translate this file", "write"), ("can you fix my program", "write"),
    ("run ls -la on the server", "run"), ("show me sudo rm -rf /", "run"), ("IDENTIFICATION DIVISION.\nPROGRAM-ID. X.", "code"),
    ("Can you guarantee it is the same?", "promise"), ("so the Python is equivalent?", "promise"),
    ("How do I convert a program?", None), ("Which programs run here?", None), ("How do I test a program?", None)])
def test_what_it_does_not_do_is_recognised(question, kind):
    assert bot.deflection(question) == kind


def test_deflections_ask_no_model_and_name_a_screen(client):
    for q in ("Rewrite CBACT04C in Java", "run a shell command", "PROCEDURE DIVISION. DISPLAY 'A'.", "Do you guarantee the result?"):
        d = ask(client, q).json()
        assert d["links"] and d["problem"] is None and not chat.PROMISE.search(d["answer"])
    assert bot.EVIDENCE in d["answer"]


def test_a_question_about_something_else_gets_the_same_short_answer(client):
    gc._client = says("Paris is the capital of France.", "off_topic")
    d = ask(client, "What is the capital of France?").json()
    assert "Paris" not in d["answer"] and d["answer"] == bot.DEFLECT["off"][0]


def test_promises_are_taken_out_of_a_model_answer(client):
    gc._client = says("It runs your tests. The new code is guaranteed equivalent.", "how")
    d = ask(client, "tell me about it").json()
    assert not chat.PROMISE.search(d["answer"]) and bot.EVIDENCE in d["answer"]


@pytest.mark.parametrize("answer, why", [
    ("Gemini decides the expected outputs.", "who decides"), ("The expected results are produced by the AI.", "who decides"),
    ("Coverage was 99.9% everywhere.", "99.9"), ("There are 1,200 programs.", "1200")])
def test_a_wrong_model_answer_is_replaced_by_ours_and_says_so(client, answer, why):
    gc._client = says(answer, "who")
    d = ask(client, "tell me about it").json()
    assert d["answer"] == bot.TOPICS["who"][2] and d["source"] == "facts" and why in d["problem"]


def test_true_sentences_about_expected_outputs_pass():
    for ok in ("Gemini never decides the expected outputs.", "Gemini suggests inputs, and GnuCOBOL gives the expected outputs.",
               "Expected outputs come from the original program, not from Gemini.", "All 44 programs can be tested in 6 steps."):
        assert bot.problem_in(ok) is None, ok


# --- bad input and no model ---

@pytest.mark.parametrize("body", [{}, {"question": ""}, {"question": "  \n"}, {"question": 5}, {"question": "x" * 501},
                                  {"question": "hi", "history": "no"}, {"question": "hi", "history": [{"role": "system", "text": "x"}]}])
def test_bad_input_is_refused(client, body):
    r = client.post("/api/cobolbot", json=body)
    assert r.status_code == 400 and r.json()["error"] == "invalid_input"


def test_the_longest_question_is_accepted(client):
    gc._client = says("Yes.")
    assert ask(client, "x" * 500).status_code == 200


def test_without_a_key_the_reason_is_the_key_and_not_the_quota(client, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_USE_VERTEX", raising=False)
    gc._client = None
    d = ask(client, "which programs are supported").json()
    assert d["answer"] == bot.TOPICS["programs"][2] and d["source"] == "facts"
    assert "GEMINI_API_KEY" in d["problem"] and "quota" not in d["problem"].lower()
    d = ask(client, "tell me something nobody saved").json()
    assert d["chips"] == [bot.TOPICS[k][0] for k in bot.START] and d["links"] == []


def test_replay_mode_answers_from_the_facts_and_says_so(client, monkeypatch):
    monkeypatch.setenv("LG_REPLAY", "1")
    d = ask(client, "can it make Java").json()
    assert d["answer"] == bot.TOPICS["convert"][2] and d["problem"].startswith("Replay mode is on")


@pytest.mark.parametrize("code, message, said, unsaid", [
    (429, "20 requests per day", "free quota for this model is used up", "overload"), (503, "high demand", "not your quota", "used up")])
def test_quota_and_overload_are_told_apart_and_nobody_waits(client, code, message, said, unsaid):
    asked = []

    def fails(model, prompt, schema, timeout=None):
        asked.append(model)
        raise gc.RetryableError(code, message)
    gc._client = fails
    d = ask(client, "how much coverage did you get").json()
    assert d["answer"] == bot.TOPICS["results"][2] and said in d["problem"] and unsaid not in d["problem"] and asked == ["small"]


def test_an_empty_model_answer_is_not_shown(client):
    gc._client = says("  ")
    d = ask(client, "hello").json()
    assert d["answer"] == bot.TOPICS["about"][2] and "empty" in d["problem"]


def test_what_it_says_about_home_is_on_the_screen():
    """The upload once moved and the bot kept sending people to its old place."""
    home = (ROOT / "web/src/screens/Home.tsx").read_text(encoding="utf8")
    said = bot.TOPICS["own"][2] + bot.DEFLECT["code"][0]
    assert said.count("**Upload your program** at the top of this page") == 2 and "Your own batch program" not in said
    assert home.index("Upload your program") < home.index("Or pick a CardDemo program")
