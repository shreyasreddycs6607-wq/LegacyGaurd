"""The 30 programs that need CICS, DB2, IMS or MQ, run on LegacyGuard's stand-in (runner/mainframe.py, region.py)."""
import re
import shutil

import pytest

from engine.generate import build_prompt_for, encode_inputs, io_fault_tests
from engine.layout_inputs import layout_tests
from engine.online import ACCOUNT, OPEN, PATHS, online_tests, situations, step
from runner import genrun, mainframe, programs
from runner.codec import decode
from runner.region import Param, Region, packed

REGION = [m for m, e in programs.BATCH.items() if e == "region"]
needs_cobc = pytest.mark.skipif(shutil.which("cobc") is None, reason="GnuCOBOL not installed")


def play(mid, inputs):
    r = genrun.run(mid, encode_inputs(inputs, mid))
    r["events"] = [e.strip() for e in r.get("EVENTS", [])]
    r["screens"] = [decode(programs.spec(mid).layout("SCREENOUT"), s) for s in r.get("SCREENOUT", [])]
    return r


def path(mid, what):
    return next(i for w, i in situations(mid) if w == what)


# ── translation ──

def test_there_are_30_and_no_line_moves():
    assert len(REGION) == 30
    for mid in REGION:
        text = programs.patched_source(mid)
        cobol, commands = mainframe.translate(mid, text)
        assert len(cobol.split("\n")) == len(text.split("\n")), mid
        assert not re.search(r"^.{6} .*\bEXEC\s+(CICS|SQL|DLI)\b", cobol, re.M | re.I), mid
        for key, c in commands.items():
            assert key == f"{mid}:{c.line}" and "EXEC" in text.split("\n")[c.line - 1].upper()


def test_an_exec_block_becomes_one_call_on_its_own_lines():
    src = ("       PROCEDURE DIVISION.\n           EXEC CICS READ DATASET('USRSEC')\n                INTO(REC) RIDFLD(K)\n"
           "                RESP(R) END-EXEC.\n           GOBACK.")
    cobol, commands = mainframe.translate("X", src)
    (key, c), = commands.items()
    assert key == "X:2" and c.verb == "READ" and {"DATASET", "INTO", "RIDFLD"} <= set(c.args) and "RESP" in c.flags
    assert "CALL 'LGEXEC' USING 'X:2'" in cobol and cobol.split("\n")[4].strip() == "GOBACK."


def test_map_fields_are_what_the_program_reads():
    assert [f.name for f in programs.spec("COSGN00C").layout("SCREEN")] == ["KEY", "USERID", "PASSWD"]
    rows = [f.name for f in programs.spec("COTRTLIC").layout("SCREEN")]  # read there as a table, TRTSELI(I)
    assert "TRTSEL1" in rows and "TRTYPD7" in rows


# ── the stand-in ──

def test_packed():
    assert packed(b"\x12\x3c") == 123 and packed(b"\x12\x3d") == -123 and packed(b"AB") is None


def test_region_sql_tables_come_from_the_records():
    r = Region(programs.spec("COTRTLIC"), {"TRANTYPE": ["01Purchase".ljust(60)], "TRANCATG": []})
    assert r.db.execute("SELECT COUNT(*) FROM TRANSACTION_TYPE").fetchone() == (1,)


def test_param_text_drops_padding():
    assert Param(0, 0, 0, b"AB \0").text == "AB"


@pytest.mark.parametrize("fault,mid", [("ACCTDAT READ 17", "COACTVWC"), ("TRANTYPE READ -911", "COTRTLIC"), ("PAUTSUM0 READ BA", "COPAUS1C"),
                                       ("MQIN OPEN 2085", "CODATE01")])
def test_faults_use_the_codes_of_each_kind_of_store(fault, mid):
    assert genrun.parse_fault(mid, fault)
    with pytest.raises(ValueError):
        genrun.parse_fault(mid, fault.split()[0] + " READ 30; rm")


# ── candidates ──

@pytest.mark.parametrize("mid", REGION)
def test_every_candidate_encodes_and_says_who_wrote_it(mid):
    cands = layout_tests(mid) + io_fault_tests(mid)
    assert 0 < len(cands) <= 600
    for t in cands:
        encode_inputs(t["inputs"], mid)
        assert "not Gemini" in t["rationale"]


def test_every_screen_program_has_a_conversation():
    assert set(PATHS) == {m for m in REGION if "SCREEN" in programs.spec(m).extras}


def test_every_field_a_user_can_type_in_gets_odd_values():
    about = {t["rationale"].split(" is ")[0] for t in online_tests("COACTUPC")}
    assert {"OPNYEAR", "DOBDAY", "ACURBAL", "ACSTTUS"} <= about  # the conversations never fill in the first three
    asked = [t["inputs"]["SCREEN"][1] for t in online_tests("COUSR00C") if t["rationale"].startswith("USRIDIN is letters")]
    assert asked and "SEL0001" not in asked[0]  # picking a user would leave the screen before the field is read


def test_the_prompt_explains_screens():
    text = build_prompt_for("COSGN00C", {"branches": []}, [], [])
    assert "online program COSGN00C" in text and "KEY is the key pressed" in text and "PASSWD" in text
    assert "COBOL batch program CBTRN02C" in build_prompt_for("CBTRN02C", {"branches": []}, [], [])


# ── real runs ──

@needs_cobc
def test_sign_on():
    r = play("COSGN00C", path("COSGN00C", "a customer signs on"))
    assert "XCTL COMEN01C" in r["events"]
    assert "XCTL COADM01C" in play("COSGN00C", path("COSGN00C", "an administrator signs on"))["events"]
    r = play("COSGN00C", path("COSGN00C", "a wrong password"))
    assert "Wrong Password" in r["screens"][-1]["ERRMSG"] and not any("XCTL" in e for e in r["events"])


@needs_cobc
def test_paying_a_bill_adds_a_transaction_and_empties_the_account():
    r = play("COBIL00C", path("COBIL00C", "the balance is paid"))
    paid = next(a for a in r["ACCTDAT"] if a.startswith(ACCOUNT))
    assert decode(programs.spec("COBIL00C").layout("ACCTDAT"), paid)["ACCT-CURR-BAL"] == 0
    assert sum("BILL PAYMENT - ONLINE" in t for t in r["TRANSACT"]) == 1


@needs_cobc
def test_a_failed_write_keeps_the_old_data():
    good = play("COUSR01C", path("COUSR01C", "a user is added"))
    bad = play("COUSR01C", {**path("COUSR01C", "a user is added"), "IO_FAULT": "USRSEC WRITE 17"})
    assert any(u.startswith("USER0099") for u in good["USRSEC"]) and bad["fault_fired"]
    assert len(bad["USRSEC"]) == len(good["USRSEC"]) - 1 and "Unable to Add" in bad["screens"][-1]["ERRMSG"]


@needs_cobc
def test_db2_update_and_a_type_still_in_use():
    r = play("COTRTUPC", path("COTRTUPC", "a type is renamed"))
    assert any(t.startswith("01Shopping") for t in r["TRANTYPE"])
    r = play("COTRTUPC", path("COTRTUPC", "an unused type is deleted"))
    assert r["rc"] == 0 and not any(t.startswith("42") for t in r["TRANTYPE"])
    # A real defect in CardDemo: after DB2 refuses the delete (-532), the next ENTER ends the task abnormally.
    r = play("COTRTUPC", path("COTRTUPC", "a type still in use is deleted"))
    assert "-532" in str(r["screens"][-1].values()) and r["rc"] == 16 and r["events"][-1] == "ABEND 9999"


@needs_cobc
def test_mq_request_gets_one_reply():
    r = play("COACCT01", {"MQIN": [{"WS-FUNC": "INQA", "WS-KEY": ACCOUNT}]})
    assert len(r["MQOUT"]) == 1 and ACCOUNT in r["MQOUT"][0]
    assert r["MQOUT"][0] != play("COACCT01", {"MQIN": [{"WS-FUNC": "INQA", "WS-KEY": "99999"}]})["MQOUT"][0]


@needs_cobc
def test_each_mq_request_has_its_own_time_and_the_run_stops_after_501():
    two = play("COPAUA0C", path("COPAUA0C", "two approved requests"))
    assert len(two["MQOUT"]) == 2 and two["TDQUEUE"] == [] and len(set(two["PAUTDTL1"])) == len(two["PAUTDTL1"]) == 4  # two are in the sample data
    many = play("COPAUA0C", path("COPAUA0C", "more requests than it takes in one run"))
    assert len(many["MQOUT"]) == 501  # line 339 asks "more than 500?" only after a request is done


@needs_cobc
def test_ims_purge_deletes_expired_authorisations():
    r = play("CBPAUP0C", {})
    assert r["rc"] == 0 and "# DETAILS REC DELETED :+0000000001" in r["stdout"] and len(r["PAUTDTL1"]) == 1
    # IMS deletes only what the call just before it read. The last read here found nothing, so IMS answers DJ.
    r = play("CBPAUP0C", path("CBPAUP0C", "everything has expired"))
    assert r["PAUTDTL1"] == [] and r["rc"] == 16 and "AUTH SUMMARY DELETE FAILED :DJ" in r["stdout"]


@needs_cobc
def test_no_commarea_goes_back_to_the_sign_on_screen():
    assert "XCTL COSGN00C" in play("COBIL00C", {"SCREEN": [step("START")]})["events"]


@needs_cobc
def test_runs_repeat():
    a, b = (play("COCRDLIC", {"SCREEN": [OPEN, step("PF8")]}) for _ in range(2))
    assert (a["SCREENOUT"], a["events"], a["lines_hit"]) == (b["SCREENOUT"], b["events"], b["lines_hit"])


@needs_cobc
def test_the_loop_covers_a_screen_program_without_a_model(tmp_path, monkeypatch):
    from engine import analyze, db, loop
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    monkeypatch.setattr(analyze, "out_path", lambda mid: tmp_path / "a.json")
    monkeypatch.setattr(analyze, "call_json", lambda *a, **k: {})
    monkeypatch.setattr(loop, "generate", lambda *a, **k: pytest.fail("no arm is left to ask a model about"))
    job = loop.run(loop.new_job("COSGN00C"), quiet=True)
    assert (job["line_pct"], job["arm_pct"], job["stop_reason"]) == (100.0, 100.0, "all_arms_covered")
