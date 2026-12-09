import importlib.util
import json
from pathlib import Path

_spec = importlib.util.spec_from_file_location("external", Path(__file__).resolve().parent.parent / "eval" / "external.py")
ex = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ex)

DRIVER = 'SELECT OUTPUT-FILE ASSIGN TO "ADD-ONE.TXT"\n'


def test_parse_and_compare_types():
    assert ex.parse_value("Bool", ["1"]) is True and ex.parse_value("Bool", [" 0 "]) is False
    assert ex.parse_value("Int", ["-0007"]) == -7
    assert ex.parse_value({"List": "Int"}, ["1", "2", "3"], 2) == [1, 2]
    assert ex.same("Float", 0.5004, 0.5) and not ex.same("Float", 0.6, 0.5)
    assert ex.same({"List": "Float"}, [3.9, 4.0], (3.9, 4.0))  # expected values may be tuples
    assert ex.same("String", "ab", "ab") and not ex.same("Int", 1, 2)


def test_result_file_prefers_driver_then_entry_point():
    assert ex.result_file(DRIVER, "x") == "ADD-ONE.TXT"
    assert ex.result_file("no select here", "has_close") == "HAS-CLOSE.TXT"


def test_norm_text_ignores_trailing_space_and_crlf():
    assert ex.norm_text("a  \r\nb\r\n\r\n") == "a\nb"


def test_javatrans_pass_and_fail_with_fake_runner():
    task = {"task_id": "T/0", "entry_point": "add_one", "COBOL_canonical_solution": "SOL",
            "tests": [{"test": DRIVER, "result": {"value": "2", "type_": "Int"}},
                      {"test": DRIVER, "result": {"value": "[1, 2]", "type_": {"List": "Int"}}}]}

    def fake(answer):
        def run(cmd, cwd, timeout=60):
            if cmd[0] == "./call":
                (cwd / "ADD-ONE.TXT").write_text(answer)
            return True, ""
        return run

    good = ex.run_javatrans({**task, "tests": task["tests"][:1]}, run=fake("2\n"))
    assert good["compiled"] and good["passed"] and good["ok"] == 1
    bad = ex.run_javatrans({**task, "tests": task["tests"][:1]}, run=fake("3\n"))
    assert bad["compiled"] and not bad["passed"]
    nocomp = ex.run_javatrans(task, run=lambda cmd, cwd, timeout=60: (False, "x.cbl:1: error: bad"))
    assert not nocomp["compiled"] and "compile" in nocomp["note"]


def test_codebench_compares_output_files():
    task = {"program_name": "task_func_01", "canonical_solution": "SRC",
            "inputs": json.dumps({"in.ps": "a\n"}), "outputs": json.dumps({"out.ps": "A\n"})}

    def run_ok(cmd, cwd, timeout=60):
        if cmd[0] == "./prog":
            (cwd / "out.ps").write_text("A  \n")
        return True, ""

    assert ex.run_codebench(task, run=run_ok)["passed"]
    assert not ex.run_codebench({**task, "outputs": json.dumps({"out.ps": "B\n"})}, run=run_ok)["passed"]


def test_summary_markdown_and_missing_cobc(monkeypatch, capsys):
    rep = {"X": {"summary": ex.summarize([{"compiled": True, "passed": False}, {"compiled": True, "passed": True}])}}
    assert rep["X"]["summary"] == {"tasks": 2, "compiled": 2, "passed": 1}
    md = ex.to_markdown(rep)
    assert "| X | 2 | 2 | 1 |" in md and "not** measure test generation" in md
    monkeypatch.setattr(ex.shutil, "which", lambda _: None)
    assert ex.main(["--n", "1"]) == 2
