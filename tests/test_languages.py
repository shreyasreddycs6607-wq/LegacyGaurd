"""CBACT04C in other languages: each program against GnuCOBOL on the same inputs, and its version with a planted bug."""
import pytest

from engine.fresh import fresh_cases
from runner import languages
from runner.parity import check, full_inputs
from runner.paths import MISSING
from runner.run import run_test
from tests.helpers import starter_tcat

HERE = [pytest.param(k, marks=pytest.mark.skipif(bool(languages.missing_tool(k)), reason=f"{languages.missing_tool(k)} is not installed"))
        for k in languages.LANGS]


def case(name, files):
    r = run_test(files)
    return {"test_id": name, "files": files, "golden": {**r, "stdout": r.get("sysout", "")}}


@pytest.fixture(scope="module")
def cases():
    start = full_inputs("CBACT04C", {"TCATBALF": starter_tcat()})
    cards = start["XREFFILE"]
    first = next(r for r in cards if r[25:36] == "00000000001")
    low, high = ([n * 16 + first[16:]] for n in "09")  # two more cards for that account, one on each side in key order
    known = [case("starter", start), case("sample", {})]
    return known + [case("cards after", {**start, "XREFFILE": cards + low + high}), case("cards before", {**start, "XREFFILE": high + low + cards}),
                    *(case(f"no {k}", {**start, k: MISSING}) for k in ("TCATBALF", "XREFFILE", "DISCGRP", "ACCTFILE", "TRANSACT")),
                    *fresh_cases("CBACT04C", known, n=60, seed=7)]


@pytest.mark.parametrize("lang", HERE)
def test_the_correct_version_matches_the_original_and_the_planted_bug_is_caught(lang, cases):
    good, bad = check(f"{lang}:correct", cases), check(f"{lang}:bug", cases)
    assert good["diffs"] == [] and good["tests_passed"] == len(cases) > 40
    assert (good["translation"], good["language"]) == ("correct", lang)
    assert {d["test_id"] for d in bad["diffs"]} >= {"starter"}
    assert not any(d["field"] == "(crash)" for d in bad["diffs"])


@pytest.mark.parametrize("lang", HERE)
def test_an_input_that_stops_the_program_does_not_hide_the_others(lang, cases):
    broken = {**cases[0]["files"], "TCATBALF": [r[:17] + "?" * 11 + r[28:] for r in cases[0]["files"]["TCATBALF"]]}
    got = check(f"{lang}:correct", [cases[0], {**cases[0], "test_id": "bad", "files": broken}, cases[1]])
    assert got["tests_passed"] == 2
    assert [(d["test_id"], d["field"]) for d in got["diffs"]] == [("bad", "(crash)")]


def test_each_bug_is_one_changed_line_and_the_list_says_where():
    for item in languages.listing("CBACT04C"):
        good, bad = (languages.source_of(item["id"], w).splitlines() for w in ("correct", "bug"))
        assert [n for n, (a, b) in enumerate(zip(good, bad, strict=True), 1) if a != b] == [item["bug"]["line"]]
    assert languages.listing("CBTRN02C") == []


def test_the_programs_do_not_see_the_servers_keys(monkeypatch, tmp_path):
    monkeypatch.setenv("GEMINI_API_KEY", "secret")
    assert "secret" not in languages._env(tmp_path).values()


def test_rust_installed_with_rustup_is_found_from_the_temporary_home(monkeypatch, tmp_path):
    (tmp_path / ".rustup").mkdir()
    monkeypatch.delenv("RUSTUP_HOME", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    assert languages._env("/x")["RUSTUP_HOME"] == str(tmp_path / ".rustup")


def test_a_language_without_its_tool_is_listed_with_the_reason(monkeypatch, tmp_path):
    monkeypatch.setattr(languages, "BUILD", tmp_path)
    monkeypatch.setattr(languages.shutil, "which", lambda name: None)
    assert all(not i["ready"] and "not installed" in i["reason"] for i in languages.listing("CBACT04C"))


def test_an_unknown_language_is_refused():
    assert "No translation" in check("cobol:correct", [])["error"]
