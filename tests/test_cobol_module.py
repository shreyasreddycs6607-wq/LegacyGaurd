"""Old COBOL uploaded for conversion: recognised, run on its records, and compared field by field."""
import copy
import os
import re

import pytest

from engine import translate
from engine.cobol_module import CobolModule, contract, recognise
from runner import anylang, genrun, programs
from runner.paths import SAMPLES, program_env
from tests.test_translate import finish

BATCH = [m for m, how in programs.BATCH.items() if how != "region"]
code = lambda mid: (SAMPLES / f"{mid}.cbl").read_text(encoding="latin-1")

LIST_CARDS = """print("START OF EXECUTION OF PROGRAM CBACT02C")
for line in open("CARDFILE"):
    print(line.rstrip("\\n"))
print("END OF EXECUTION OF PROGRAM CBACT02C")
"""


def test_a_carddemo_program_is_recognised_by_its_code():
    r = recognise("whatever.txt", code("CBTRN02C").replace("\n", "\r\n"))
    assert (r["language"], r["module"], r["match"], r["kind"], r["job"]) == ("cobol", "CBTRN02C", "same", "batch program", "POSTTRAN")
    assert "DALYTRAN" in r["reads"] and "TRANFILE" in r["writes"] and r["check"] == "records" and "TRAN-AMT" in r["contract"]


def test_a_changed_or_renamed_copy_is_still_recognised():
    changed = code("CBACT04C").replace("/ 1200", "/ 1201")
    r = recognise("x.cbl", changed)
    assert (r["module"], r["match"], r["changed_lines"]) == ("CBACT04C", "changed", 1)
    r = recognise("x.cbl", re.sub(r"(PROGRAM-ID\.\s+)CBACT04C", r"\1MYINT", code("CBACT04C")))
    assert (r["module"], r["match"], r["program_id"]) == ("CBACT04C", "renamed", "MYINT")


def test_programs_that_cannot_be_converted_say_why():
    online = recognise("a.cbl", code("COSGN00C"))
    assert online["module"] == "COSGN00C" and online["check"] is None and "CICS" in online["reason"] and "online" in online["kind"]
    called = recognise("a.cbl", code("CBSTM03B"))
    assert called["check"] is None and "CBSTM03A" in called["reason"]
    assert recognise("a.txt", "hello")["language"] is None


def test_other_files_are_recognised_by_their_ending():
    assert recognise("Parking.java", "class X {}")["language"] == "java"
    loan = recognise("loan.cob", (SAMPLES / "any" / "loan.cbl").read_text())
    assert (loan["module"], loan["check"]) == (None, "console")


@pytest.mark.parametrize("mid", BATCH)
def test_every_batch_program_answers_its_tests_the_same_twice(mid):
    with CobolModule(mid) as old:
        tests = old.tests([], 40)
        few = [tests[0], *tests[-2:]] if mid != "COBSWAIT" else tests[1:2]
        done = translate._answers(old, few)
        assert len(done) >= len(few) - 1, (len(done), len(few))
        for name in done[0]["expected"]["files"]:
            assert name[4:] in contract(mid)
        assert old.difference(done[0]["expected"], copy.deepcopy(done[0]["expected"])) is None


def test_a_wrong_cent_is_named_by_field_and_the_clock_is_not_compared():
    with CobolModule("CBACT04C") as old:
        t = old.tests([("", {"TCATBALF": ["00000000001010001" + "0000010004{".rjust(11, "0") + " " * 22]})], 1)[0]
        good = old.run(t)
        line = good["files"]["OUT.TRANSACT"]
        bad = copy.deepcopy(good)
        bad["files"]["OUT.TRANSACT"] = line[:142] + ("A" if line[142] == "{" else "{") + line[143:]
        d = old.difference(good, bad)
        assert (d["where"], d["line"], d["field"]) == ("OUT.TRANSACT", 1, "TRAN-AMT") and "." in d["expected"], d
        clock = next(f.offset for f in programs.spec("CBTRN02C").layout("TRANFILE") if f.name == "TRAN-PROC-TS")
        late = copy.deepcopy(good)
        late["files"]["OUT.TRANSACT"] = line[:clock] + "9" * 26 + line[clock + 26:]
        assert old.difference(good, late) is None


def test_a_recognised_program_is_converted_and_checked_on_its_records():
    ok = finish(translate.start("cobol", "python", code("CBACT02C"), target_source=LIST_CARDS, module="CBACT02C"))
    assert ok["status"] == "done", ok["error"]
    r = ok["result"]
    assert r["match"] and len(r["tests"]) > 5 and r["new_inputs"]["passed"] == r["new_inputs"]["run"] > 5
    bad = finish(translate.start("cobol", "python", code("CBACT02C"), target_source=LIST_CARDS.replace('rstrip("\\n")', "rstrip()[:149]").replace("open(\"CARDFILE\")", "list(open(\"CARDFILE\"))[1:]"), module="CBACT02C"))
    assert not bad["result"]["match"] and bad["result"]["passed"] < len(bad["result"]["tests"])


def test_a_changed_copy_is_run_as_it_was_uploaded():
    source = code("CBACT02C").replace("DISPLAY 'END OF EXECUTION", "DISPLAY 'THE END OF EXECUTION")
    with CobolModule("CBACT02C", source) as old:
        assert "THE END OF EXECUTION" in old.run(old.tests([], 1)[0])["stdout"]


def test_no_cobol_program_sees_the_servers_keys(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "top-secret")
    assert "GEMINI_API_KEY" not in program_env() and "PATH" in program_env()
    source = code("CBACT02C").replace("DISPLAY 'END OF EXECUTION OF PROGRAM CBACT02C'",
                                      "ACCEPT CARDFILE-STATUS FROM ENVIRONMENT 'GEMINI_API_KEY'\n           DISPLAY 'KEY=' CARDFILE-STATUS")
    with CobolModule("CBACT02C", source) as old:
        said = old.run(old.tests([], 1)[0])["stdout"]
    assert "KEY=" in said and "KEY=to" not in said


@pytest.mark.skipif(not anylang._root(), reason="only where the server is root")
def test_uploaded_cobol_runs_as_a_guest(monkeypatch):
    seen, real = [], genrun.subprocess.run
    monkeypatch.setattr(genrun.subprocess, "run", lambda cmd, **k: (seen.append(k.get("user")) if cmd[0] == "cobcrun" else None, real(cmd, **k))[1])
    with CobolModule("CBACT02C", code("CBACT02C") + "\n") as old:
        assert old.run(old.tests([], 1)[0])["exit_code"] == 0
    assert seen and seen[-1] and seen[-1] != os.getuid()


def test_a_copy_statement_cannot_read_the_servers_files():
    from runner.build import CompileError
    with pytest.raises(CompileError, match="names a folder"):
        CobolModule("CBACT02C", code("CBACT02C").replace("COPY CVACT02Y.", 'COPY "/proc/self/environ".'))


def test_the_api_recognises_and_refuses_what_it_cannot_run(monkeypatch):
    from fastapi.testclient import TestClient
    from api.main import app
    client = TestClient(app)
    monkeypatch.delenv("LG_OWN_CODE", raising=False)
    assert client.post("/api/translate/recognise", json={"name": "a.cbl", "source": code("CBACT04C")}).json()["job"] == "INTCALC"
    assert client.post("/api/translate/recognise", json={"name": "a.cbl", "source": ""}).status_code == 400
    body = {"source_language": "cobol", "target_language": "python"}
    r = client.post("/api/translate", json={**body, "source": code("COSGN00C")})
    assert r.status_code == 400 and "CICS" in r.json()["message"]
    r = client.post("/api/translate", json={**body, "source": code("CBACT02C").replace("END OF", "THE END OF")})
    assert r.status_code == 400 and "LG_OWN_CODE" in r.json()["message"]
