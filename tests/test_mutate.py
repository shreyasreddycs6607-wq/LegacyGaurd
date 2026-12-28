import importlib

import pytest

from runner import mutate
from runner.parity import TRANSLATIONS
from runner.paths import INPUT_KEYS, sample_records


def test_mutants_make_one_change_each():
    src = "def f(a):\n    return a < 3 and f'{a:05d}' and int(a)\n"
    got = {what: code for _, what, code in mutate.mutants(src)}
    assert set(got) == {"and became or", "< became <=", "3 became 4", "leading zeros dropped", "int() became round() (rounding)"}
    assert "a <= 3" in got["< became <="] and "a < 3" in got["3 became 4"].replace("4", "3")
    assert "{a:5d}" in got["leading zeros dropped"]


def test_score_counts_caught_and_surviving_mutants():
    files = {k: sample_records(k) for k in INPUT_KEYS}
    golden = importlib.import_module(TRANSLATIONS["CBACT04C"]["correct"]).run(files)
    r = mutate.score("CBACT04C", [{"test_id": "T1", "files": {}, "golden": golden}], limit=12)
    assert r["mutants"] == 12 and r["of"] > 12 and r["caught"] + len(r["survivors"]) == 12
    assert all({"line", "change"} <= set(x) for x in r["survivors"])


def test_a_hanging_mutant_counts_as_caught(monkeypatch):
    monkeypatch.setattr(mutate, "_child_catchers", lambda conn, *a: (conn.send("ready"), __import__("time").sleep(30)))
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


def test_conditions_and_boolean_operators_are_mutated():
    src = "def run(files):\n    ok = files and len(files) > 1\n    if ok:\n        return 1\n    return 2 if files else 3\n"
    got = {(line, what) for line, what, _ in mutate.mutants(src)}
    assert {(2, "and became or"), (3, "condition negated"), (5, "condition negated"), (2, "> became >=")} <= got
    code = next(c for line, what, c in mutate.mutants(src) if (line, what) == (3, "condition negated"))
    assert "if not ok" in code


def test_catchers_say_which_test_notices_which_change():
    from runner.run import run_test
    cases = []
    for tid, rec in (("T1", "20240229"), ("T2", "2024-02-29")):
        files = {"CALLS": [rec.ljust(10) + "YYYY-MM-DD"]}
        r = run_test(files, module="CSUTLDTC")
        cases.append({"test_id": tid, "files": files, "golden": {"RESULTS": r["RESULTS"], "stdout": r["sysout"], "rc": r["rc"]}})
    by = mutate.catchers("CSUTLDTC", cases)
    assert 0 < len(by) <= 150 and any(m["caught_by"] == ["T2"] for m in by.values()) and any(not m["caught_by"] for m in by.values())
    i = next(i for i, m in by.items() if m["caught_by"])
    assert mutate.catchers("CSUTLDTC", cases, [i]) == {i: by[i]}


def test_a_hang_is_blamed_on_the_test_that_causes_it(monkeypatch):
    def child(conn, *_):
        conn.send("ready")
        conn.send(False)
        __import__("time").sleep(30)
    monkeypatch.setattr(mutate, "_child_catchers", child)
    files = {k: sample_records(k) for k in INPUT_KEYS}
    cases = [{"test_id": t, "files": files, "golden": {}} for t in ("T1", "T2", "T3")]
    assert [m["caught_by"] for m in mutate.catchers("CBACT04C", cases, [0, 1], timeout=0.5).values()] == [["T2"], ["T2"]]


def test_a_changed_copy_is_written_only_when_it_is_asked_for(monkeypatch):
    src = "def run(files):\n    a = 5\n    return {'n': a < 6}\n"
    assert mutate.sites(src) == [(line, what) for line, what, _ in mutate.mutants(src)]
    assert mutate.mutant(src, 0) == mutate.mutants(src)[0][2]
    monkeypatch.setattr(mutate, "mutants", lambda *a: pytest.fail("wrote every copy"))
    files = {k: sample_records(k) for k in INPUT_KEYS}
    golden = importlib.import_module(TRANSLATIONS["CBACT04C"]["correct"]).run(files)
    cases = [{"test_id": t, "files": files, "golden": golden} for t in ("T1", "T2")]
    every = mutate.catchers("CBACT04C", cases, limit=6)
    one = mutate.catchers("CBACT04C", cases, limit=6, first=True)
    assert {i for i, m in every.items() if m["caught_by"]} == {i for i, m in one.items() if m["caught_by"]}
    assert max(len(m["caught_by"]) for m in every.values()) == 2 and max(len(m["caught_by"]) for m in one.values()) == 1
