import importlib

from engine import config


def test_model_names_come_from_dotenv(tmp_path, monkeypatch):
    monkeypatch.delenv("LG_GENERATION_MODEL", raising=False)
    monkeypatch.setattr("dotenv.load_dotenv", lambda *a, **k: monkeypatch.setenv("LG_GENERATION_MODEL", "from-dotenv"))
    try:
        assert importlib.reload(config).GENERATION_MODEL == "from-dotenv"
    finally:
        monkeypatch.undo()
        importlib.reload(config)
