from runner.codec import encode
from runner.copybook import layout


def starter_tcat() -> list[str]:
    """The three starter records: 1000.40, -500.00 and 1234.56 at the DEFAULT 15% rate."""
    L = layout("TCATBALF")
    rows = [(1, 1000.40), (2, -500.00), (3, 1234.56)]
    return [encode(L, {"TRANCAT-ACCT-ID": a, "TRANCAT-TYPE-CD": "01", "TRANCAT-CD": 1,
                       "TRAN-CAT-BAL": b}) for a, b in rows]


def bug_files(mid: str) -> dict:
    """Input files on which the program's planted-bug translation differs from GnuCOBOL. {} means the sample data does."""
    from runner import programs
    from translations._cobol import get, put
    s = lambda key: programs.sample_records(mid, key)
    if mid == "CBACT04C":
        return {"TCATBALF": starter_tcat()}
    if mid == "CBTRN02C":  # one transaction that lands exactly on the credit limit
        spec = programs.spec(mid)
        AL, DL = spec.layout("ACCTFILE"), spec.layout("DALYTRAN")
        d, accts = s("DALYTRAN")[0], s("ACCTFILE")
        x = next(r for r in s("XREFFILE") if r[:16] == d[262:278])
        i = next(n for n, a in enumerate(accts) if a[:11] == x[25:36])
        a = accts[i]
        accts[i] = put(a, AL, "ACCT-CREDIT-LIMIT", get(a, AL, "ACCT-CURR-CYC-CREDIT")
                       - get(a, AL, "ACCT-CURR-CYC-DEBIT") + get(d, DL, "DALYTRAN-AMT"))
        return {"DALYTRAN": [d], "ACCTFILE": accts}
    if mid == "CBTRN03C":  # a transaction dated on the last day of the range
        t = s("TRANFILE")
        return {"TRANFILE": [t[0], t[1][:304] + "2022-07-18-23.59.59.000000" + t[1][330:], t[3]],
                "DATEPARM": ["2022-01-01 2022-07-18"]}
    if mid == "CBACT01C":  # accounts with a non-zero cycle debit
        r = s("ACCTFILE")
        return {"ACCTFILE": [r[0][:90] + "00000000123D" + r[0][102:], r[1][:90] + "00000000500{" + r[1][102:], r[2]]}
    if mid == "CBIMPORT":  # a record of an unknown type
        r = s("EXPFILE")
        return {"EXPFILE": r[:3] + ["Z" + r[1][1:27] + (12345678).to_bytes(4, "big").decode("latin-1") + r[1][31:]]}
    if mid == "COBSWAIT":
        return {"SYSIN": ["ABC     "]}
    if mid == "CSUTLDTC":
        return {"CALLS": ["2024-02-29YYYY-MM-DD", "1900-02-29YYYY-MM-DD", "2000-02-29YYYY-MM-DD", "2100-02-29YYYY-MM-DD"]}
    if mid == "CBSTM03A":  # 12 transactions on one card: the table holds 10
        t, xs = s("TRNXFILE"), sorted(s("XREFFILE"))[:2]
        first = next(r for r in t if r[:16] == xs[0][:16])
        return {"TRNXFILE": [first[:16] + f"{i:016d}" + first[32:] for i in range(12)] + [r for r in t if r[:16] == xs[1][:16]],
                "XREFFILE": xs}
    from runner.parity import ONLINE, TRANSLATIONS, check
    if mid in ONLINE:  # LegacyGuard's own tests, until one shows the bug
        import importlib
        from engine.generate import encode_inputs
        from engine.layout_inputs import layout_tests
        ok = importlib.import_module(TRANSLATIONS[mid]["correct"])
        for t in layout_tests(mid):
            files = encode_inputs(t["inputs"], mid)
            if check("bug", [{"test_id": "T", "files": files, "golden": ok.run(files)}], mod=mid)["tests_passed"] == 0:
                return files
        raise LookupError(f"no automatic test shows the planted bug of {mid}")
    return {}
