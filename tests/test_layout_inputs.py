from decimal import Decimal
import random
import shutil

import pytest

from engine.generate import encode_inputs
from engine.layout_inputs import _around, boundary, date_tests, digits, kind_tests, layout_tests, limit_tests, table_tests
from runner import programs
from runner.codec import decode
from runner.copybook import Field, layout
from runner.paths import sample_records


def test_boundary_values_follow_the_pic():
    rng = random.Random(1)
    amt = Field("AMT", 0, 7, "S9", 2)  # S9(5)V99
    assert boundary(amt, "max", rng) == "99999.99" and boundary(amt, "min", rng) == "-99999.99"
    assert boundary(amt, "zero", rng) == "0.00"
    assert boundary(Field("N", 0, 3, "9"), "min", rng) == "0"  # unsigned: no negative
    assert digits(Field("P", 0, 6, "SCOMP3")) == 11 and digits(Field("B", 0, 4, "COMP")) == 9
    assert boundary(Field("T", 0, 4, "X"), "max", rng) == "ZZZZ"
    r = Decimal(boundary(amt, "random", random.Random(3)))
    assert -Decimal("99999.99") <= r <= Decimal("99999.99")


def test_layout_tests_encode_and_keep_keys():
    for mid in ["CBACT04C", *programs.BATCH]:
        for t in layout_tests(mid):
            encode_inputs(t["inputs"], mid)  # every boundary value fits its field
    acct = [t for t in layout_tests("CBACT04C") if "ACCTFILE" in t["inputs"]]
    first = decode(layout("ACCTFILE"), sample_records("ACCTFILE")[0])["ACCT-ID"]
    assert len(acct) == 4 + len(date_tests("CBACT04C")) == 7 and all(t["inputs"]["ACCTFILE"][0]["ACCT-ID"] == str(first) for t in acct)
    assert layout_tests("CBACT02C", seed=5) == layout_tests("CBACT02C", seed=5)  # seeded: repeatable


def test_values_on_both_sides_of_a_limit_fit_the_field():
    assert [v for _, v in _around(Field("AMT", 0, 7, "S9", 2), "100")] == ["99.99", "100.00", "100.01"]
    assert _around(Field("N", 0, 2, "9"), "0") == [("exactly on", "0"), ("just above", "1")]  # unsigned: nothing below
    assert [v for _, v in _around(Field("N", 0, 2, "9"), "99")] == ["98", "99"]
    assert _around(Field("N", 0, 2, "9"), "100") == [("just below", "99")] and _around(Field("T", 0, 2, "X"), "ABC") == []
    assert [v for _, v in _around(Field("D", 0, 10, "X"), "2022-06-15")] == ["2022-06-14", "2022-06-15", "2022-06-16"]


def test_limits_come_from_the_programs_own_conditions():
    t = [x for x in limit_tests("CBTRN02C") if x["rationale"].startswith("ACCT-EXPIRAION-DATE is") and "exactly on" in x["rationale"]]
    assert len(t) == 1 and "line 414" in t[0]["rationale"]
    day = t[0]["inputs"]["DALYTRAN"][0]["DALYTRAN-ORIG-TS"][:10]  # one transaction, and every account expires that day
    assert len(t[0]["inputs"]["DALYTRAN"]) == 1 and {r["ACCT-EXPIRAION-DATE"] for r in t[0]["inputs"]["ACCTFILE"]} == {day}
    online = limit_tests("COBIL00C")
    assert online and all("SCREEN" in x["inputs"] and "ACCT-CURR-BAL" in x["rationale"] for x in online)
    assert limit_tests("CBACT02C") == []  # it compares no input field


def test_two_records_of_every_kind_the_program_tells_apart():
    (t,) = kind_tests("CBIMPORT")
    assert [r["EXPORT-REC-TYPE"] for r in t["inputs"]["EXPFILE"]] == [*"CCAAXXTTDD??"]
    assert len(encode_inputs(t["inputs"], "CBIMPORT")["EXPFILE"]) == 12 and "EXPORT-REC-TYPE (C, A, X, T, D)" in t["rationale"]
    assert kind_tests("CBCUS01C") == []  # nothing there to tell apart


@pytest.mark.skipif(shutil.which("cobc") is None, reason="needs GnuCOBOL")
@pytest.mark.parametrize("mid, make", [("CSUTLDTC", date_tests), ("CBSTM03A", table_tests)])
def test_odd_dates_and_full_tables_catch_bugs_that_no_other_input_showed(mid, make):
    from engine.loop import raw_outputs
    from runner.parity import check
    from runner.run import run_test
    cases = []
    for t in make(mid):
        files = encode_inputs(t["inputs"], mid)
        r = run_test(files, module=mid)
        cases.append({"test_id": t["rationale"], "files": files, "golden": {**raw_outputs(r, mid), "rc": r["rc"]}})
    ok, bug = (check(which, cases, mod=mid) for which in ("correct", "bug"))
    assert cases and ok["diffs"] == [] and bug["tests_passed"] < bug["tests_run"]


def test_odd_dates_go_only_where_dates_are():
    assert [t["rationale"].split(" holds")[0] for t in date_tests("CBTRN03C")] == ["DATEPARM: WS-START-DATE", "DATEPARM: WS-END-DATE"]
    assert len(date_tests("COTRN02C")) == 36 and date_tests("CBACT03C") == table_tests("CBACT03C") == table_tests("COTRN02C") == []
