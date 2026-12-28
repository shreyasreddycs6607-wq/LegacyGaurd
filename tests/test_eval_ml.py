"""The measures of eval_ml.py on small cases whose answer is known."""
import json

import pytest

import eval_ml
from engine.guard import detect
from runner.paths import ROOT


def test_the_measure_of_an_order():
    noticed = [[0], [2], []]
    assert eval_ml.apfd([0, 2, 1], noticed) == pytest.approx(1 - 3 / 6 + 1 / 6)
    assert eval_ml.apfd([0, 2, 1], noticed) > eval_ml.apfd([1, 0, 2], noticed)
    assert eval_ml.after([0, 1, 2], noticed) == .5


def test_the_model_learns_what_is_there_to_learn():
    m = eval_ml.fit([([1.0, 0.0], 1.0, 1), ([0.0, 0.0], 0.0, 1), ([1.0, 1.0], 1.0, 1), ([0.0, 1.0], 0.0, 1)])
    assert eval_ml.probability(m, [1.0, .5]) > .9 > .1 > eval_ml.probability(m, [0.0, .5])


def test_simple_orders_take_turns():
    t = lambda **d: {"input_data": {"A": "1", "B": "1", **d}}
    d = {"tests": [t(), t(A="2"), t(A="3"), t(B="2")], "outputs": ["X 1", "X 2", "Y", "X 3"]}
    assert eval_ml.by_field(d) == [0, 1, 3, 2] and eval_ml.by_result(d) == [0, 2, 1, 3]


def test_a_program_never_teaches_the_model_that_ranks_it(monkeypatch):
    seen = []
    monkeypatch.setattr(eval_ml, "train", lambda data: seen.append([d["name"] for d in data]) or {})
    monkeypatch.setattr(eval_ml, "order", lambda tests, *_: list(range(len(tests))))
    row = lambda n: {"name": n, "tests": [{"input_data": {"A": str(i)}} for i in range(4)], "outputs": ["a"] * 4, "analysis": {}, "noticed": [[1]]}
    eval_ml.ranking([row("a/X"), row("b/X"), row("a/Y")])
    assert seen == [["a/Y"], ["a/Y"], ["a/X", "b/X"]]


def test_the_labels_of_the_made_up_lines_are_right():
    lines = eval_ml.labelled()
    assert lines == eval_ml.labelled() and {w for _, w in lines} == {None, "PASSWORD", "CARD", "EMAIL", "AADHAAR", "PAN", "API_KEY", "PHONE"}
    assert not [t for t, w in lines if w is None and detect.find(t)]


def test_the_report_on_disk_says_what_was_measured():
    r = json.loads((ROOT / "eval" / "ml.json").read_text(encoding="utf8"))
    assert (ROOT / "eval" / "ml.md").read_text(encoding="utf8") == eval_ml.report(r)
    assert eval_ml.detecting() == r["detection"] and eval_ml.searching() == r["search"]
