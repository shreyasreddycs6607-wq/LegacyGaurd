from runner.codec import encode
from runner.copybook import layout


def starter_tcat() -> list[str]:
    """The three starter records: 1000.40, -500.00 and 1234.56 at the DEFAULT 15% rate."""
    L = layout("TCATBALF")
    rows = [(1, 1000.40), (2, -500.00), (3, 1234.56)]
    return [encode(L, {"TRANCAT-ACCT-ID": a, "TRANCAT-TYPE-CD": "01", "TRANCAT-CD": 1,
                       "TRAN-CAT-BAL": b}) for a, b in rows]
