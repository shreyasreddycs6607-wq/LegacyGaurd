import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from eval import external as ext  # noqa: E402


def test_parse_value_types():
    assert ext.parse_value("1", "Bool") is True
    assert ext.parse_value("0", "Bool") is False
    assert ext.parse_value("42", "Int") == 42
    assert ext.parse_value("p42", "Int") == -42
    assert ext.parse_value("y7", "Int") == -7
    assert ext.parse_value("000000000.50000", "Float") == pytest.approx(0.5)
    assert ext.parse_value("p0.5", "Float") == pytest.approx(-0.5)
    assert ext.parse_value("  hello  ", "String") == "hello"


def test_parse_value_rejects_garbage():
    with pytest.raises(ValueError):
        ext.parse_value("abc", "Int")


def test_expected_value_literals():
    assert ext.expected_value({"value": "True", "type_": "Bool"}) is True
    assert ext.expected_value({"value": "0.5", "type_": "Float"}) == 0.5
    assert ext.expected_value({"value": "(1, 2, 3)", "type_": {"List": "Int"}}) == [1, 2, 3]


def test_values_equal_float_tolerance():
    assert ext.values_equal("Float", 0.5001, 0.5) is True
    assert ext.values_equal("Float", 0.6, 0.5) is False
    assert ext.values_equal("Int", 5, 5) is True


def test_result_file_name():
    assert ext.result_file_name("has_close_elements") == "HAS-CLOSE-ELEMENTS.TXT"


def test_summarize_counts():
    rows = [
        {"task": "a", "tests_total": 4, "compiled_legacy": 1, "tests_passed": 4},
        {"task": "b", "tests_total": 4, "compiled_legacy": 1, "tests_passed": 1},
        {"task": "c", "tests_total": 4, "compiled_legacy": 0, "tests_passed": 0},
    ]
    s = ext.summarize(rows, "x")
    assert s["tasks"] == 3 and s["compiled_with_legacy_flags"] == 2
    assert s["compiled_with_any_flags"] == 2 and s["tasks_fully_passed"] == 1
    assert s["tests_total"] == 12 and s["tests_passed"] == 5


def test_write_reports(tmp_path, monkeypatch):
    # redirect ROOT so we do not touch the real eval/ output
    monkeypatch.setattr(ext, "ROOT", tmp_path)
    data = {"note": "n", "cobc_version": "x",
            "suites": {"s": [{"task": "t1", "tests_total": 2, "compiled_legacy": 1,
                              "tests_passed": 2, "first_error": ""}]}}
    ext.write_reports(data, "n")
    j = (tmp_path / "eval" / "external.json").read_text()
    md = (tmp_path / "eval" / "external.md").read_text()
    assert '"tasks_fully_passed": 1' in j
    assert "`t1`" in md and "not a measure of LegacyGuard's test generation" in md
