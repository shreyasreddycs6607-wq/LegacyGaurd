"""Test inputs for the programs that run on the stand-in (runner/region.py), written by LegacyGuard, not Gemini.

An online program needs a conversation: open the screen, fill it in, confirm. PATHS holds working conversations per
program; around them the same few variations are tried for every program: another key at each step, and other values
in each field. The loop keeps only the tests that reach new code. GnuCOBOL still produces every expected output.
"""
import re
from functools import cache

from runner import programs
from runner.codec import decode
from runner.paths import IO_FAULT

NOTE = "(written by LegacyGuard, not Gemini)"
CARD, ACCOUNT = "0500024453765740", "00000000050"  # the first row of CardDemo's cross-reference file
ODD = {"blank": "", "an asterisk": "*", "letters": "ABCDEFGHIJ" * 6, "zeros": "0" * 60, "nines": "9" * 60, "symbols": "#-?/" * 15}
ROW = r"(SEL|CRDSEL|TRTSEL)\d"  # the field that picks a row of a list
LIMIT = 300  # candidates per program


def step(key: str = "ENTER", **fields) -> dict:
    return {"KEY": key, **fields}


OPEN = step()
_NEW_TRAN = dict(ACTIDIN=ACCOUNT, TTYPCD="01", TCATCD="0001", TRNSRC="POS TERM", TDESC="Coffee", TRNAMT="-00000012.50",
                 TORIGDT="2022-07-18", TPROCDT="2022-07-18", MID="800000000", MNAME="Corner shop", MCITY="Seattle", MZIP="98101")
_USER = dict(FNAME="Ana", LNAME="Lima", USERID="USER0099", PASSWD="PASSWORD", USRTYPE="U")
_ACCT = dict(ACSTTUS="N", ACRDLIM="7,000.00", ACSSTTE="OR", ACSZIPC="97401", ACSPH1A="503", ACSPH1B="555", ACSPH1C="0100",
             ACSPH2A="503", ACSPH2B="555", ACSPH2C="0101", ACSCITY="Salem", ACSFNAM="Aniya", ACSMNAM="Alba", ACSLNAM="Von",
             ACTSSN1="531", ACTSSN2="24", ACTSSN3="8469", ACSEFTC="0074883577", ACSPFLG="Y", ACSTFCO="623")
_CARD = dict(ACCTSID=ACCOUNT, CARDSID=CARD)

# Working conversations: [(what happens, steps)]
PATHS: dict[str, list[tuple[str, list[dict]]]] = {
    "COSGN00C": [("a customer signs on", [OPEN, step(USERID="USER0001", PASSWD="PASSWORD")]),
                 ("an administrator signs on", [OPEN, step(USERID="ADMIN001", PASSWD="PASSWORD")]),
                 ("a wrong password", [OPEN, step(USERID="USER0001", PASSWD="WRONG")])],
    "COMEN01C": [(f"menu option {n}", [OPEN, step(OPTION=f"{n:02}")]) for n in (1, 11, 12)],
    "COADM01C": [(f"menu option {n}", [OPEN, step(OPTION=f"{n:02}")]) for n in (1, 5, 9)],
    "COBIL00C": [("the balance is paid", [OPEN, step(ACTIDIN=ACCOUNT), step(ACTIDIN=ACCOUNT, CONFIRM="Y")]),
                 ("the payment is declined", [OPEN, step(ACTIDIN=ACCOUNT, CONFIRM="N")])],
    "COACTVWC": [("an account is shown", [OPEN, step(ACCTSID=ACCOUNT)])],
    "COACTUPC": [("an account is changed and saved", [OPEN, step(ACCTSID=ACCOUNT), step(**_ACCT), step("PF5"), OPEN]),
                 ("a change is cancelled", [OPEN, step(ACCTSID=ACCOUNT), step(**_ACCT), step("PF12")]),
                 ("nothing is changed", [OPEN, step(ACCTSID=ACCOUNT), OPEN])],
    "COCRDLIC": [("a card is picked to view", [OPEN, step(CRDSEL1="S")]), ("a card is picked to change", [OPEN, step(CRDSEL2="U")]),
                 ("two pages forward, two back", [OPEN, step("PF8"), step("PF8"), step("PF7"), step("PF7"), step("PF7")]),
                 ("to the last page and past it", [OPEN, *[step("PF8")] * 8]),
                 ("the list is filtered", [OPEN, step(ACCTSID=ACCOUNT), step(CARDSID=CARD)]),
                 ("two cards picked", [OPEN, step(CRDSEL1="S", CRDSEL3="U")])],
    "COCRDSLC": [("a card is shown", [OPEN, step(**_CARD)])],
    "COCRDUPC": [("a card is changed and saved", [OPEN, step(**_CARD), step(CRDNAME="ANIYA VON SMITH", CRDSTCD="N", EXPMON="12",
                                                                            EXPYEAR="2027"), step("PF5"), OPEN]),
                 ("a change is cancelled", [OPEN, step(**_CARD), step(CRDNAME="ANIYA VON SMITH"), step("PF12")]),
                 ("nothing is changed", [OPEN, step(**_CARD), OPEN])],
    "COPAUS0C": [("an authorisation is picked", [OPEN, step(ACCTID=ACCOUNT), step(ACCTID=ACCOUNT, SEL0001="S")]),
                 ("next page and back", [OPEN, step(ACCTID=ACCOUNT), step("PF8"), step("PF8"), step("PF7"), step("PF7")])],
    "COPAUS1C": [("marked as fraud, then unmarked", [OPEN, step("PF5"), step("PF5")]),
                 ("the next authorisation", [OPEN, step("PF8"), step("PF8")])],
    "CORPT00C": [("this month's report", [OPEN, step(MONTHLY="X"), step(MONTHLY="X", CONFIRM="Y")]),
                 ("this year's report", [OPEN, step(YEARLY="X", CONFIRM="Y")]),
                 ("a report for chosen dates", [OPEN, step(CUSTOM="X", SDTMM="01", SDTDD="01", SDTYYYY="2022", EDTMM="06",
                                                           EDTDD="30", EDTYYYY="2022", CONFIRM="Y")]),
                 ("a date that does not exist", [OPEN, step(CUSTOM="X", SDTMM="02", SDTDD="30", SDTYYYY="2022", EDTMM="02",
                                                            EDTDD="30", EDTYYYY="2022", CONFIRM="Y")]),
                 ("the report is declined", [OPEN, step(MONTHLY="X", CONFIRM="N")])],
    "COTRN00C": [("a transaction is picked", [OPEN, step(SEL0001="S")]),
                 ("pages forward and back", [OPEN, step("PF8"), step("PF8"), step("PF7"), step("PF7"), step("PF7")]),
                 ("the last page", [OPEN, step(TRNIDIN="0000000900000000"), step("PF8"), *[step("PF8")] * 5])],
    "COTRN01C": [("a transaction is shown", [OPEN, step(TRNIDIN="0000000000683580")])],
    "COTRN02C": [("a transaction is added", [OPEN, step(**_NEW_TRAN), step(**_NEW_TRAN, CONFIRM="Y")]),
                 ("found by card number", [OPEN, step(**{**_NEW_TRAN, "ACTIDIN": "", "CARDNIN": CARD}, CONFIRM="Y")]),
                 ("a date that does not exist", [OPEN, step(**{**_NEW_TRAN, "TORIGDT": "2022-02-30"}),
                                                 step(**{**_NEW_TRAN, "TPROCDT": "2022-02-30"})]),
                 ("the last transaction is copied", [OPEN, step("PF5", ACTIDIN=ACCOUNT)])],
    "COTRTLIC": [("a type is renamed", [OPEN, step(TRTSEL1="U", TRTYPD1="Shopping"), step("PF10", TRTSEL1="U", TRTYPD1="Shopping"), OPEN]),
                 ("an unused type is deleted", [OPEN, step(TRTSEL4="D"), step("PF10", TRTSEL4="D"), OPEN]),
                 ("the list is filtered", [OPEN, step(TRTYPE="01"), step(TRDESC="Pay")]),
                 ("two rows picked", [OPEN, step(TRTSEL1="U", TRTSEL2="D")]),
                 ("pages forward and back", [OPEN, step("PF8"), step("PF8"), step("PF7"), step("PF7")])],
    "COTRTUPC": [("a type is renamed", [OPEN, step(TRTYPCD="01"), step(TRTYPCD="01", TRTYDSC="Shopping"), step("PF5"), OPEN]),
                 ("a type is added", [OPEN, step(TRTYPCD="42"), step("PF5"), step(TRTYPCD="42", TRTYDSC="Gift"), step("PF5"), OPEN]),
                 ("a type still in use is deleted", [OPEN, step(TRTYPCD="01"), step("PF4"), step("PF4"), OPEN]),
                 ("an unused type is deleted", [OPEN, step(TRTYPCD="42"), step("PF5"), step(TRTYPCD="42", TRTYDSC="Gift"), step("PF5"),
                                                OPEN, step(TRTYPCD="42"), step("PF4"), step("PF4"), OPEN]),
                 ("a delete is cancelled", [OPEN, step(TRTYPCD="01"), step("PF4"), step("PF12")])],
    "COUSR00C": [("a user is picked to change", [OPEN, step(SEL0001="U")]), ("a user is picked to delete", [OPEN, step(SEL0002="D")]),
                 ("pages forward and back", [OPEN, step("PF8"), step("PF8"), step("PF7"), step("PF7")])],
    "COUSR01C": [("a user is added", [OPEN, step(**_USER)]), ("the user exists", [OPEN, step(**{**_USER, "USERID": "USER0001"})])],
    "COUSR02C": [("a user is changed", [OPEN, step(USRIDIN="USER0001"), step("PF5", USRIDIN="USER0001", FNAME="Lawrie")]),
                 ("nothing is changed", [OPEN, step(USRIDIN="USER0001"), step("PF5", USRIDIN="USER0001")])],
    "COUSR03C": [("a user is deleted", [OPEN, step(USRIDIN="USER0001"), step("PF5", USRIDIN="USER0001")])],
}


def _rows(mid: str, key: str) -> list[dict]:
    lay = programs.spec(mid).layout(key)
    return [{k: str(v) for k, v in decode(lay, r).items()} for r in programs.sample_records(mid, key)]


def _more_rows(mid: str) -> list[tuple[str, dict]]:
    """Situations made with the data instead of the screen."""
    if mid in ("COTRN00C", "COTRN02C", "COBIL00C"):
        return [("no transactions yet", {"TRANSACT": _rows(mid, "TRANSACT")[:1]})]
    if mid == "COTRTLIC":  # more types than fit on a page
        rows = [{"TRAN-TYPE": f"{n:02}", "TRAN-TYPE-DESC": f"Type {n}"} for n in range(1, 24)]
        return [("23 types", {"TRANTYPE": rows}), ("no types", {"TRANTYPE": [{"TRAN-TYPE": "99", "TRAN-TYPE-DESC": "Last"}]})]
    if mid == "COUSR00C":
        row = _rows(mid, "USRSEC")[0]
        return [("25 users", {"USRSEC": [{**row, "SEC-USR-ID": f"USER{n:04}"} for n in range(25)]})]
    if mid in ("COPAUS0C", "COPAUS1C"):
        base = _rows(mid, "PAUTDTL1")[0]
        many = [{**base, "PA-AUTH-DATE-9C": str(77801 + n), "PA-AUTH-RESP-CODE": "00" if n % 2 else "05",
                 "PA-AUTH-RESP-REASON": r, "PA-AUTH-FRAUD": "F" if n == 3 else ""}
                for n, r in enumerate(("0000", "3100", "4100", "4200", "4300", "5100", "5200", "9000", "1234", "0000", "0000", "0000"))]
        return [("12 authorisations", {"PAUTDTL1": many})]
    return []


def _commarea(mid: str) -> dict:
    """The COMMAREA the first screen starts from, where the program needs more than a signed-on user."""
    base = _rows(mid, "COMMAREA")[0]
    if mid == "COPAUS1C":  # its caller COPAUS0C passes the key of the authorisation it picked
        return {**base, "CDEMO-CPVD-PAU-SEL-FLG": "S", "CDEMO-CPVD-PAU-SELECTED": programs.sample_records(mid, "PAUTDTL1")[0][6:14]}
    return base


def _keys(mid: str) -> list[str]:
    code = programs._code(programs.patched_source(mid))
    used = {int(n) for n in re.findall(r"\b(?:DFHPF|CCARD-AID-PFK)(\d+)", code)}
    return [*(f"PF{n}" for n in sorted(used)), "PF9", "CLEAR"]


@cache
def situations(mid: str) -> list[tuple[str, dict]]:
    """(what happens, inputs) without any variation: the starting points for the failure tests too."""
    p = programs.spec(mid)
    if "SCREEN" in p.extras:
        start = _commarea(mid)
        out = [(what, {"COMMAREA": [start], "SCREEN": steps}) for what, steps in PATHS[mid]]
        return out + [(f"{more}: {what}", {**i, **rows}) for more, rows in _more_rows(mid) for what, i in out]
    if mid == "COPAUS2C":
        area = {"WS-ACCT-ID": ACCOUNT, "WS-CUST-ID": "50", "PA-AUTH-ORIG-DATE": "220718", "PA-AUTH-TIME-9C": "898499999",
                "PA-CARD-NUM": CARD, "PA-TRANSACTION-AMT": "100.00", "PA-MERCHANT-NAME": "CORNER SHOP", "PA-PROCESSING-CODE": "0",
                "PA-POS-ENTRY-MODE": "0"}
        known = {"CARD-NUM": CARD, "AUTH-TS": "2022-07-18-10.15.00.000000"}
        return [(f"fraud {what}", {"COMMAREA": [{**area, "WS-FRD-ACTION": a}], **rows}) for what, a, rows in
                (("reported", "F", {}), ("removed", "R", {}), ("reported twice", "F", {"AUTHFRDS": [known]}))]
    if mid == "COACCT01":
        return [(f"request {f} for account {k}", {"MQIN": [{"WS-FUNC": f, "WS-KEY": k}]})
                for f, k in (("INQA", ACCOUNT), ("INQA", "00000099999"), ("XXXX", ACCOUNT), ("INQA", "0"))] + [("no request", {"MQIN": []})]
    if mid == "COPAUA0C":
        ok = _rows(mid, "MQIN")[0]
        acct = {**_rows(mid, "ACCTDAT")[49]}
        return [(what, {"MQIN": [ok, {**ok, **change}], **rows}) for what, change, rows in (
            ("two approved requests", {}, {}), ("more than the credit left", {"PA-RQ-TRANSACTION-AMT": "9999999.99"}, {}),
            ("an unknown card", {"PA-RQ-CARD-NUM": "1" * 16}, {}), ("no earlier authorisations", {}, {"PAUTSUM0": [{"PA-ACCT-ID": "1"}]}),
            ("more requests than it takes in one run", {}, {"MQIN": [ok] * 502}),
            ("the account is missing", {}, {"ACCTDAT": [{**acct, "ACCT-ID": "1"}]}),
            ("the customer is missing", {}, {"CUSTDAT": [{"CUST-ID": "1"}]}))]
    if mid == "CBPAUP0C":
        d = _rows(mid, "PAUTDTL1")
        card = {"P-EXPIRY-DAYS": "05", "FILLER": ",", "P-CHKP-FREQ": "00001", "FILLER-2": ",", "P-CHKP-DIS-FREQ": "00001", "FILLER-3": ",",
                "P-DEBUG-FLAG": "Y"}
        gone = [{**r, "PA-AUTH-DATE-9C": str(99999 - 22100)} for r in d]
        one = {**_rows(mid, "PAUTSUM0")[0], "PA-DECLINED-AUTH-CNT": "0"}
        return [("a checkpoint after every account", {"SYSIN": [card]}), ("everything has expired", {"SYSIN": [card], "PAUTDTL1": gone,
                                                                                                    "PAUTSUM0": [one, {**one, "PA-ACCT-ID": "51"}]}),
                ("an empty parameter card", {"SYSIN": [{"P-EXPIRY-DAYS": "XX"}]})]
    if mid == "COBTUPDT":
        lay = [f.name for f in programs.spec(mid).layout("INPFILE")]
        rows = ("A42Gift", "A01Again", "U01Shopping", "U77Nothing", "D04", "D01", "D88", "*comment", "X01Unknown")
        return [(f"the line {r!r}", {"INPFILE": [dict(zip(lay, (r[:1], r[1:3], r[3:])))]}) for r in rows]
    if mid == "PAUDBLOD":
        root, kid = _rows(mid, "INFILE1"), _rows(mid, "INFILE2")
        empty = {"PAUTSUM0": [{"PA-ACCT-ID": "999"}], "PAUTDTL1": [{"ROOT-SEG-KEY": "999"}]}
        return [("an empty database", empty), ("every segment twice", {**empty, "INFILE1": root * 2, "INFILE2": kid * 2}),
                ("a child without its parent", {**empty, "INFILE2": [{**kid[0], "ROOT-SEG-KEY": "777"}]})]
    return [("the sample data", {})]


def online_tests(mid: str) -> list[dict]:
    """Candidate tests for one program: its situations, then one change to them at a time."""
    base = situations(mid)
    out = [(f"{what[0].upper()}{what[1:]}", inputs) for what, inputs in base]
    if "SCREEN" in programs.spec(mid).extras:
        area = base[0][1]["COMMAREA"][0]
        out.append(("Started without a COMMAREA", {"SCREEN": [step("START")]}))
        out.append(("Back from another program, screen already open", {"COMMAREA": [{**area, "CDEMO-PGM-CONTEXT": "1"}], "SCREEN": [OPEN, OPEN]}))
        out.append(("No caller named, then PF3", {"COMMAREA": [{**area, "CDEMO-FROM-PROGRAM": "", "CDEMO-FROM-TRANID": ""}],
                                                  "SCREEN": [OPEN, step("PF3")]}))
        for caller, tran, screen in (("COCRDLIC", "CCLI", "COCRDLI"), ("COTRN00C", "CT00", ""), ("COUSR00C", "CU00", ""),
                                     ("COTRTLIC", "CTLI", ""), ("COADM01C", "CA00", "")):
            sel = {k: v for k, v in {"CDEMO-CT01-TRN-SELECTED": "0000000000683580", "CDEMO-CU02-USR-SELECTED": "USER0001",
                                     "CDEMO-CU03-USR-SELECTED": "USER0001", "CDEMO-CT02-TRN-SELECTED": CARD,
                                     "CDEMO-CB00-TRN-SELECTED": ACCOUNT}.items() if k in area}
            out.append((f"Called from {caller}, then PF3", {
                "COMMAREA": [{**area, **sel, "CDEMO-FROM-PROGRAM": caller, "CDEMO-FROM-TRANID": tran, "CDEMO-USER-TYPE": "A",
                              "CDEMO-LAST-MAPSET": screen}], "SCREEN": [OPEN, step("PF12"), step("PF3")]}))
        for what, inputs in [b for b in base if ": " not in b[0]]:
            steps, rest = inputs["SCREEN"], {k: v for k, v in inputs.items() if k != "SCREEN"}
            for n in range(1, len(steps) + 1):
                out += [(f"{key} after {n} step{'s' * (n > 1)} of: {what}", {**rest, "SCREEN": [*steps[:n], step(key)]})
                        for key in _keys(mid)]
        size = {f.name for f in programs.spec(mid).layout("SCREEN")}
        for f in sorted(n for n in size if re.match(ROW, n)):
            out += [(f"Row {f[-2:].lstrip('L0')} picked with {c}", {"COMMAREA": [area], "SCREEN": [OPEN, step(**{f: c})]}) for c in "SX"]
        done = set()
        for what, inputs in sorted(base, key=lambda b: -max(map(len, b[1]["SCREEN"])))[:2]:  # the fullest screens
            steps, rest = inputs["SCREEN"], {k: v for k, v in inputs.items() if k != "SCREEN"}
            for n, s in enumerate(steps):
                typed = [k for k in s if k != "KEY"]
                for name, value in ODD.items():
                    if len(typed) > 1:
                        out.append((f"Every field {name}, step {n + 1} of: {what}",
                                    {**rest, "SCREEN": [*steps[:n], {**s, **dict.fromkeys(typed, value)}, OPEN]}))
                for f in typed:
                    out += [(f"{f} is {name}, step {n + 1} of: {what}", {**rest, "SCREEN": [*steps[:n], {**s, f: value}, OPEN]})
                            for name, value in ODD.items() if len(typed) < 20 or name in ("letters", "zeros")]
                    done.add(f)
        # Every field a user can type in gets odd values, also those the conversations above leave as they are.
        screens = [(what, inputs, n) for what, inputs in base if ": " not in what for n in range(1, len(inputs["SCREEN"]))]
        for f in sorted(size - done - {"KEY"}):
            if re.search(r"\d$", f):
                continue  # a row of a list
            what, inputs, n = max(screens, key=lambda x: (f in x[1]["SCREEN"][x[2]], len(x[1]["SCREEN"][x[2]])))
            steps = inputs["SCREEN"]
            here = {k: v for k, v in steps[n].items() if not re.match(ROW, k)}  # picking a row would leave the screen
            out += [(f"{f} is {name}, step {n + 1} of: {what}", {**inputs, "SCREEN": [*steps[:n], {**here, f: value}, OPEN]})
                    for name, value in ODD.items()]
    seen, tests = set(), []
    for what, inputs in out:
        inputs = _fit(mid, inputs)
        if repr(inputs) not in seen:
            seen.add(repr(inputs))
            tests.append({"target_arm": "", "inputs": inputs, "rationale": f"{what} {NOTE}."})
    return tests[:LIMIT]


def _fit(mid: str, inputs: dict) -> dict:
    """Cut screen values to the size of their field, as a screen does."""
    if "SCREEN" not in inputs:
        return inputs
    size = {f.name: f.length for f in programs.spec(mid).layout("SCREEN")}
    return {**inputs, "SCREEN": [{k: v[:size[k]] for k, v in s.items() if k in size} for s in inputs["SCREEN"]]}


# What each kind of store can answer when an operation fails, by operation
FAILURES = {
    "CICS FILE": {"READ": ("17", "13"), "START": ("17", "13"), "WRITE": ("17", "14"), "REWRITE": ("17", "13"), "DELETE": ("17",)},
    "DB2 TABLE": {"READ": ("-904",), "WRITE": ("-904",), "REWRITE": ("-911", "-904"), "DELETE": ("-532", "-904"), "OPEN": ("-904",),
                  "CLOSE": ("-904",)},
    "IMS SEGMENT": {"OPEN": ("TE", "TC"), "READ": ("BA",), "WRITE": ("BA",), "REWRITE": ("BA",), "DELETE": ("BA",), "CLOSE": ("BA",)},
    "GSAM FILE": {"WRITE": ("AI",)}, "TD QUEUE": {"WRITE": ("44",)},
    "MQ QUEUE": {"OPEN": ("2085",), "READ": ("2016",), "WRITE": ("2053",), "CLOSE": ("2019",)},
}


def failure_tests(mid: str) -> list[dict]:
    """One candidate per operation on what the stand-in holds, failing in each situation of the program."""
    out = []
    for f in programs.spec(mid).files:
        for op, codes in FAILURES.get(f.org, {}).items():
            if (op in ("WRITE", "REWRITE", "DELETE") and not f.is_output) or (op == "READ" and not f.is_input):
                continue
            for what, inputs in [s for s in situations(mid) if ": " not in s[0]][:5]:
                for code in codes:
                    out += [{"inputs": _fit(mid, {**inputs, IO_FAULT: f"{f.key} {op} {code}{nth}"}),
                             "rationale": f"{op} on {f.key} answers {code}{f' (statement {nth[2:]} doing so)' if nth else ''}, while: {what} {NOTE}."}
                            for nth in ("", " #2", " #3")]
    return out
