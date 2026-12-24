"""engine/openai_client.py, against a fake OpenAI endpoint. No network and no real key needed."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from engine import openai_client as oac


@pytest.fixture
def server(monkeypatch):
    """A stand-in for api.openai.com: .reply is what it answers, .requests what it was sent."""
    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            # email.message.Message headers are case-insensitive on .get(), unlike a plain dict(self.headers)
            srv.requests.append({"authorization": self.headers.get("authorization"),
                                 "body": json.loads(self.rfile.read(int(self.headers["content-length"])))})
            code, body = srv.reply
            self.send_response(code)
            self.end_headers()
            self.wfile.write(json.dumps(body).encode())

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    srv.requests = []
    srv.reply = (200, {"choices": [{"finish_reason": "stop", "message": {"content": '{"ok": true}'}}],
                       "usage": {"prompt_tokens": 11, "completion_tokens": 3}})
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setattr(oac, "API_URL", f"http://127.0.0.1:{srv.server_port}/")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    yield srv
    srv.shutdown()
    srv.server_close()


def test_a_call_sends_the_schema_and_key_and_parses_the_reply(server):
    schema = {"type": "object"}
    assert oac.call("gpt-5-nano", "hello", schema) == ({"ok": True}, 11, 3)
    assert len(server.requests) == 1
    req = server.requests[0]
    assert req["authorization"] == "Bearer test-key"
    assert req["body"]["model"] == "gpt-5-nano" and req["body"]["messages"] == [{"role": "user", "content": "hello"}]
    assert req["body"]["response_format"]["json_schema"]["schema"] == schema


def test_no_key_is_refused_before_anything_is_sent(server, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(oac.OpenAIModelError, match="OPENAI_API_KEY is not set"):
        oac.call("gpt-5-nano", "p", {})
    assert server.requests == []


@pytest.mark.parametrize("reply,says", [
    ((401, {"error": "invalid api key"}), "refused the request"),
    ((200, {"choices": [{"finish_reason": "length", "message": {"content": '{"a": '}}]}), "ran out of room"),
    ((200, {"choices": [{"finish_reason": "stop", "message": {"content": "not json"}}]}), "valid JSON"),
    ((200, {"choices": []}), "no choices")])
def test_a_bad_answer_is_a_clear_error(server, reply, says):
    server.reply = reply
    with pytest.raises(oac.OpenAIModelError, match=says):
        oac.call("gpt-5-nano", "p", {})
