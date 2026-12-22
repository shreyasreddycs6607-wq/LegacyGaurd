import importlib

from runner import mutate
from runner.parity import TRANSLATIONS
from runner.paths import INPUT_KEYS, sample_records


def test_mutants_make_one_change_each():
    src = "def f(a):\n    return a < 3 and f'{a:05d}' and int(a)\n"
    got = {what: code for _, what, code in mutate.mutants(src)}
    assert set(got) == {"< became <=", "3 became 4", "leading zeros dropped", "int() became round() (rounding)"}
    assert "a <= 3" in got["< became <="] and "a < 3" in got["3 became 4"].replace("4", "3")
    assert "{a:5d}" in got["leading zeros dropped"]


def test_score_counts_caught_and_surviving_mutants():
    files = {k: sample_records(k) for k in INPUT_KEYS}
    golden = importlib.import_module(TRANSLATIONS["CBACT04C"]["correct"]).run(files)
    r = mutate.score("CBACT04C", [{"test_id": "T1", "files": {}, "golden": golden}], limit=12)
    assert r["mutants"] == 12 and r["of"] > 12 and r["caught"] + len(r["survivors"]) == 12
    assert all({"line", "change"} <= set(x) for x in r["survivors"])


def test_a_hanging_mutant_counts_as_caught(monkeypatch):
    monkeypatch.setattr(mutate, "_caught", lambda *a: __import__("time").sleep(5))
    files = {k: sample_records(k) for k in INPUT_KEYS}
    r = mutate.score("CBACT04C", [{"test_id": "T1", "files": files, "golden": {}}], limit=1, timeout=0.5)
    assert r["caught"] == 1 and r["survivors"] == []
