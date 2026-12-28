"""The translations of the online, DB2, IMS and MQ programs: the converter, the runtime they share, and each program
against GnuCOBOL. GnuCOBOL decides what is right."""
import shutil
import subprocess

import pytest

from runner import cobol2py, cobol2py_check, genrun, mainframe, parity, programs
from runner.paths import ROOT
from runner.staged import validate
from translations import _machine as m

needs_cobc = pytest.mark.skipif(shutil.which("cobc") is None, reason="needs GnuCOBOL")


@pytest.fixture(scope="module", autouse=True)
def copybooks():
    mainframe.write_copybooks()


def test_every_online_program_is_connected():
    assert sorted(cobol2py.converted()) == sorted(parity.ONLINE) and len(parity.ONLINE) == 30


@pytest.mark.parametrize("mid", parity.ONLINE)
def test_the_file_is_what_the_converter_writes_today(mid):
    assert (ROOT / f"translations/{mid.lower()}.py").read_text(encoding="utf8") == cobol2py.convert(mid)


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
