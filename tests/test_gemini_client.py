import pytest

from engine import config, db, gemini_client as gc


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(gc, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    monkeypatch.setattr(gc, "sleep", lambda s: None)
    monkeypatch.setenv("LG_REPLAY", "0")
    monkeypatch.setenv("LG_SIMULATE_429", "0")
    yield
    gc._client = None


class Fake:
    def __init__(self, fails=0):
        self.fails, self.calls = fails, 0

    def __call__(self, model, prompt, schema):
        self.calls += 1
        if self.calls <= self.fails:
            raise gc.RetryableError(429)
        return {"ok": True}, 10, 5


def test_cache_hit_makes_no_call():
    gc._client = f = Fake()
    assert gc.call_json("t", "p", {}, "m") == {"ok": True}
    assert gc.call_json("t", "p", {}, "m") == {"ok": True}
    assert f.calls == 1
    rows = db.query("SELECT cache_hit, tokens_in FROM gemini_calls ORDER BY id")
    assert [r["cache_hit"] for r in rows] == [0, 1]


def test_replay_miss(monkeypatch):
    gc._client = Fake()
    monkeypatch.setenv("LG_REPLAY", "1")
    with pytest.raises(gc.ReplayMiss):
        gc.call_json("t", "new prompt", {}, "m")


def test_429_then_success():
    gc._client = f = Fake(fails=2)
    events = []
    assert gc.call_json("t", "p2", {}, "m", on_event=events.append) == {"ok": True}
    assert f.calls == 3 and len(events) == 2
    assert db.query("SELECT retries FROM gemini_calls")[0]["retries"] == 2


def test_429_five_times():
    gc._client = Fake(fails=5)
    with pytest.raises(gc.GeminiUnavailable):
        gc.call_json("t", "p3", {}, "m")


def test_simulate_429_falls_back_to_cache(monkeypatch):
    gc._client = Fake()
    gc.call_json("t", "p4", {}, "m")
    monkeypatch.setenv("LG_SIMULATE_429", "1")
    events = []
    assert gc.call_json("t", "p4", {}, "m", on_event=events.append) == {"ok": True}
    assert events[-1] == "Gemini quota reached - using saved replies"
    assert sum("retry" in e for e in events) == 4


def test_vertex_mode_uses_project_not_api_key(monkeypatch):
    calls = {}

    class FakeClient:
        def __init__(self, **kw):
            calls.update(kw)

    class FakeGenai:
        Client = FakeClient

    monkeypatch.setenv("GEMINI_USE_VERTEX", "1")
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "client-proj")
    monkeypatch.delenv("GOOGLE_CLOUD_LOCATION", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert gc.key_loaded() is True
    gc.make_client(FakeGenai)
    assert calls == {"vertexai": True, "project": "client-proj", "location": "us-central1"}


def test_default_mode_uses_api_key(monkeypatch):
    calls = {}

    class FakeClient:
        def __init__(self, **kw):
            calls.update(kw)

    class FakeGenai:
        Client = FakeClient

    monkeypatch.delenv("GEMINI_USE_VERTEX", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    gc.make_client(FakeGenai)
    assert calls == {"api_key": "test-key"}


def test_a_cut_off_reply_is_retried(monkeypatch):
    import types
    texts = ['{"a": "cut', '{"a": 1}']
    models = types.SimpleNamespace(generate_content=lambda **k: types.SimpleNamespace(text=texts.pop(0), usage_metadata=None))
    monkeypatch.setattr(gc, "make_client", lambda genai: types.SimpleNamespace(models=models))
    monkeypatch.setattr(gc, "_client", gc._real_client())
    assert gc.call_json("t", "p", {}, "m") == {"a": 1} and texts == []
    texts += [None, "{", '{"a": 2}']
    with pytest.raises(gc.GeminiUnavailable, match="cut off"):  # once more, not four times
        gc.call_json("t", "p2", {}, "m")
    assert len(texts) == 1


def test_the_per_minute_limit_is_waited_out(monkeypatch):
    waits = []
    monkeypatch.setattr(gc, "sleep", waits.append)
    msgs = ["limit: 15 ... requests per minute limit exceeded. Please retry in 53.0s."]

    def model(*a):
        if msgs:
            raise gc.RetryableError(429, msgs.pop())
        return {"ok": 1}, 1, 1
    gc._client = model
    assert gc.call_json("t", "p", {}, "m") == {"ok": 1} and waits == [54.0]
    assert gc._asked_wait("requests per day limit exceeded. Please retry in 40000s.") == 0


@pytest.mark.parametrize("error, tries, says", [("ReadTimeout", 2, "no answer within"), ("ConnectError", 5, "connection failed")])
def test_a_stalled_or_dropped_connection_ends_with_a_clear_message(monkeypatch, error, tries, says):
    import types
    import httpx
    calls = []

    def generate_content(**k):
        calls.append(k["config"]["http_options"]["timeout"])
        raise getattr(httpx, error)("x")
    monkeypatch.setattr(gc, "make_client", lambda genai: types.SimpleNamespace(models=types.SimpleNamespace(generate_content=generate_content)))
    monkeypatch.setattr(gc, "_client", gc._real_client())
    with pytest.raises(gc.GeminiUnavailable, match=says):
        gc.call_json("t", "p", {}, "m")
    assert calls == [gc.config.GEMINI_TIMEOUT * 1000] * tries


def test_only_the_generate_task_moves_to_openai(monkeypatch):
    """LG_BACKEND=openai stands in for one feature only (test-input generation): every other task,
    "generate" included when the flag is off, must still reach Gemini, never OpenAI."""
    monkeypatch.setattr(config, "OPENAI_BACKEND", True)
    calls = []
    monkeypatch.setattr(gc.openai_client, "call", lambda model, prompt, schema: (calls.append(model) or ({"ok": True}, 7, 2)))
    monkeypatch.setattr(gc, "_real_client", lambda: pytest.fail("the generate task must not build a Gemini client"))
    assert gc.call_json("generate", "p", {}, "gpt-5-nano") == {"ok": True}
    assert calls == ["gpt-5-nano"]

    gc._client = f = Fake()  # any other task: OpenAI must be left alone, Gemini (faked here) answers as always
    assert gc.call_json("analyze", "p2", {}, "m") == {"ok": True}
    assert f.calls == 1


def test_provider_says_openai_only_for_the_generate_task(monkeypatch):
    monkeypatch.setattr(config, "LOCAL", False)
    monkeypatch.setattr(config, "OPENAI_BACKEND", True)
    assert gc.provider("generate") == "OpenAI"
    assert gc.provider("analyze") == gc.provider("suggest_fix") == gc.provider() == "Gemini"


def test_a_used_up_daily_quota_is_not_retried(monkeypatch):
    calls = []

    def spent(*_):
        calls.append(1)
        raise gc.RetryableError(429, "Generate content requests per day limit exceeded")
    gc._client = spent
    with pytest.raises(gc.GeminiUnavailable):
        gc.call_json("t", "a daily quota", {}, "m")
    assert len(calls) == 1
