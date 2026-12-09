"""A fake Gemini that answers each task from the request, so engine tests need no network."""
import re

from engine.generate import WORKED_EXAMPLE


def _acct(i, group="NOSUCHGRP", bal=100.0):
    return {"ACCT-ID": i, "ACCT-ACTIVE-STATUS": "Y", "ACCT-CURR-BAL": bal, "ACCT-GROUP-ID": group}


def _xref(i):
    return {"XREF-CARD-NUM": f"{4000000000000000 + i}", "XREF-CUST-ID": i, "XREF-ACCT-ID": i}


def _tc(i, bal, typ="01", cat=1):
    return {"TRANCAT-ACCT-ID": i, "TRANCAT-TYPE-CD": typ, "TRANCAT-CD": cat, "TRAN-CAT-BAL": bal}


DISC = [{"DIS-ACCT-GROUP-ID": "DEFAULT", "DIS-TRAN-TYPE-CD": "01", "DIS-TRAN-CAT-CD": 1, "DIS-INT-RATE": 15.0},
        {"DIS-ACCT-GROUP-ID": "GOLD", "DIS-TRAN-TYPE-CD": "01", "DIS-TRAN-CAT-CD": 1, "DIS-INT-RATE": 0},
        {"DIS-ACCT-GROUP-ID": "SILVER", "DIS-TRAN-TYPE-CD": "01", "DIS-TRAN-CAT-CD": 1, "DIS-INT-RATE": 18.0}]


def fake_gemini(model, prompt, schema):
    if "Return JSON with:" in prompt:  # analysis
        arms = re.findall(r"arm (B\d+\.\w+): lines (\d+)", prompt)
        return ({"paragraphs": [], "files": [],
                 "arms": [{"id": a, "start": int(s), "rule": f"rule for {a}"} for a, s in arms]}, 100, 50)
    if "expected_transact" in str(schema):  # baseline
        t = {"description": "one account", "inputs": {"TCATBALF": [_tc(1, 1000.40)]},
             "expected_transact": [{"TRAN-AMT": "12.51", "TRAN-ID": "2022071800000001"}]}
        return ({"tests": [t]}, 100, 50)
    targets = re.findall(r"^(B\d+\.\w+):", prompt, re.M)
    tests = [WORKED_EXAMPLE,
             {"target_arm": "B04.then", "rationale": "two accounts, two groups",
              "inputs": {"TCATBALF": [_tc(1, 1000.40), _tc(2, -500.00), _tc(3, 50)],
                         "ACCTFILE": [_acct(1, "SILVER"), _acct(2), _acct(3, "GOLD")],
                         "XREFFILE": [_xref(1), _xref(2), _xref(3)], "DISCGRP": DISC}},
             {"target_arm": "B22.notfound", "rationale": "account missing",
              "inputs": {"TCATBALF": [_tc(99, 10)], "ACCTFILE": [_acct(1)], "XREFFILE": [_xref(1)]}},
             {"target_arm": targets[0] if targets else "B01.then", "rationale": "bad value",
              "inputs": {"TCATBALF": [_tc(1, "lots")]}}]
    return ({"tests": tests}, 200, 300)
