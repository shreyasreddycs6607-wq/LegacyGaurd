from decimal import Decimal
import random

from engine.generate import encode_inputs
from engine.layout_inputs import boundary, digits, layout_tests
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
    assert len(acct) == 4 and all(t["inputs"]["ACCTFILE"][0]["ACCT-ID"] == str(first) for t in acct)
    assert layout_tests("CBACT02C", seed=5) == layout_tests("CBACT02C", seed=5)  # seeded: repeatable
