"""The step after branch coverage: tests that notice changes to the translation (engine/loop.py mutation_step)."""
import shutil

import pytest

from engine import analyze, config, db, gemini_client as gc, loop

pytestmark = pytest.mark.skipif(shutil.which("cobc") is None, reason="needs GnuCOBOL")


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(gc, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    monkeypatch.setattr(analyze, "out_path", lambda mid: tmp_path / f"{mid}.json")
    monkeypatch.setenv("LG_REPLAY", "0")
    monkeypatch.setenv("LG_SIMULATE_429", "0")
    monkeypatch.setattr(config, "MUTATION_ROUNDS", 1)
    yield
    gc._client = None


def _run(mid, tests):
    """One job in which the model answers only the request about unnoticed changes. Returns (job, that prompt)."""
    seen = []

    def model(name, prompt, schema):
        if "CHANGES NO TEST NOTICES" in prompt:
            seen.append(prompt)
            return {"tests": tests}, 1, 1
        return {}, 1, 1
    gc._client = model
    job = loop.run(loop.new_job(mid), quiet=True)
    assert job["status"] == "done", job.get("error")
    return job, seen[0] if seen else None


def test_a_boundary_date_is_kept_because_it_notices_a_changed_comparison(monkeypatch):
    from engine import layout_inputs
    monkeypatch.setattr(layout_inputs, "limit_tests", lambda mid: [])  # they would find this date before the model is asked
    from runner import programs
    from tests.helpers import bug_files
    from eval import parity_for_job
    rows = lambda key, recs: [{k: str(v) for k, v in loop.decode(programs.spec("CBTRN03C").layout(key), r).items()
                               if not k.startswith("FILLER")} for r in recs]
    f = bug_files("CBTRN03C")
    good = {"target_arm": "M1", "rationale": "dated on the last day of the range",
            "inputs": {"TRANFILE": rows("TRANFILE", f["TRANFILE"]), "DATEPARM": rows("DATEPARM", f["DATEPARM"])}}
    job, prompt = _run("CBTRN03C", [good])
    assert "became" in prompt and "PYTHON TRANSLATION" in prompt and "_bug" not in prompt  # the planted bug is never shown
    assert "a value with more is rejected" in prompt
    kept = db.query("SELECT * FROM tests WHERE rationale LIKE 'dated on the last day%'")
    assert len(kept) == 1 and "Notices a change no earlier test noticed" in kept[0]["rationale"] and kept[0]["status"] == "verified"
    assert 0 < job["mutation"]["caught"] <= job["mutation"]["mutants"]
    par = parity_for_job(job["job_id"], "CBTRN03C")
    assert par["bug_caught"] and par["correct_passed"] == par["tests"]


def test_a_test_that_notices_nothing_new_is_dropped():
    job, _ = _run("CBACT02C", [{"target_arm": "M0", "rationale": "same as the sample", "inputs": {}}])
    assert not db.query("SELECT id FROM tests WHERE rationale LIKE 'same as the sample%'")


def test_with_nothing_to_change_every_boundary_record_is_kept():
    job, prompt = _run("COBSWAIT", [])
    assert prompt is None and "mutation" not in job  # nobody is asked, and there is no score to show
    assert job["arm_pct"] is None  # it has no branches, so there is no percentage
    values = [t["inputs"] for t in db.query("SELECT inputs FROM tests")]
    assert len(values) >= 4 and any("ZZZZ" in v for v in values)
