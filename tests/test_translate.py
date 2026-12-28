"""Any language to any language: the original decides, the model translates, a wrong translation is found and repaired."""
import io
import json
import subprocess
import sys
import time
import zipfile

import pytest

from engine import gemini_client, translate
from runner import anylang

OLD = "import sys\nfor l in sys.stdin:\n    print(round(int(l) / 2))\n"  # halves go to the even number
RIGHT = "for (const l of require('fs').readFileSync(0,'utf8').split('\\n').filter(Boolean)) { const n = Number(l), f = Math.floor(n / 2); console.log(n % 2 === 0 ? n / 2 : f % 2 === 0 ? f : f + 1) }"
WRONG = "for (const l of require('fs').readFileSync(0,'utf8').split('\\n').filter(Boolean)) console.log(Math.round(Number(l) / 2))"
TESTS = [{"why": "even", "stdin": "4\n", "files": []}, {"why": "a half", "stdin": "5\n", "files": []}]


@pytest.fixture
def model(monkeypatch, tmp_path):
    """Answers in turn with the given programs; keeps what it was asked."""
    asked, codes = [], []

    def answer(name, prompt, schema, timeout=None):
        asked.append(prompt)
        return ({"tests": TESTS} if "tests" in schema["properties"] else {"code": codes.pop(0), "notes": ["a note"]}), 10, 10
    monkeypatch.setattr(gemini_client, "_client", answer)
    monkeypatch.setattr(gemini_client, "CACHE", tmp_path / "cache")
    monkeypatch.setenv("LG_REPLAY", "0")
    return asked, codes


def finish(jid):
    until = time.monotonic() + 60
    while translate.JOBS[jid]["status"] == "running" and time.monotonic() < until:
        time.sleep(0.05)
    return translate.JOBS[jid]


node = pytest.mark.skipif(bool(anylang.missing_tool("javascript")), reason="node is not installed")


@node
def test_a_wrong_translation_is_found_by_the_original_and_repaired(model):
    asked, codes = model
    codes += ["```js\nthis does not compile(\n```", WRONG, RIGHT]
    job = finish(translate.start("python", "javascript", OLD))
    assert job["status"] == "done", job["error"]
    assert [(r["passed"], r["run"]) for r in job["rounds"]] == [(0, 2), (1, 2), (2, 2)]
    r = job["result"]
    assert r["match"] and r["round"] == 3 and r["code"].strip() == RIGHT
    assert r["new_inputs"]["run"] > 5 and r["new_inputs"]["passed"] == r["new_inputs"]["run"]
    assert [t["expected"]["stdout"] for t in r["tests"]] == ["2\n", "2\n"]
    assert "do not predict any output" in asked[0] and "translation '3'" in asked[3]


@node
def test_new_inputs_find_what_the_tests_missed(model):
    asked, codes = model
    codes += [WRONG, RIGHT]
    job = finish(translate.start("python", "javascript", OLD, tests=[{"stdin": "4\n8\n12\n"}]))
    first, last = job["rounds"][0], job["rounds"][-1]
    assert first["passed"] == first["run"] == 1 and first["new_inputs"]["passed"] < first["new_inputs"]["run"]
    assert last["run"] > 1 and job["result"]["match"]


@node
def test_your_own_translation_is_checked_and_not_changed(model):
    job = finish(translate.start("python", "javascript", OLD, target_source=WRONG, tests=TESTS))
    assert model[0] == [] and len(job["rounds"]) == 1
    r = job["result"]
    assert not r["match"] and r["code"] == WRONG
    assert [t["difference"] and (t["difference"]["expected"], t["difference"]["actual"]) for t in r["tests"]] == [None, ("2", "3")]


@node
def test_the_best_version_is_kept_when_a_repair_makes_it_worse(model):
    model[1].extend([WRONG] + ["console.log('nothing like it')"] * translate.REPAIRS)
    job = finish(translate.start("python", "javascript", OLD))
    assert not job["result"]["match"] and job["result"]["round"] == 1 and job["result"]["passed"] == 1


@node
def test_the_lighter_model_takes_over_when_the_stronger_one_gives_no_answer(model, monkeypatch):
    model[1].append(RIGHT)
    usual = gemini_client._client

    def answer(name, prompt, schema, timeout=None):
        if name == translate.config.ANALYSIS_MODEL:
            raise gemini_client.GeminiUnavailable("quota used up")
        return usual(name, prompt, schema)
    monkeypatch.setattr(gemini_client, "_client", answer)
    job = finish(translate.start("python", "javascript", OLD))
    assert job["result"]["match"] and any("gives no answer now" in l for l in job["log"])


def test_an_original_that_does_not_compile_ends_with_the_reason():
    if anylang.missing_tool("c"):
        pytest.skip("gcc is not installed")
    job = finish(translate.start("c", "python", "int main( {", tests=TESTS))
    assert job["status"] == "failed" and "does not compile" in job["error"] and "prog.c" in job["error"]


@node
def test_the_download_runs_without_the_app(model, tmp_path):
    model[1].append(RIGHT)
    job = finish(translate.start("python", "javascript", OLD))
    z = zipfile.ZipFile(io.BytesIO(translate.pack(job)))
    assert {"original/program.py", "translation/program.js", "tests.json", "run_tests.py", "README.txt"} == set(z.namelist())
    z.extractall(tmp_path)
    go = lambda *cmd: subprocess.run([sys.executable, "run_tests.py", *cmd], cwd=tmp_path, capture_output=True, text=True)
    good = go("node", "translation/program.js")
    assert good.returncode == 0 and "2 of 2 match" in good.stdout, good
    (tmp_path / "bad.js").write_text(WRONG)
    bad = go("node", "bad.js")
    assert bad.returncode == 1 and "expected '2', got '3'" in bad.stdout
    text = z.read("README.txt").decode().lower()
    assert "evidence within the tested inputs" in text and "guarant" not in text and "equivalen" not in text


@pytest.mark.parametrize("key", translate.EXAMPLES)
def test_every_example_runs_and_answers_the_same_twice(key):
    _, lang, _, _ = translate.EXAMPLES[key]
    if anylang.missing_tool(lang):
        pytest.skip(f"{lang} is not installed")
    feed = {"loan": "CARTER     1000.40 15 12\nLEE        500 10.5 7\nNOBODY     10 1 0\n", "power": "Asha,99950,00150\nRavi,0,1000\nbad line\n",
            "parking": "ka01 0900 0915\nka02 2330 0045\n", "stock": "IN widget 5\nPRICE widget 250\nOUT widget 9\n"}[key]
    want = {"loan": "95.87", "power": "Asha", "parking": "KA02          65", "stock": "worth 12.50, refused 1"}[key]
    with translate.Console(lang, translate.example_source(key)) as p:
        done = translate._answers(p, [{"why": "", "stdin": feed, "files": {}}])
    if key == "loan":
        assert "NOBODY     NO TERM" in done[0]["expected"]["stdout"], done
    assert len(done) == 1 and want in done[0]["expected"]["stdout"], done


def test_unusable_requests_are_refused(model):
    for args in (("perl", "c", "x"), ("c", "java", " "), ("c", "java", "x" * (translate.MAX_SOURCE + 1)), ("c", "java", "x", None, [{"stdin": "", "files": {"../up": "x"}}])):
        with pytest.raises(translate.BadRequest):
            translate.start(*args)
    assert not translate._BUSY.locked()


def test_the_api_runs_examples_always_and_own_code_only_when_allowed(monkeypatch, model):
    from fastapi.testclient import TestClient
    from api.main import app
    client = TestClient(app)
    monkeypatch.delenv("LG_OWN_CODE", raising=False)
    options = client.get("/api/translate").json()
    assert len(options["languages"]) == 10 and options["own_code"] is False and options["examples"][0]["source"]
    own = {"source_language": "python", "source": OLD, "target_language": "python"}
    for body in (own, {"example": "power", "target_language": "python", "target_source": "print(1)"}):
        r = client.post("/api/translate", json=body)
        assert r.status_code == 400 and "LG_OWN_CODE" in r.json()["message"]
    assert client.post("/api/translate", json={"example": "nope", "target_language": "c"}).status_code == 400
    assert client.get("/api/translate/nope").status_code == 404
    monkeypatch.setenv("LG_OWN_CODE", "1")
    model[1].append(OLD)
    jid = client.post("/api/translate", json=own).json()["job_id"]
    finish(jid)
    job = client.get(f"/api/translate/{jid}").json()
    assert job["result"]["match"] and "source" in job
    assert client.get(f"/api/translate/{jid}/download").content[:2] == b"PK"
