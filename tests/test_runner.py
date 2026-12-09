import pytest

from runner.run import run_test
from tests.helpers import starter_tcat


@pytest.fixture(scope="module")
def result():
    return run_test({"TCATBALF": starter_tcat()})


def test_starter_amounts(result):
    assert result["rc"] == 0, result["stdout"]
    amts = [r[132:143] for r in result["TRANSACT"]]
    assert amts == ["0000000125{", "0000000062N", "0000000154C"]


def test_run_is_fast(result):
    assert result["duration_ms"] < 2000


def test_accounts_updated(result):
    assert len(result["ACCTFILE"]) == 50
    assert result["ACCTFILE"][0][12:24] == "00000002065{"  # 194.00 + 12.50 interest


def test_coverage(result):
    from runner.coverage import summary
    s = summary(set(result["lines_hit"]), set(result["arms_hit"]), set(result["executable"]))
    assert 60 <= s["line_pct"] <= 75, s
    assert "B31.then" in result["arms_hit"]  # IF DISCGRP-STATUS = '23', lines 437-438
    assert 437 in result["lines_hit"]
