"""Programs the app has never seen (tests/fixtures/unseen): upload, translation by rule, parity with GnuCOBOL."""
import io
import sys
import shutil
import zipfile
from pathlib import Path

import pytest

from engine import db, modules
from runner import isolated, mutate, parity, programs, upload_translation

needs_cobc = pytest.mark.skipif(not shutil.which("cobc"), reason="needs GnuCOBOL (cobc)")
UNSEEN = Path(__file__).parent / "fixtures" / "unseen"
HEAD = "from translations._machine import Program, play\nDATA = r'''x'''\n"


@pytest.mark.parametrize("bad", [
    "import os\n",
    "from os import system\n",
    "open('.env').read()\n",
    "def p(w):\n    __import__('os')\n",
    "def p(w):\n    w.session.__class__\n",
    "def p(w):\n    w.display(eval('1'))\n",
    "def p(w):\n    getattr(w, 'x')\n",
    "def p(w):\n    w.display('{0.__class__}'.format(w))\n",
    "def p(w):\n    w = 1\n    import os\n",
    "class X: pass\n",
])
def test_a_translation_that_is_more_than_cobol_statements_is_refused(bad):
    with pytest.raises(ValueError):
        upload_translation.check(HEAD + bad)


def test_the_saved_online_translations_pass_the_same_check():
    for mid in parity.ONLINE:
        upload_translation.check((Path(__file__).parents[1] / "translations" / f"{mid.lower()}.py").read_text(encoding="utf-8"))


@pytest.fixture
def upload(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    made = []

    def go(mid: str, text: str | None = None):
        made.append(mid)
        return modules.register_upload(f"{mid}.cbl", text or (UNSEEN / f"{mid}.cbl").read_text(), {})

    yield go
    for mid in made:
        upload_translation.forget(mid)
        programs.UPLOADED.pop(mid, None)
        programs.spec.cache_clear()


@needs_cobc
@pytest.mark.parametrize("mid", ["PAYCALC", "PREMCALC"])
def test_an_unseen_program_matches_its_translation(upload, mid):
    from runner import cobol2py_check as check
    assert upload(mid)["status"] == "ready"
    assert parity.translations_for(mid), upload_translation.WHY
    assert "CICS" not in upload_translation.source(mid)  # the header of a CardDemo online program is not theirs
    cases = check.golden(mid)
    res = parity.check("correct", cases, mod=mid)
    assert cases and res["tests_passed"] == res["tests_run"] == len(cases), res["diffs"][:3]


@needs_cobc
def test_payroll_gives_the_figures_worked_out_by_hand(upload):
    from runner.run import run_test
    upload("PAYCALC")
    # basic 30000.00, 10 hours at 150.75, tax 10%: gross 31507.50, tax 3150.75, net 28356.75
    files = {"EMPFILE": ["00001" + "003000000" + "010" + "1000"]}
    expected = "00001" + "003150750" + "000315075" + "002835675" + "MIDDLE"
    assert run_test(files, module="PAYCALC")["PAYFILE"] == [expected]
    assert translated_run("PAYCALC", files)["PAYFILE"] == [expected]


def translated_run(mid: str, files: dict) -> dict:
    return isolated.Translation(mid, upload_translation.source(mid)).run(files)


@needs_cobc
def test_a_changed_source_drops_the_tests_of_the_old_one(upload):
    upload("PAYCALC")
    db.execute("INSERT INTO tests (id, module) VALUES ('T900', 'PAYCALC')")
    upload("PAYCALC")  # the same file again: nothing is lost
    assert db.query("SELECT id FROM tests WHERE module='PAYCALC'")
    upload("PAYCALC", (UNSEEN / "PAYCALC.cbl").read_text().replace("150.75", "160.00"))
    assert not db.query("SELECT id FROM tests WHERE module='PAYCALC'")


@needs_cobc
def test_a_statement_with_no_rule_leaves_the_program_usable_and_says_why(upload):
    source = (UNSEEN / "PAYCALC.cbl").read_text().replace("ADD 1 TO WS-COUNT", "ADD 1 TO WS-COUNT ON SIZE ERROR CONTINUE END-ADD")
    assert upload("PAYCALC", source)["status"] == "ready"
    assert not parity.translations_for("PAYCALC") and "SIZE ERROR" in upload_translation.WHY["PAYCALC"]


@needs_cobc
def test_a_test_pack_leaves_other_uploads_out(upload):
    from runner.pack import make
    upload("PAYCALC"), upload("PREMCALC")
    names = zipfile.ZipFile(io.BytesIO(make("PAYCALC", [], {}))).namelist()
    assert any(n.endswith("translations/uploaded/paycalc.py") for n in names)
    assert not any("premcalc" in n for n in names)


@needs_cobc
def test_no_part_of_the_server_imports_an_uploaded_translation(upload):
    """Parity, the source view, one edited copy and the mutation score: all of them, then look at what was loaded."""
    from engine.suggest_fix import translation_source
    from runner import cobol2py_check as check
    upload("PAYCALC")
    cases = check.golden("PAYCALC")[:4]
    assert parity.check("correct", cases, mod="PAYCALC")["tests_passed"] == len(cases)
    source = mutate.source_of("PAYCALC")
    assert translation_source("PAYCALC", "correct")[1] == source
    assert mutate.try_code("PAYCALC", source.replace("150.75", "151.75"), cases, timeout=120)["tests_passed"] < len(cases)
    assert mutate.score("PAYCALC", cases, limit=4)["caught"] > 0
    assert not [m for m in sys.modules if m.startswith("translations.uploaded")]


@needs_cobc
def test_the_separate_process_has_no_keys_and_a_time_limit(upload, monkeypatch):
    upload("PAYCALC")
    monkeypatch.setenv("GEMINI_API_KEY", "not-a-real-key")
    peek = "import os\ndef run(files):\n    return {'keys': [k for k in os.environ if 'KEY' in k], 'cwd': os.getcwd()}\n"
    seen = isolated.Translation("PAYCALC", peek).run({})  # code the check would refuse, to see where it lands
    assert seen["keys"] == [] and not seen["cwd"].startswith(str(Path(__file__).parents[1]))
    monkeypatch.setattr(isolated, "SECONDS", 3)
    loop = "def run(files):\n    if files.get('stop'):\n        return {}\n    while True:\n        pass\n"
    done = isolated.Translation("PAYCALC", loop).run_all([{"stop": 1}, {}])
    assert done[0] == {} and isinstance(done[1], TimeoutError)


@needs_cobc
def test_an_uploaded_program_is_never_tried_in_a_helper_of_the_server(upload, monkeypatch):
    """A forked helper has the server's keys and does not know of uploads: it died there, and the server waited for ever.
    The server always has threads, so the call is made from one."""
    import threading
    from runner import cobol2py_check as check
    upload("PAYCALC")
    cases = check.golden("PAYCALC")[:4]
    monkeypatch.setattr(mutate.mp, "get_context", lambda *a: pytest.fail("forked a helper for an uploaded program"))
    seen = {}

    def work():
        source = mutate.source_of("PAYCALC")
        seen["try"] = mutate.try_code("PAYCALC", source.replace("150.75", "151.75"), cases)
        seen["score"] = mutate.score("PAYCALC", cases, limit=4)

    t = threading.Thread(target=work, daemon=True)
    t.start()
    t.join(120)
    assert not t.is_alive() and seen["try"]["tests_passed"] < len(cases) and seen["score"]["caught"] > 0
