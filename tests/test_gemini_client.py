import pytest

from engine import db, gemini_client as gc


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
