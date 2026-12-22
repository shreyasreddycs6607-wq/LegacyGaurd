"""The local backend, against a fake Ollama server on localhost. No model and no network needed."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from engine import config, db, gemini_client as gc, ollama_client as oc


@pytest.fixture
def server(monkeypatch, tmp_path):
    """A stand-in for Ollama: .models is what is installed, .reply what it answers, .chats what it was sent."""
    class H(BaseHTTPRequestHandler):
        def _send(self, code, body):
            self.send_response(code)
            self.end_headers()
            self.wfile.write(json.dumps(body).encode())

        def do_GET(self):
            self._send(200, {"models": srv.models})

        def do_POST(self):
            srv.chats.append(json.loads(self.rfile.read(int(self.headers["content-length"]))))
            self._send(*srv.reply)

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    srv.models, srv.chats = [{"name": "qwen:7b"}, {"name": "far:7b", "remote_host": "https://ollama.com"}, {"name": "tiny:latest"}], []
    srv.reply = (200, {"message": {"content": '{"ok": true}'}, "done_reason": "stop", "prompt_eval_count": 11, "eval_count": 3})
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("LG_OLLAMA_URL", f"http://127.0.0.1:{srv.server_port}/")
    monkeypatch.setattr(config, "LOCAL", True)
    monkeypatch.setattr(config, "GENERATION_MODEL", "qwen:7b")
    monkeypatch.setattr(gc, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    monkeypatch.setattr(gc, "_client", None)
    monkeypatch.setattr(gc, "_real_client", lambda: pytest.fail("the local backend must never build a Gemini client"))
    monkeypatch.setenv("LG_REPLAY", "0")
    monkeypatch.setenv("LG_SIMULATE_429", "0")
    monkeypatch.setenv("GEMINI_API_KEY", "present-but-unused")
    yield srv
    srv.shutdown()
    srv.server_close()


def test_a_local_call_is_cached_and_logged_like_a_gemini_one(server):
    assert gc.provider() == "Ollama" and gc.backend_problem() is None
    schema = {"type": "object"}
    assert gc.call_json("analyze", "hello", schema, "qwen:7b") == {"ok": True} == gc.call_json("analyze", "hello", schema, "qwen:7b")
    assert len(server.chats) == 1
    sent = server.chats[0]
    assert sent["format"] == schema and sent["truncate"] is False and sent["options"]["num_ctx"] == 32768
    assert [(r["model"], r["tokens_in"], r["cache_hit"]) for r in db.query("SELECT * FROM gemini_calls ORDER BY id")] == \
        [("qwen:7b", 11, 0), ("qwen:7b", 11, 1)]


@pytest.mark.parametrize("model,says", [("far:7b", "cloud model"), ("nope:1b", "ollama pull nope:1b"), ("qwen3:480b-cloud", "cloud model")])
def test_cloud_and_missing_models_are_refused_before_anything_is_sent(server, model, says):
    with pytest.raises(gc.GeminiUnavailable, match=says):
        gc.call_json("t", "secret source", {}, model)
    assert server.chats == []


def test_a_model_name_without_a_tag_means_latest(server):
    assert oc.problem("tiny") is None


@pytest.mark.parametrize("url,ok", [
    ("http://localhost:11434", True), ("http://127.0.0.1:1", True), ("http://172.28.176.1:11434", True), ("http://[::1]:11434", True),
    ("http://host.docker.internal:11434", True), ("https://ollama.com", False), ("http://8.8.8.8:11434", False),
    ("http://localhost.evil.com", False), ("http://localhost@evil.com", False), ("nonsense", False)])
def test_only_this_machine_or_a_private_network_counts_as_local(url, ok):
    assert oc.is_private(url) is ok


def test_a_public_address_is_never_contacted(server, monkeypatch):
    monkeypatch.setenv("LG_OLLAMA_URL", "https://ollama.com")
    monkeypatch.setattr(oc, "_open", lambda *a, **k: pytest.fail("contacted a public address"))
    with pytest.raises(gc.GeminiUnavailable, match="Nothing was sent"):
        gc.call_json("t", "secret source", {}, "qwen:7b")


@pytest.mark.parametrize("reply,says", [
    ((400, {"error": "request (3036 tokens) exceeds the available context size"}), "exceeds the available context"),
    ((200, {"message": {"content": '{"a": '}, "done_reason": "length"}), "ran out of room"),
    ((200, {"message": {"content": "sorry"}, "done_reason": "stop"}), "valid JSON")])
def test_a_bad_answer_is_an_error_not_a_fallback_to_gemini(server, reply, says):
    server.reply = reply
    with pytest.raises(gc.GeminiUnavailable, match=says):
        gc.call_json("t", "p", {}, "qwen:7b")
    assert not list(gc.CACHE.glob("*")) and says in db.query("SELECT error FROM gemini_calls")[0]["error"]


def test_ollama_not_running_says_so(server, monkeypatch):
    monkeypatch.setenv("LG_OLLAMA_URL", "http://127.0.0.1:9")
    assert "does not answer" in gc.backend_problem()


def test_gemini_stays_the_default(monkeypatch):
    monkeypatch.setattr(config, "LOCAL", False)
    monkeypatch.delenv("GEMINI_USE_VERTEX", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert gc.provider() == "Gemini" and gc.backend_problem() == "API key missing"


def test_local_replies_are_limited_to_the_arms_asked_for(server, monkeypatch):
    from engine import analyze, generate
    seen = []
    monkeypatch.setattr(analyze, "call_json", lambda t, p, schema, *a: seen.append(schema) or {})
    monkeypatch.setattr(generate, "call_json", lambda t, p, schema, *a: seen.append(schema) or {})
    monkeypatch.setattr(analyze, "out_path", lambda mid: gc.CACHE.parent / "analysis.json")
    a = analyze.analyze(mid="CBACT02C")
    ids = [x["id"] for b in a["branches"] for x in b["arms"]]
    generate.generate(a, ids[:2], [], mid="CBACT02C")
    arms, tests = seen[0]["properties"]["arms"], seen[1]["properties"]["tests"]
    assert arms["items"]["properties"]["id"]["enum"] == ids and arms["minItems"] == len(ids) <= arms["maxItems"]
    assert tests["items"]["properties"]["target_arm"]["enum"] == ids[:2]
    monkeypatch.setattr(config, "LOCAL", False)  # Gemini's request is unchanged
    analyze.analyze(mid="CBACT02C")
    assert seen[2] is analyze.SCHEMA and "enum" not in analyze.SCHEMA["properties"]["arms"]["items"]["properties"]["id"]
