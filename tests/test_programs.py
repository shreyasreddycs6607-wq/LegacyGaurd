"""Every CardDemo batch program: spec read from its source, and a real GnuCOBOL run with coverage."""
import shutil

import pytest

from runner import genrun, programs
from runner.paths import MISSING

needs_cobc = pytest.mark.skipif(shutil.which("cobc") is None, reason="GnuCOBOL not installed")


def test_catalog_classifies_all_44_programs():
    cat = {c["id"]: c for c in programs.catalog()}
    assert len(cat) == 44
    by = {s: sorted(m for m, c in cat.items() if c["status"] == s) for s in ("ready", "subroutine", "unsupported")}
    assert by["ready"] == sorted(programs.BATCH) and by["subroutine"] == ["CBSTM03B"] and len(by["unsupported"]) == 30
    assert "DB2" in cat["COBTUPDT"]["reason"] and "MQ" in cat["CODATE01"]["reason"]


def test_classify_names_every_runtime_a_program_needs():
    status, reason = programs.classify("EXEC CICS RETURN END-EXEC. EXEC SQL SELECT 1 END-EXEC.")
    assert status == "unsupported" and "CICS" in reason and "DB2" in reason
    assert programs.classify("DISPLAY 'HI'.") == ("batch", "")


def test_patches_keep_line_numbers():
    for mid in programs.PATCHES:
        orig = programs.source_path(mid).read_text(encoding="latin-1").split("\n")
        patched = programs.patched_source(mid).split("\n")
        assert len(orig) == len(patched)
        assert all(a == b for n, (a, b) in enumerate(zip(orig, patched), 1)
                   if n not in {ln for ln, _ in programs.PATCHES[mid][0]})


def test_spec_reads_files_keys_and_layouts_from_the_source():
    p = programs.spec("CBTRN02C")
    assert p.inputs == ["DALYTRAN", "XREFFILE", "ACCTFILE", "TCATBALF"]
    assert p.outputs == ["TRANFILE", "DALYREJS", "ACCTFILE", "TCATBALF"]
    tc = p.file("TCATBALF")
    assert (tc.org, tc.modes, tc.reclen, tc.copybook, tc.key_span) == ("INDEXED", {"I-O"}, 50, "CVTRA01Y", (0, 17))
    assert programs.spec("CBEXPORT").file("EXPFILE").key_span == (27, 4)  # the patched key, at its real offset
    assert programs.spec("CBSTM03A").file("TRNXFILE").copybook == "COSTM01"  # declared in the callee CBSTM03B
    assert programs.spec("CSUTLDTC").inputs == ["CALLS"] and programs.spec("CSUTLDTC").outputs == ["RESULTS"]


def test_derived_and_default_samples():
    trnx = programs.sample_records("CBSTM03A", "TRNXFILE")[0]
    daily = programs.sample_records("CBTRN02C", "DALYTRAN")[0]
    assert trnx[:16] == daily[262:278] and trnx[16:32] == daily[:16] and len(trnx) == 350
    assert programs.sample_records("CBTRN03C", "DATEPARM")[0].startswith("2022-01-01 2022-12-31")
    assert len(programs.sample_records("CBIMPORT", "EXPFILE")) == 500


def test_ix_program_has_a_key_field_at_its_offset():
    src = genrun._ix_program("LDTEST", "load", 50, (25, 11), [(0, 16, True)])
    assert "05 FILLER PIC X(25).\n   05 K0 PIC X(11).\n   05 FILLER PIC X(14)." in src
    assert "ALTERNATE RECORD KEY IS K1 WITH DUPLICATES" in src


@needs_cobc
@pytest.mark.parametrize("mid", [m for m in programs.BATCH if m != "CBACT04C"])
def test_every_batch_program_runs_on_its_sample_data(mid):
    r = genrun.run(mid)
    assert r["rc"] in (0, 4), r["stdout"][-500:]  # CBTRN02C ends with 4 when it rejects transactions
    assert r["lines_hit"] and set(r["lines_hit"]) <= set(r["executable"])


@needs_cobc
def test_cbtrn02c_posts_rejects_and_updates_balances():
    r = genrun.run("CBTRN02C")
    assert r["rc"] == 4 and len(r["TRANFILE"]) == 262 and len(r["DALYREJS"]) == 38
    assert len(r["ACCTFILE"]) == 50 and len(r["TCATBALF"]) > 0  # I-O files are unloaded after the run


@needs_cobc
def test_csutldtc_validates_dates_through_the_ceedays_stub():
    calls = ["2024-02-29YYYY-MM-DD", "2023-02-29YYYY-MM-DD", "2023-13-01YYYY-MM-DD", "20X3-01-01YYYY-MM-DD",
             "2023-01-01QQQQ-MM-DD"]
    r = genrun.run("CSUTLDTC", {"CALLS": calls})
    res = [x[20:35].strip() for x in r["RESULTS"]]
    assert res == ["Date is valid", "Datevalue error", "Invalid month", "Nonnumeric data", "Bad Pic String"]


@needs_cobc
def test_missing_file_makes_its_open_fail():
    r = genrun.run("CBACT02C", {"CARDFILE": MISSING})
    assert r["rc"] != 0 and "ERROR OPENING" in r["stdout"].upper()


@needs_cobc
def test_cbimport_reads_what_cbexport_wrote():
    exp = genrun.run("CBEXPORT")["EXPFILE"]
    r = genrun.run("CBIMPORT", {"EXPFILE": exp})
    assert r["rc"] == 0 and len(r["CUSTOUT"]) == 50 and len(r["TRNXOUT"]) == 300 and not r["ERROUT"]


MATCHED = ["CBACT02C", "CBACT03C", "CBCUS01C", "CBTRN01C", "CBTRN02C"]


def _golden(mid, files=None):
    r = genrun.run(mid, files)
    return {**{k: r[k] for k in r["output_keys"]}, "stdout": r["sysout"], "rc": r["rc"]}


@needs_cobc
@pytest.mark.parametrize("mid", MATCHED)
def test_translation_matches_gnucobol_and_the_planted_bug_is_caught(mid):
    from runner.parity import check
    case = [{"test_id": "S", "files": {}, "golden": _golden(mid)}]
    assert check("correct", case, mod=mid)["tests_passed"] == 1
    if mid != "CBTRN02C":  # its bug needs a transaction exactly at the credit limit (next test)
        assert check("bug", case, mod=mid)["tests_passed"] == 0


@needs_cobc
def test_cbtrn02c_bug_is_caught_by_a_transaction_exactly_at_the_limit():
    from runner.parity import check
    from translations._cobol import get, put
    spec = programs.spec("CBTRN02C")
    AL, DL = spec.layout("ACCTFILE"), spec.layout("DALYTRAN")
    d = programs.sample_records("CBTRN02C", "DALYTRAN")[0]
    x = next(r for r in programs.sample_records("CBTRN02C", "XREFFILE") if r[:16] == d[262:278])
    accts = programs.sample_records("CBTRN02C", "ACCTFILE")
    i = next(n for n, a in enumerate(accts) if a[:11] == x[25:36])
    a = accts[i]
    limit = get(a, AL, "ACCT-CURR-CYC-CREDIT") - get(a, AL, "ACCT-CURR-CYC-DEBIT") + get(d, DL, "DALYTRAN-AMT")
    accts[i] = put(a, AL, "ACCT-CREDIT-LIMIT", limit)
    files = {"DALYTRAN": [d], "ACCTFILE": accts}
    case = [{"test_id": "AT-LIMIT", "files": files, "golden": _golden("CBTRN02C", files)}]
    assert case[0]["golden"]["rc"] == 0  # GnuCOBOL posts it: the limit is inclusive
    assert check("correct", case, mod="CBTRN02C")["tests_passed"] == 1
    assert check("bug", case, mod="CBTRN02C")["tests_passed"] == 0


@needs_cobc
def test_cbtrn02c_translation_matches_on_out_of_order_and_duplicate_transaction_ids():
    from runner.parity import check
    daily = programs.sample_records("CBTRN02C", "DALYTRAN")[:6]
    for files in ({"DALYTRAN": daily[::-1]}, {"DALYTRAN": daily[:3] + [daily[1]]}):
        case = [{"test_id": "T", "files": files, "golden": _golden("CBTRN02C", files)}]
        assert check("correct", case, mod="CBTRN02C")["tests_passed"] == 1, check("correct", case, mod="CBTRN02C")["diffs"][:3]


@needs_cobc
@pytest.mark.parametrize("missing", ["DALYTRAN", "TRANFILE", "XREFFILE", "DALYREJS", "ACCTFILE", "TCATBALF"])
def test_cbtrn02c_translation_matches_when_a_file_is_missing(missing):
    from runner.parity import check
    case = [{"test_id": "F", "files": {missing: MISSING}, "golden": _golden("CBTRN02C", {missing: MISSING})}]
    r = check("correct", case, mod="CBTRN02C")
    assert r["tests_passed"] == 1, r["diffs"][:3]
