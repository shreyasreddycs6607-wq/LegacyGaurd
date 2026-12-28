"""File operations made to fail on GnuCOBOL (runner/harness/IOFAULT.c), without changing the COBOL."""
import os
import shutil
import subprocess

import pytest

from engine.generate import encode_inputs, io_fault_tests
from runner import genrun, parity, programs
from runner.genrun import parse_fault
from runner.run import run_test


@pytest.mark.parametrize("mid,fault,says", [
    ("CBACT02C", "CARDFILE READ 30", "ERROR READING CARDFILE"),
    ("CBACT02C", "CARDFILE CLOSE 30", "ERROR CLOSING CARDFILE"),
    ("CBACT04C", "ACCTFILE REWRITE 30", "ERROR RE-WRITING ACCOUNT FILE"),
    ("CBTRN02C", "TRANFILE WRITE 30", "ERROR WRITING TO TRANSACTION FILE")])
def test_a_failed_operation_takes_the_programs_own_error_path(mid, fault, says):
    ok, bad = run_test({}, module=mid), run_test(encode_inputs({"IO_FAULT": fault}, mid), module=mid)
    assert bad["fault_fired"] and says in bad["stdout"] and bad["rc"] != 0
    assert ok["fault_fired"] is False and says not in ok["stdout"] and set(bad["arms_hit"]) - set(ok["arms_hit"])


def test_failures_still_load_from_a_folder_with_a_space_in_its_name(tmp_path, monkeypatch):
    run_test({"IO_FAULT": "CARDFILE READ 30"}, module="CBACT02C")  # builds IOFAULT.so
    folder = tmp_path / "with space"
    folder.mkdir()
    shutil.copy(genrun.BUILD / "IOFAULT.so", folder)
    monkeypatch.setattr(genrun, "BUILD", folder)
    monkeypatch.setattr(genrun, "_build_stubs", lambda: None)
    env = genrun.fault_env("CBACT02C", {"IO_FAULT": "CARDFILE READ 30"})
    r = subprocess.run(["/bin/true"], env={**os.environ, **env}, capture_output=True, text=True)
    assert r.returncode == 0 and "cannot be preloaded" not in r.stderr


def test_only_the_nth_statement_fails():
    """CBEXPORT writes its export file in five places, one per record type."""
    first, second = (run_test({"IO_FAULT": f"EXPFILE WRITE 30{n}"}, module="CBEXPORT") for n in ("", " #2"))
    assert first["fault_fired"] and second["fault_fired"]
    assert len(first["EXPFILE"]) == 0 < len(second["EXPFILE"])
    assert run_test({"IO_FAULT": "EXPFILE WRITE 30 #9"}, module="CBEXPORT")["fault_fired"] is False


@pytest.mark.parametrize("bad", ["CARDFILE READ", "NOPE READ 30", "CARDFILE EXPLODE 30", "CARDFILE READ 00", "CARDFILE READ 30; rm", ["x"], 5])
def test_a_malformed_fault_is_refused(bad):
    with pytest.raises(ValueError):
        encode_inputs({"IO_FAULT": bad}, "CBACT02C")


def test_every_candidate_is_valid_and_names_a_real_operation():
    for mid in programs.BATCH:
        for t in io_fault_tests(mid):
            parse_fault(mid, t["inputs"]["IO_FAULT"])
    ops = {t["inputs"]["IO_FAULT"] for t in io_fault_tests("CBACT02C")}
    assert "CARDFILE CLOSE 30" in ops and not any("WRITE" in o for o in ops)  # it only reads


def test_parity_leaves_io_failures_out():
    a, b = {"test_id": "T1", "files": {"IO_FAULT": "X READ 30"}}, {"test_id": "T2", "files": {}}
    assert parity.comparable([a, b]) == [b]


def test_the_loop_covers_everything_but_dead_code_without_a_model(tmp_path, monkeypatch):
    from engine import analyze, db, loop
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    monkeypatch.setattr(analyze, "out_path", lambda mid: tmp_path / "a.json")
    monkeypatch.setattr(analyze, "call_json", lambda *a, **k: {})
    monkeypatch.setattr(loop, "generate", lambda *a, **k: pytest.fail("no arm is left to ask a model about"))
    job = loop.run(loop.new_job("CBACT02C"), quiet=True)
    assert (job["line_pct"], job["stop_reason"], job["gemini_calls"]) == (100.0, "only_dead_code_left", 0)
    assert any("Dead code, not targeted: B01.else" in l for l in job["log"])
