"""The sample companies: they run, their rules and limits are read from the source, and the answers stay out of the app."""
import json
import os
import re
import subprocess
from decimal import Decimal

import pytest

import eval_rules
from engine import samples
from engine.knowledge import bridge, meaning, parser, policies
from engine.pipeline import execute, knowledge, link, program, reach, store, testgen
from runner.anylang import BuildError, Program
from runner.paths import ROOT
from tests.test_pipeline import WHO, api, clean  # noqa: F401

KEY = eval_rules.KEY
BANK = "/api/projects/SAMPLE-BANKING"


def printed(text):
    return {l.split(":", 1)[0]: l.split(":", 1)[1].strip() for l in text.splitlines() if ":" in l}


def load(domain="banking", revisions=False):
    r = api.post(f"/api/samples/{domain}/load", json={"reviewer_id": WHO, "revisions": revisions})
    assert r.status_code == 200, r.text
    return r.json()


def rules_after(domain, file, old, new):
    """The rules of a company after one change in its source."""
    s = samples.sample(domain)
    files = {**s["programs"], **s["copybooks"]}
    assert old in files[file]
    files[file] = files[file].replace(old, new)
    static = parser.analyze(files, "x")
    return meaning.add(static, static.pop("rules"))


def one(rules, condition):
    return next(r for r in rules if r["condition"] == condition)


# --- the data -----------------------------------------------------------------------------------------------------

def test_every_company_has_its_files():
    counts = [s["counts"] for s in samples.listing()]
    assert [(c["programs"], c["copybooks"], c["documents"]) for c in counts] == [(6, 5, 7)] * 3
    assert all(c["tests"] >= 40 for c in counts) and all(s["score"]["expected"] == 25 for s in samples.listing())
    assert api.get("/api/samples").json()[0]["project_id"] == "SAMPLE-BANKING"
    assert "LOANELIG.cbl" in api.get("/api/samples/banking").json()["programs"] and api.get("/api/samples/retail").status_code == 404
    for d in samples.DOMAINS:
        assert all("made up" in t for t in samples.sample(d)["documents"].values())


@pytest.mark.parametrize("name", [f"{s['domain']}/{p}" for s in samples.listing() for p in s["programs"]])
def test_programs_print_what_the_policies_say(name):
    domain, mid = name.split("/")
    _, source, books = samples.program(name)
    wanted = {e["test_id"]: e["expected"] for e in json.loads((KEY / domain / "expected_outputs.json").read_text(encoding="utf8"))}
    tests = [t for t in samples.sample(domain)["tests"] if t["module"] == mid]
    assert tests
    with Program("cobol", source, books) as p:
        for t, r in zip(tests, p.run_all(tests)):
            assert printed(r["stdout"]) == wanted[t["test_id"]], t["title"]


@pytest.mark.parametrize("domain", samples.DOMAINS)
def test_the_entry_program_hands_over(domain, tmp_path):
    s, home = samples.sample(domain), samples.HOME / domain
    for f in s["programs"]:
        kind = ["-x", "-o", "main"] if f[:-4] == s["main_program"] else ["-m", "-o", f[:-4] + ".so"]
        subprocess.run(["cobc", *kind, "-std=ibm", "-I", str(home / "copybooks"), str(home / "programs" / f)], cwd=tmp_path, check=True, capture_output=True)
    code, t = {"banking": ("L", "LOANELIG"), "payroll": ("O", "OVERTIME"), "insurance": ("C", "CLAIM")}[domain]
    first = next(x for x in s["tests"] if x["module"] == t)
    out = subprocess.run(["./main"], input=code + "\n" + first["stdin"], cwd=tmp_path, env={**os.environ, "COB_LIBRARY_PATH": str(tmp_path)}, capture_output=True, text=True).stdout
    assert printed(out)["STATUS"] in ("APPROVED", "PAID")


# --- rules and limits ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("domain,file,old,new,condition,name,value", [
    ("banking", "BANKCONST.cpy", "VALUE 700.", "VALUE 750.", "CREDIT-SCORE < MIN-CREDIT-SCORE", "MIN-CREDIT-SCORE", "750"),
    ("payroll", "PAYCONST.cpy", "VALUE 1.50.", "VALUE 2.00.", "", "OVERTIME-MULTIPLIER", "2.00"),
    ("insurance", "INSCONST.cpy", "VALUE 5000.00.", "VALUE 6000.00.", "POLICY-TYPE", "STANDARD-DEDUCTIBLE", "6000.00")])
def test_a_changed_limit_changes_the_rule(domain, file, old, new, condition, name, value):
    found = [c for r in rules_after(domain, file, old, new) if r["condition"] == condition for c in r["constants"] if c["name"] == name]
    assert found and {(c["value"], c["file_name"]) for c in found} == {(value, file)}


def test_rules_follow_the_source_and_not_the_sample():
    s = samples.sample("banking")
    files = {k: v.replace("ACCOUNT-BALANCE", "ACCT-BAL") for k, v in {**s["programs"], **s["copybooks"]}.items()}
    static = parser.analyze(files, "x")
    assert one(static["rules"], "TRANSACTION-AMOUNT > ACCT-BAL")["action"].startswith("MOVE \"NO-FUNDS\"")
    source = s["programs"]["LOANELIG.cbl"]
    a, b = "IF CUSTOMER-AGE < MIN-LOAN-AGE", "IF CUSTOMER-AGE > MAX-LOAN-AGE"
    swapped = rules_after("banking", "LOANELIG.cbl", source, source.replace(a, "@").replace(b, a).replace("@", b))
    assert [g["condition"] for g in one(swapped, "CUSTOMER-AGE < MIN-LOAN-AGE")["guards"]] == ["CUSTOMER-AGE > MAX-LOAN-AGE"]


def test_a_rule_keeps_the_checks_before_it():
    rules = load()["rules"]
    approved = one(rules, "LOAN-AMOUNT > MAX-LOAN-AMOUNT")
    before = [g["condition"] for g in approved["callers"] + approved["guards"]]
    assert before == ["CUSTOMER-AGE < MIN-LOAN-AGE", "CUSTOMER-AGE > MAX-LOAN-AGE", 'KYC-STATUS NOT = "Y"', "MONTHLY-INCOME < MIN-MONTHLY-INCOME", "CREDIT-SCORE < MIN-CREDIT-SCORE", "LOAN-AMOUNT <= 0"]
    assert [c["name"] for c in one(rules, "CUSTOMER-AGE < MIN-LOAN-AGE")["constants"]] == ["MIN-LOAN-AGE"]


def test_only_a_value_that_nothing_writes_to_is_a_limit():
    text = "PROGRAM-ID. X.\nWORKING-STORAGE SECTION.\n01 LIM PIC 9(3) VALUE 7.\n01 CNT PIC 9(3) VALUE 0.\n01 OTH PIC 9(3) VALUE 5.\nPROCEDURE DIVISION.\nADD 1 TO CNT.\nMOVE LIM TO CNT OTH.\n"
    assert {k: v["value"] for k, v in meaning.constants(parser.analyze({"X.cbl": text}, "x")).items()} == {"LIM": "7"}
    two = {"A.cbl": text, "B.cbl": text.replace(" X.", " Y.").replace("VALUE 7", "VALUE 8")}
    assert meaning.constants(parser.analyze(two, "x")) == {}
    assert meaning.category({"condition": "", "action": "COMPUTE A = FUNCTION NUMVAL(B)", "else_action": ""}) == "input conversion"
    assert meaning.words('MOVE "NO-FUNDS" TO A-B') == {"MOVE", "TO", "A-B"}


def test_a_formula_over_several_lines_is_whole():
    f = next(r for r in load("payroll")["rules"] if r["action"].startswith("COMPUTE OVERTIME-AMOUNT"))
    assert f["action"].endswith("/ (WORKING-DAYS * HOURS-PER-DAY)") and {c["name"] for c in f["constants"]} == {"OVERTIME-MULTIPLIER", "HOURS-PER-DAY"}


def test_an_unknown_business_is_not_forced_into_one():
    text = "IDENTIFICATION DIVISION.\nPROGRAM-ID. ORBIT.\nDATA DIVISION.\nWORKING-STORAGE SECTION.\n01 THRUST PIC 9(4).\n01 FUEL PIC 9(4).\nPROCEDURE DIVISION.\n    IF FUEL < 10\n        MOVE 0 TO THRUST\n    END-IF\n    GOBACK.\n"
    s = api.post("/api/projects/ORBIT/analyze", json={"files": {"ORBIT.cbl": text}}).json()
    assert s["domain"]["label"] == "Unknown" and s["rules"][0]["condition"] == "FUEL < 10" and s["policy_checks"] == []


# --- policies -----------------------------------------------------------------------------------------------------

def test_policies_agree_until_a_revision_is_loaded_and_a_decision_stays():
    s = load()
    assert s["policy_checks"] and {c["status"] for c in s["policy_checks"]} == {"MATCHED"} and s["undocumented_limits"] == []
    rid = s["rules"][0]
    api.post(f"{BANK}/business-rules/{rid['rule_id']}/review", json={"source_revision": s["source_revision"], "version": 1, "reviewer_id": WHO, "decision": "approved", "explanation": "ok"})
    s = load(revisions=True)
    assert s["rules"][0]["review_status"] == "approved"  # loading again keeps what was decided
    c = next(c for c in s["policy_checks"] if c["status"] != "MATCHED" and c["name"] == "MIN-CREDIT-SCORE")
    assert (c["code_value"], c["policy_value"], c["status"], c["code_ref"]["file_id"]) == ("700", "720", "PROPOSED_POLICY_CHANGE", "BANKCONST.cpy")
    assert c["rule_ids"] == [one(s["rules"], "CREDIT-SCORE < MIN-CREDIT-SCORE")["rule_id"]] and c["decision"] is None
    body = {"source_revision": s["source_revision"], "reviewer_id": WHO, "check_id": c["check_id"], "decision": "preserve", "reason": "Not in force yet"}
    s = api.post(f"{BANK}/policies/decide", json=body).json()
    assert next(x for x in s["policy_checks"] if x["check_id"] == c["check_id"])["decision"]["reviewer_id"] == WHO
    assert api.get(f"{BANK}/feedback").json()[0]["event_type"] == "POLICY_DECIDED"
    assert api.post(f"{BANK}/policies/decide", json={**body, "check_id": "loan_policy.md:MIN-LOAN-AGE"}).status_code == 404
    # another number in the same policy: the old decision does not count for it
    text = samples.sample("banking")["revisions"]["loan_policy_v2.md"].replace("720 |", "730 |")
    s = api.post(f"{BANK}/policies", json={"source_revision": s["source_revision"], "reviewer_id": WHO, "name": "loan_policy_v2.md", "content": text}).json()
    again = next(x for x in s["policy_checks"] if x["check_id"] == c["check_id"])
    assert again["policy_value"] == "730" and again["decision"] is None


def test_a_policy_in_force_that_differs_is_a_conflict_and_nonsense_is_refused():
    s = load()
    put = lambda name, content: api.post(f"{BANK}/policies", json={"source_revision": s["source_revision"], "reviewer_id": WHO, "name": name, "content": content})
    table = "# P\n- Status: approved\n\n| Limit | Value | Name in the program |\n| --- | --- | --- |\n| Age | 25 | MIN-LOAN-AGE |\n| Gone | 1 | NO-SUCH-FIELD |\n"
    checks = {c["name"]: c["status"] for c in put("mine.md", table).json()["policy_checks"] if c["document"] == "mine.md"}
    assert checks == {"MIN-LOAN-AGE": "POLICY_CONFLICT", "NO-SUCH-FIELD": "INSUFFICIENT_EVIDENCE"}
    assert put("empty.md", "# Nothing here").status_code == 400 and policies.number("5,000") == policies.number("5000.00") and policies.number("x") is None


def test_a_changed_source_keeps_the_policies_and_asks_again():
    load(revisions=True)
    s = samples.sample("banking")
    files = {**s["programs"], **s["copybooks"]}
    files["BANKCONST.cpy"] = files["BANKCONST.cpy"].replace("VALUE 700.", "VALUE 720.")
    after = api.post(f"{BANK}/analyze", json={"files": files}).json()
    status = {(c["document"], c["status"]) for c in after["policy_checks"] if c["name"] == "MIN-CREDIT-SCORE"}
    assert status == {("loan_policy.md", "POLICY_CONFLICT"), ("loan_policy_v2.md", "MATCHED")}
    assert all(r["review_status"] == "pending" for r in after["rules"])


def test_policies_are_found_by_search_but_not_proposed_ones():
    s = load(revisions=True)
    ask = lambda q: api.post(f"{BANK}/knowledge/search", json={"source_revision": s["source_revision"], "query": q, "top_k": 50}).json()["results"]
    assert any("loan_policy.md, version 1.0" in r["content"] for r in ask("How much may a customer borrow for a loan?"))
    assert not any("loan_policy_v2" in r["content"] for r in ask("proposed revision credit score 720"))


# --- the answers stay out -----------------------------------------------------------------------------------------

def test_the_app_never_sees_the_answer_key():
    s = load(revisions=True)
    hits = api.post(f"{BANK}/knowledge/search", json={"source_revision": s["source_revision"], "query": "BANK-BR-004 expected_rule_id", "top_k": 50}).json()["results"]
    assert not any(re.search(r"-BR-\d{3}|expected_", h["content"]) for h in hits)
    for f in samples.HOME.rglob("*.*"):
        assert not re.search(r"(BANK|PAY|INS)-BR-\d|\"expected", f.read_text(encoding="utf8")), f
    for folder in ("api", "engine", "runner"):
        for f in (ROOT / folder).rglob("*.py"):
            code = re.sub(r'""".*?"""', "", f.read_text(encoding="utf8"), flags=re.S)
            assert "evaluation_only" not in code and "eval_rules" not in code, f
    assert "datasets/evaluation_only" in (ROOT / ".dockerignore").read_text(encoding="utf8").splitlines()


def test_the_score_is_measured_and_can_fall(monkeypatch):
    s = eval_rules.score("banking")
    assert json.loads(samples.SCORES.read_text(encoding="utf8"))["domains"]["banking"] == s, "Run python eval_rules.py again"
    assert s["conflicts"] == {"planted": 2, "found": 2, "false_alarms": 0}
    other = samples.sample("banking")
    broken = {**other, "copybooks": {**other["copybooks"], "BANKCONST.cpy": other["copybooks"]["BANKCONST.cpy"].replace("VALUE 700.", "VALUE 650.")},
              "programs": {**other["programs"], "WITHDRAW.cbl": other["programs"]["WITHDRAW.cbl"].replace("TRANSACTION-AMOUNT <= 0", "TRANSACTION-AMOUNT < 0")}}
    monkeypatch.setattr(samples, "sample", lambda d: broken)
    worse = eval_rules.score("banking")
    assert [m.split()[0] for m in worse["missing"]] == ["BANK-BR-004", "BANK-BR-010"] and worse["conflicts"]["false_alarms"] == 2


# --- in the pipeline ----------------------------------------------------------------------------------------------

def start(name):
    r = api.post("/api/projects", json={"sample": name, "actor": WHO})
    assert r.status_code == 200, r.text
    return store.project(r.json()["project_id"])


def test_boundary_tests_get_past_the_earlier_checks(monkeypatch):
    monkeypatch.setenv("LG_OWN_CODE", "0")  # a sample is not somebody's own code
    p = start("banking/LOANELIG")
    assert p["kind"] == "console" and [f["file_name"] for f in p["files"]] == ["LOANELIG.cbl", "BANKCONST.cpy", "CUSTOMER.cpy", "LOAN.cpy"] and not program.analyze(p)["unresolved"]
    tests = {t["title"]: t for t in testgen.generate(p, program.analyze(p), [])}
    ask = ["An ordinary case", *(f"CREDIT-SCORE is {w} MIN-CREDIT-SCORE (700)" for w in ("just below", "exactly", "just above")), *(f"LOAN-AMOUNT is {w} MAX-LOAN-AMOUNT" for w in ("exactly", "just above"))]
    assert [tests[t]["input_data"]["IN-SCORE"] for t in ask[1:4]] == ["699", "700", "701"]
    with execute.open_original(p) as original:
        out = [printed(r["stdout"]) for r in original.run_all([tests[t] for t in ask])]
    assert [o["STATUS"] for o in out] == ["APPROVED", "REJECTED", "APPROVED", "APPROVED", "APPROVED", "REJECTED"]
    assert (out[1]["REASON"], out[5]["REASON"]) == ("LOW-CREDIT", "AMOUNT-HIGH")


@pytest.mark.parametrize("name", [f"{s['domain']}/{p}" for s in samples.listing() for p in s["programs"]])
def test_generated_tests_run_on_every_sample(name):
    p = start(name)
    suite = testgen.save(p["project_id"], testgen.generate(p, program.analyze(p), [])[:testgen.MOST], WHO, "test")
    e = execute.run_original(p, suite, WHO)
    assert e["status"] == "completed", e["error"]
    assert all(r["status"] == "completed" and r["stable"] and r["lines_hit"] for r in e["results"].values())


def test_the_deductible_is_reached_behind_seven_checks():
    n, source, books = samples.program("insurance/CLAIM")
    a = program.analyze({"source": source, "files": [{"file_name": n}, *({"file_name": k} for k in books)]})
    base, found = reach.cases(source, "\n".join(books.values()), a)
    assert {"AFTER-DEDUCTIBLE is just above AVAILABLE-COVERAGE", "CLAIM-AMOUNT is just above MANUAL-REVIEW-LIMIT (200000.00)"} <= {t["title"] for t in found}
    with Program("cobol", source, books) as p:
        assert printed(p.run("".join(v + "\n" for v in base.values()))["stdout"])["STATUS"] == "APPROVED"


def test_what_the_reader_does_not_follow_is_left_out():
    for bad in ("A = 1 OR 2", "(A = 1)", "A = 1 AND B = 2 OR C = 3", "NOT A = 1", "END-OF-FILE"):
        with pytest.raises(reach.Unknown):
            reach.Reader.parts(bad)
    assert reach.Reader.parts('A NOT = "x y" AND B IS GREATER THAN 5') == ("AND", [("A", "<>", '"x y"'), ("B", ">", "5")])
    assert reach.cases("       IDENTIFICATION DIVISION.\n       PROGRAM-ID. N.\n       PROCEDURE DIVISION.\n           GOBACK.\n", "", {"branches": [], "paragraphs": []}) == (None, [])


def test_your_own_program_with_copybooks_and_a_missing_one(monkeypatch):
    n, source, books = samples.program("payroll/LEAVE")
    body = {"source": source.replace("MAX-PAID-LEAVE\n", "MAX-PAID-LEAVE \n", 1), "file_name": n, "copybooks": books, "actor": WHO}
    monkeypatch.setenv("LG_OWN_CODE", "0")
    assert api.post("/api/projects", json=body).status_code == 400
    monkeypatch.setenv("LG_OWN_CODE", "1")
    p = store.project(api.post("/api/projects", json=body).json()["project_id"])
    assert p["kind"] == "console" and p["own"]
    assert execute.compile_original(p)["status"] == "completed"
    assert api.post("/api/projects", json={"sample": "banking/BANKMAIN"}).status_code == 404 and api.post("/api/projects", json={"sample": "x"}).status_code == 404
    with pytest.raises(BuildError):
        Program("cobol", source, {"../x.cpy": ""})


def test_field_sizes_are_counted_and_match_what_cobol_prints():
    p = start("banking/LOANELIG")
    sizes = {s.split()[1]: s for s in program.field_sizes("\n".join([p["source"], *program.copybooks(p).values()]))}
    assert "always 15 characters" in sizes["SHOWN-MAXIMUM"] and 'f"{value:15.2f}"' in sizes["SHOWN-MAXIMUM"]
    assert "9 digits before the decimal point and 2 after" in sizes["MONTHLY-INCOME"] and "always 15 characters" in sizes["IN-SCORE"]
    with execute.open_original(p) as original:
        for income in ("30000.25", "-30000.25", "999999999.99", "0"):
            out = original.run(f"35\n{income}\n725\nY\n1\n")["stdout"]
            shown = next(l for l in out.splitlines() if l.startswith("MAXIMUM: "))[len("MAXIMUM: "):]
            assert shown == f"{Decimal(income) * 20:15.2f}"
        long_flag, long_income = ("35\n30000.25\n725\nYES\n5\n", "35\n1999999999.99\n725\nY\n5\n")
        assert printed(original.run(long_flag)["stdout"])["STATUS"] == "APPROVED"  # the rest of a line is lost
        assert printed(original.run(long_income)["stdout"])["MAXIMUM"] == str(Decimal("999999999.99") * 20)
    odd = "".join(f"       01  {f}.\n" for f in ("A PIC ZZ,ZZ9.99", "B PIC 9(4)", "C PIC X", "D PIC N(3)", "E PIC X(99999999)"))
    assert [s.split(": ")[1] for s in program.field_sizes(odd)] == ["edited, always 9 characters.", "4 digits before the decimal point and 0 after, no sign.", "text, always 1 characters."]


def test_the_copybooks_reach_the_prompt_and_the_rules_reach_modernize(monkeypatch):
    from engine.pipeline import convert
    monkeypatch.setattr(bridge, "port", link.Port())
    knowledge.connect(link.SERVICE)
    p = start("banking/LOANELIG")
    link.SERVICE.index(p)
    listed = api.get(f"/api/projects/{p['project_id']}/rules").json()["rules"]
    assert any("CREDIT-SCORE < MIN-CREDIT-SCORE" in r["condition"] for r in listed)
    more = convert._more(p, convert.approved_context(p)[0], "loan")[0]
    assert "MIN-CREDIT-SCORE        PIC 9(3) VALUE 700." in more and "- SHOWN-MAXIMUM PIC -(11)9.99: edited, always 15 characters" in more
