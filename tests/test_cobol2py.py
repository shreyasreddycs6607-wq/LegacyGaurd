"""The translations of the online, DB2, IMS and MQ programs: the converter, the runtime they share, and each program
against GnuCOBOL. GnuCOBOL decides what is right."""
import shutil
import subprocess

import pytest

from runner import cobol2py, cobol2py_check, genrun, languages, mainframe, parity, programs
from runner.paths import ROOT
from runner.staged import validate
from tests.helpers import bug_files
from translations import _machine as m

needs_cobc = pytest.mark.skipif(shutil.which("cobc") is None, reason="needs GnuCOBOL")


@pytest.fixture(scope="module", autouse=True)
def copybooks():
    mainframe.write_copybooks()


def test_every_online_program_is_connected():
    assert sorted(cobol2py.converted()) == sorted(parity.ONLINE) and len(parity.ONLINE) == 30


BATCH = [m for m in cobol2py.batch() if m in programs.BATCH]


@pytest.mark.parametrize("mid", [*parity.ONLINE, *cobol2py.batch()])
def test_the_file_is_what_the_converter_writes_today(mid):
    assert cobol2py.path_of(mid).read_text(encoding="utf8") == cobol2py.convert(mid)


def other_languages(mid, cases):
    """The other languages come from one source, so one of them gets every case and the others share the cases out. Every case
    in every language: python -m runner.cobol2py_check --languages."""
    here = [k for k in ("c", *(k for k in languages.LANGS if k != "c")) if not languages.missing_tool(k, mid)]
    shows = cases
    for i, lang in enumerate(here):
        some = cases if i == 0 else cases[i - 1::max(1, len(here) - 1)]
        good, bad = parity.check(f"{lang}:correct", some, mod=mid), parity.check(f"{lang}:bug", shows, mod=mid)
        assert good["diffs"] == [] and good["tests_passed"] == len(some) > 0, (lang, good["diffs"][:2])
        assert bad["tests_passed"] < len(shows) and not any(d["field"] == "(crash)" for d in bad["diffs"]), lang
        found = {d["test_id"] for d in bad["diffs"]}
        shows = [c for c in shows if c["test_id"] in found][:2]


@needs_cobc
@pytest.mark.parametrize("mid", parity.ONLINE)
def test_translation_matches_gnucobol_and_the_planted_bug_is_caught(mid):
    genrun.build(mid)
    cases = cobol2py_check.golden(mid, randoms=4)
    assert len(cases) >= 5
    ok, why = cobol2py_check.compare(mid, cases)
    assert ok == len(cases), why
    written = [c for c in cases if not c["test_id"].startswith("random")]
    res = parity.check("bug", written, mod=mid)
    assert res["tests_passed"] < res["tests_run"]  # found by the tests LegacyGuard writes itself
    other_languages(mid, cases)


@needs_cobc
@pytest.mark.parametrize("mid", BATCH)
def test_batch_programs_match_gnucobol_in_every_language(mid):
    genrun.build(mid)
    cases = cobol2py_check.golden(mid, randoms=4)
    files = bug_files(mid)
    got = genrun.run(mid, files)
    cases.append({"test_id": "shows the bug", "files": files, "golden": {**got, "stdout": got["sysout"]}})
    ok, why = cobol2py_check.compare(mid, cases)
    assert ok == len(cases) >= 5, why
    other_languages(mid, cases)


def test_batch_programs_have_a_planted_bug_of_their_own():
    from translations import planted
    for mid in BATCH:
        text = (ROOT / f"translations/by_rule/{mid.lower()}_bug.py").read_text(encoding="utf8")
        assert f'planted("by_rule/{mid.lower()}"' in text and callable(planted)


@pytest.mark.skipif(bool(languages.missing_tool("c", "COBSWAIT")), reason="no C compiler")
def test_the_checker_reports_each_language(monkeypatch):
    monkeypatch.setattr(cobol2py_check, "golden", lambda mid: [{"test_id": "a", "files": {"SYSIN": ["00000007"]}, "golden": {"rc": 0, "stdout": ""}}])
    monkeypatch.setattr(languages, "LANGS", {"c": languages.LANGS["c"]})
    assert cobol2py_check.report("COBSWAIT", True).split("\n")[1].split() == ["c", "1/1", "match,", "planted", "bug", "found", "by", "1"]


def test_the_checker_reports_a_difference_and_a_crash(monkeypatch):
    files = {}
    good = {"test_id": "a", "files": files, "golden": __import__("translations.paudbunl", fromlist=["run"]).run(files)}
    bad = {**good, "test_id": "b", "golden": {**good["golden"], "rc": 77}}
    ok, why = cobol2py_check.compare("PAUDBUNL", [good, bad])
    assert ok == 1 and sum(why.values()) == 1 and "original '77'" in next(iter(why))
    monkeypatch.setattr(cobol2py, "convert", lambda mid: "def run(files):\n    raise KeyError('X')")
    ok, why = cobol2py_check.compare("PAUDBUNL", [good])
    assert ok == 0 and "KeyError: 'X'" in next(iter(why))


def test_a_statement_the_converter_does_not_know_is_refused():
    text = """       IDENTIFICATION DIVISION.
       PROGRAM-ID. T.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01  A PIC 9(4).
       PROCEDURE DIVISION.
       MAIN-P.
           TRANSMOGRIFY A.
"""
    with pytest.raises(cobol2py.Unknown):
        cobol2py.Converter("COSGN00C", text).convert()


# (picture of the sender, its bytes, picture of the receiver). Each one is run on GnuCOBOL and on the runtime.
MOVES = [
    ("S9(5)V99", "012345{", "S9(5)V99 COMP-3"), ("S9(5)V99", "012345}", "-ZZZZ9.99"), ("S9(5)V99", "       ", "+ZZ,ZZZ.99"),
    ("S9(5)V99", "012345N", "9(5)"), ("9(6)", "123456", "9(4)"), ("9(4)", "    ", "ZZZ9"), ("9(4)", "12 4", "S9(4) COMP"),
    ("9(4)", "0042", "X(6)"), ("X(6)", "  42  ", "9(5)"), ("X(6)", "12.5  ", "S9(5)V99"), ("X(4)", "ABCD", "X(6)"),
    ("X(6)", "ABCDEF", "X(3)"), ("S9(9)V99", "0000000000{", "+ZZZ,ZZZ,ZZZ.99"), ("S9(9)V99", "1234567890J", "S9(4)V99"),
    ("S9(5)", "0000A", "----9"), ("S9(5)", "0000J", "----9"), ("S9(5)V99", "0000001", "S9(9) COMP"), ("9(5)", "00000", "ZZZZZ"),
]


@needs_cobc
def test_moves_and_comparisons_follow_gnucobol(tmp_path):
    lay, prog = ["WORKING:"], ["PROCEDURE DIVISION.", "MAIN-P."]
    for i, (a, raw, b) in enumerate(MOVES):
        lay += [f"01 GA{i}", f"05 FSA{i} PIC {a}", f"01 GB{i}", f"05 FSB{i} PIC {b}"]
        prog += [f"    MOVE '{raw}' TO GA{i}.", f"    INITIALIZE GB{i}.", f"    MOVE FSA{i} TO FSB{i}.", f"    DISPLAY GB{i}."]
        prog += [f"    IF FSA{i} = ZERO DISPLAY '=' ELSE DISPLAY '#'."] if a[0] != "X" else []
    cbl = ["IDENTIFICATION DIVISION.", "PROGRAM-ID. PROBE.", "DATA DIVISION.", "WORKING-STORAGE SECTION.", *(x + "." for x in lay[1:]), *prog, "    GOBACK."]
    (tmp_path / "p.cbl").write_text("\n".join("       " + x for x in cbl) + "\n")
    subprocess.run(["cobc", "-x", "-std=ibm", "-fsign=EBCDIC", "-fdefaultbyte=32", "-o", "p", "p.cbl"], cwd=tmp_path, check=True)
    want = subprocess.run(["./p"], cwd=tmp_path, capture_output=True, check=True).stdout
    got, layout = b"", m.layout("\n".join(lay))

    def field(name, buf):
        it = layout.find(name)
        return m.Ref(buf, it.offset, it.size, it)
    for i, (a, raw, b) in enumerate(MOVES):
        src, dst = field(f"FSA{i}", bytearray(raw.encode())), field(f"FSB{i}", bytearray(b" " * layout.find(f"FSB{i}").size))
        m.initialize(dst)
        m.move(src, dst)
        got += dst.raw + b"\n"
        if a[0] != "X":
            got += (b"=" if src == m.ZEROS else b"#") + b"\n"
    assert got == want


def test_the_mutation_score_works_on_an_online_program():
    from engine.generate import encode_inputs
    from engine.layout_inputs import layout_tests
    from runner.mutate import score
    from translations import paudbunl
    files = [encode_inputs(t["inputs"], "PAUDBUNL") for t in layout_tests("PAUDBUNL")[:3]]
    res = score("PAUDBUNL", [{"test_id": f"T{i}", "files": f, "golden": paudbunl.run(f)} for i, f in enumerate(files)], limit=12)
    assert 0 < res["caught"] <= res["mutants"] == 12


def test_generated_code_from_a_model_may_not_use_this_runtime():
    with pytest.raises(ValueError):
        validate((ROOT / "translations/cosgn00c.py").read_text(encoding="utf8"))
    assert all(programs.BATCH[mid] == "region" for mid in parity.ONLINE)


# what only the batch programs need

def one_paragraph(data, body, files=None, mid="CBTRN02C", inputs=None):
    session = m.Session(m.Program(mid, "", []), inputs)
    return m.Machine(m.Program(mid, data, [], files=files), session), session


def test_storage_of_a_file_starts_as_zero_bytes_and_the_rest_as_spaces():
    w, _ = one_paragraph("FILE:\n01 A PIC X(3)\nWORKING:\n01 B PIC X(3)", None)
    assert (w["A"].raw, w["B"].raw) == (b"\0\0\0", b"   ")


@pytest.mark.parametrize("value, shown", [("492.00", "000000492.00 "), ("-1.5", "000000001.50-"), ("0", "000000000.00 ")])
def test_a_sign_at_the_end_of_a_picture(value, shown):
    w, _ = one_paragraph("WORKING:\n01 A PIC S9(9)V99\n01 B PIC 9(9).99-", None)
    m.move(m.Decimal(value), w["A"])
    m.move(w["A"], w["B"])
    assert w["B"].raw.decode() == shown


def test_part_and_mod():
    assert m.part("20220718", 5, 2) == "07" and m.mod(41, 20) == 1


def test_indexed_files_are_read_in_key_order_and_by_key():
    files = {"T": ("TCATBALF", "R", "S", "K", "")}
    rows = [f"{k:017d}".ljust(50) for k in (3, 1, 3)]
    w, session = one_paragraph("FILE:\n01 R\n05 K PIC X(17)\n05 V PIC X(33)\nWORKING:\n01 S PIC XX", None, files, inputs={"TCATBALF": rows})
    w.open("T", "I-O")
    m.move(f"{3:017d}", w["K"])
    assert w.find("T") and str(w["S"]) == "00"
    m.move("new", w["V"])
    assert w.rewrite("T") and not w.write("T") and str(w["S"]) == "22"
    m.move(f"{2:017d}", w["K"])
    assert not w.find("T") and str(w["S"]) == "23" and not w.rewrite("T")
    assert w.write("T")
    assert [r[:20] for r in session.outputs()["TCATBALF"]] == [f"{1:017d}   ", f"{2:017d}new", f"{3:017d}new"]


def test_abend_date_services_and_accept():
    w, session = one_paragraph("WORKING:\n01 A PIC S9(9) COMP", None)
    m.move(999, w["A"])
    for args in ([w["A"]], []):
        with pytest.raises(m.GoBack):
            w.abend(*args)
    assert session.lines == ["CEE3ABD: ABEND CODE +000000999", "CEE3ABD: ABEND (NO CODE GIVEN)"] and w["RETURN-CODE"] == 16
    assert m.today("DATE YYYYMMDD") == "20220718" and m.today("TIME") == "00000000" and m.today("DAY") == "22199"
    record = lambda kind, date, out: (kind + date.ljust(20) + out).encode().ljust(80)
    assert m._reformat_date(record("2", "2025-05-20", "2"))[1][22:32] == b"20250520  "
    assert b"INVALID INPUT" in m._reformat_date(record("9", "", "2"))[1] and b"INVALID OUTPUT" in m._reformat_date(record("1", "20250520", "9"))[1]
    text = lambda s: len(s).to_bytes(2, "big") + s.encode()
    assert m._check_date(text("2024-02-29"), text("YYYY-MM-DD"), b"", b"")[4] == bytes(12)
    assert m._check_date(text("2023-02-29"), text("YYYY-MM-DD"), b"", b"")[4][:4] == b"\0\3" + (2508).to_bytes(2, "big")


def test_a_missing_list_of_calls_is_reported_as_the_driver_does():
    from runner.paths import MISSING
    session = m.Session(m.Program("CSUTLDTC", "", []), {"CALLS": MISSING})
    assert session.result(0) == {"rc": 12, "stdout": "DRVDTC: CANNOT OPEN CALLS, STATUS 35", "RESULTS": []}
    session = m.Session(m.Program("CSUTLDTC", "", []), {"CALLS": ["x"]})
    session.called(3, "text")
    assert session.result(0) == {"rc": 0, "stdout": "CSUTLDTC RC +000000003: text", "RESULTS": ["text"]}
