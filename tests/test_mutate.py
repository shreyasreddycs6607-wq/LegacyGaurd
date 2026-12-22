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


def test_edit_line_replaces_one_line_or_refuses():
    assert mutate.edit_line("a = 1\nb = 2\n", 2, "b = 3") == "a = 1\nb = 3\n"
    for line, text in [(9, "x"), (1, "a = (")]:
        try:
            mutate.edit_line("a = 1\n", line, text)
            raise AssertionError("should refuse")
        except ValueError:
            pass


def test_try_code_names_the_tests_that_catch_a_change_and_survives_hangs():
    files = {k: sample_records(k) for k in INPUT_KEYS}
    good = importlib.import_module(TRANSLATIONS["CBACT04C"]["correct"]).run(files)
    cases = [{"test_id": "T1", "files": {}, "golden": good}]
    src = mutate.source_of("CBACT04C")
    assert mutate.try_code("CBACT04C", src, cases)["caught_by"] == []
    boom = src + "\nrun = lambda files: 1/0\n"
    r = mutate.try_code("CBACT04C", boom, cases)
    assert r["caught_by"] == ["T1"] and "ZeroDivisionError" in r["diffs"][0]["actual"]
    hang = src + "\ndef run(files):\n    while True: pass\n"
    r = mutate.try_code("CBACT04C", hang, cases, timeout=2)
    assert r["timed_out"] and r["caught_by"] == ["T1"]
