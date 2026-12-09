from decimal import Decimal

import pytest

from runner.codec import decode, encode
from runner.copybook import Unsupported, layout, parse
from runner.paths import INPUT_KEYS, sample_records


def test_negative_overpunch():
    L = layout("TCATBALF")
    rec = encode(L, {"TRAN-CAT-BAL": -500.00})
    f = next(f for f in L if f.name == "TRAN-CAT-BAL")
    assert rec[f.offset:f.offset + f.length] == "0000005000}"


def test_roundtrip_values():
    L = layout("ACCTFILE")
    x = decode(L, encode(L, {"ACCT-ID": 7, "ACCT-CURR-BAL": Decimal("-12.34"), "ACCT-GROUP-ID": "GOLD"}))
    assert x["ACCT-ID"] == 7 and x["ACCT-CURR-BAL"] == Decimal("-12.34") and x["ACCT-GROUP-ID"] == "GOLD"
    assert decode(L, encode(L, x)) == x


@pytest.mark.parametrize("key", INPUT_KEYS)
def test_sample_files_roundtrip(key):
    L = layout(key)
    for rec in sample_records(key):
        assert encode(L, decode(L, rec)) == rec


def test_too_big_names_field():
    with pytest.raises(ValueError, match="TRANCAT-TYPE-CD"):
        encode(layout("TCATBALF"), {"TRANCAT-TYPE-CD": "123"})
    with pytest.raises(ValueError, match="TRAN-CAT-BAL"):
        encode(layout("TCATBALF"), {"TRAN-CAT-BAL": 10**10})
    with pytest.raises(ValueError, match="TRAN-CAT-BAL"):
        encode(layout("TCATBALF"), {"TRAN-CAT-BAL": "1.234"})


def test_unsupported_sign_separate():
    # SIGN SEPARATE is not in any CardDemo program and is not implemented.
    with pytest.raises(Unsupported, match="SIGN SEPARATE"):
        parse("       01 R.\n           05 A PIC S9(5) SIGN IS SEPARATE.\n")


def test_unsupported_pointer():
    # POINTER is not supported.
    with pytest.raises(Unsupported, match="POINTER"):
        parse("       01 R.\n           05 A POINTER.\n")
