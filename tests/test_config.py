import importlib

from engine import config


def test_ollama_backend_uses_one_local_model_at_no_cost(monkeypatch):
    monkeypatch.setenv("LG_BACKEND", "Ollama")
    monkeypatch.setenv("LG_ANALYSIS_MODEL", "gemini-3.5-flash")  # left over in .env: must not be used
    monkeypatch.setenv("LG_OLLAMA_MODEL", "qwen3:8b")
    try:
        c = importlib.reload(config)
        assert c.LOCAL and c.ANALYSIS_MODEL == c.GENERATION_MODEL == c.BASELINE_MODEL == "qwen3:8b" and c.PRICES["qwen3:8b"] == (0.0, 0.0)
    finally:
        monkeypatch.undo()
        assert importlib.reload(config).LOCAL is False


def test_model_names_come_from_dotenv(tmp_path, monkeypatch):
    monkeypatch.delenv("LG_GENERATION_MODEL", raising=False)
    monkeypatch.setattr("dotenv.load_dotenv", lambda *a, **k: monkeypatch.setenv("LG_GENERATION_MODEL", "from-dotenv"))
    try:
        assert importlib.reload(config).GENERATION_MODEL == "from-dotenv"
    finally:
        monkeypatch.undo()
        importlib.reload(config)
