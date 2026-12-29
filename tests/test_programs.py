"""Every CardDemo program: spec read from its source, and a real GnuCOBOL run with coverage."""
import shutil

import pytest

from engine.loop import raw_outputs
from runner import genrun, programs
from runner.paths import MISSING
from runner.run import run_test

needs_cobc = pytest.mark.skipif(shutil.which("cobc") is None, reason="GnuCOBOL not installed")


def test_catalog_classifies_all_44_programs():
    cat = {c["id"]: c for c in programs.catalog()}
    assert len(cat) == 44
    by = {s: sorted(m for m, c in cat.items() if c["status"] == s) for s in ("ready", "subroutine", "unsupported")}
    assert by["ready"] == sorted(programs.BATCH) and by["subroutine"] == ["CBSTM03B"] and by["unsupported"] == []
    assert len(by["ready"]) == 43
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
def test_every_program_runs_on_its_sample_data(mid):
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


MATCHED = ["CBACT02C", "CBACT03C", "CBCUS01C", "CBTRN01C", "CBTRN02C", "CSUTLDTC", "CBEXPORT", "CBACT01C", "CBIMPORT", "CBTRN03C", "COBSWAIT", "CBSTM03A"]


def _golden(mid, files=None):
    r = genrun.run(mid, files)
    return {**{k: r[k] for k in r["output_keys"]}, "stdout": r["sysout"], "rc": r["rc"]}


@needs_cobc
@pytest.mark.parametrize("mid", MATCHED)
def test_translation_matches_gnucobol_and_the_planted_bug_is_caught(mid):
    from runner.parity import check
    case = [{"test_id": "S", "files": {}, "golden": _golden(mid)}]
    assert check("correct", case, mod=mid)["tests_passed"] == 1
    if mid not in ("CBTRN02C", "CSUTLDTC", "CBACT01C", "CBIMPORT", "CBTRN03C", "COBSWAIT", "CBSTM03A"):  # their bugs need an edge input (tests below)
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


DATES = ["2024-02-29YYYY-MM-DD", "1900-02-29YYYY-MM-DD", "2000-02-29YYYY-MM-DD", "2023-13-01YYYY-MM-DD",
         "20X3-01-01YYYY-MM-DD", "2023-01-01QQQQ-MM-DD", "2023-04-31YYYY-MM-DD", "1582-10-14YYYY-MM-DD",
         "2024366   YYYYDDD   ", "2023366   YYYYDDD   ", "240229    YYMMDD    ", "2024-02   YYYY-MM-DD",
         "          YYYY-MM-DD", "2024-02-29          ", "2024/02/29YYYY-MM-DD", "99-12-31  YY-MM-DD  "]


@needs_cobc
def test_csutldtc_translation_matches_on_edge_dates_and_the_leap_bug_is_caught():
    from runner.parity import check
    case = [{"test_id": "D", "files": {"CALLS": DATES}, "golden": _golden("CSUTLDTC", {"CALLS": DATES})}]
    assert check("correct", case, mod="CSUTLDTC")["tests_passed"] == 1, check("correct", case, mod="CSUTLDTC")["diffs"][:3]
    assert check("bug", case, mod="CSUTLDTC")["tests_passed"] == 0
    missing = [{"test_id": "M", "files": {"CALLS": MISSING}, "golden": _golden("CSUTLDTC", {"CALLS": MISSING})}]
    assert check("correct", missing, mod="CSUTLDTC")["tests_passed"] == 1


@needs_cobc
def test_cbact01c_keeps_the_leftover_debit_and_the_tidied_copy_is_caught():
    from runner.parity import check
    from runner.programs import sample_records
    r = sample_records("CBACT01C", "ACCTFILE")
    accts = [r[0][:90] + "00000000123D" + r[0][102:], r[1][:12] + "00000001940}" + r[1][24:90] + "00000000500{" + r[1][102:], r[2]]
    case = [{"test_id": "D", "files": {"ACCTFILE": accts}, "golden": _golden("CBACT01C", {"ACCTFILE": accts})}]
    assert case[0]["golden"]["OUTFILE"][0][90:97] == "\0" * 7  # nothing moved: the record area's first contents
    assert check("correct", case, mod="CBACT01C")["tests_passed"] == 1
    assert check("bug", case, mod="CBACT01C")["tests_passed"] == 0


@needs_cobc
def test_variable_length_records_are_split_on_their_length_headers():
    out = _golden("CBACT01C", {})["VBRCFILE"]
    assert [len(x) for x in out[:4]] == [12, 39, 12, 39]


@needs_cobc
def test_cbimport_logs_unknown_record_types_and_the_silent_copy_is_caught():
    from runner.parity import check
    from runner.programs import sample_records
    r = sample_records("CBIMPORT", "EXPFILE")
    bad = "Z" + r[1][1:27] + (12345678).to_bytes(4, "big").decode("latin-1") + r[1][31:]
    exp = r[:3] + [bad] + r[60:62] + r[110:112] + r[400:402] + r[460:462]
    case = [{"test_id": "U", "files": {"EXPFILE": exp}, "golden": _golden("CBIMPORT", {"EXPFILE": exp})}]
    assert case[0]["golden"]["ERROUT"][0][16:].startswith("+0000     |Z|2345678|Unknown record type")  # hundredths vary
    assert check("correct", case, mod="CBIMPORT")["tests_passed"] == 1
    assert check("bug", case, mod="CBIMPORT")["tests_passed"] == 0


@needs_cobc
def test_cbtrn03c_report_quirks_and_the_exclusive_end_date_is_caught():
    from runner.parity import check
    from runner.programs import sample_records
    t = sample_records("CBTRN03C", "TRANFILE")
    on_end = t[1][:304] + "2022-07-18-23.59.59.000000" + t[1][330:]
    after = t[2][:304] + "2023-01-05-00.00.00.000000" + t[2][330:]
    files = {"TRANFILE": [t[0], on_end, t[3], after, t[4]], "DATEPARM": ["2022-01-01 2022-07-18"]}
    case = [{"test_id": "R", "files": files, "golden": _golden("CBTRN03C", files)}]
    rep = case[0]["golden"]["TRANREPT"]
    assert not any(r.startswith(("Page Total", "Grand Total")) for r in rep)  # the out-of-range one ended it
    assert check("correct", case, mod="CBTRN03C")["tests_passed"] == 1
    assert check("bug", case, mod="CBTRN03C")["tests_passed"] == 0
    assert cbtrn03c_edited("-", -919) == "-        919.00" and cbtrn03c_edited("+", 0) == " " * 15


def cbtrn03c_edited(sign, v):
    from decimal import Decimal
    from translations.cbtrn03c import edited
    return edited(Decimal(v), sign)


@needs_cobc
def test_cobswait_ignores_a_non_numeric_wait_and_the_validating_copy_is_caught():
    from runner.parity import check
    files = {"SYSIN": ["ABC     "]}
    case = [{"test_id": "W", "files": files, "golden": _golden("COBSWAIT", files)}]
    assert case[0]["golden"]["rc"] == 0
    assert check("correct", case, mod="COBSWAIT")["tests_passed"] == 1
    assert check("bug", case, mod="COBSWAIT")["tests_passed"] == 0


@needs_cobc
def test_cbstm03a_table_overflow_is_kept_and_the_unbounded_copy_is_caught():
    from runner.parity import check
    from runner.programs import sample_records
    t, xs = sample_records("CBSTM03A", "TRNXFILE"), sorted(sample_records("CBSTM03A", "XREFFILE"))[:2]
    first = next(r for r in t if r[:16] == xs[0][:16])
    trnx = [first[:16] + f"{i:016d}" + first[32:] for i in range(12)] + [r for r in t if r[:16] == xs[1][:16]]
    files = {"TRNXFILE": trnx, "XREFFILE": xs}
    case = [{"test_id": "O", "files": files, "golden": _golden("CBSTM03A", files)}]
    assert xs[1][:16] in "".join(case[0]["golden"]["STMTFILE"][:30])  # the 11th slot shows the next card
    assert check("correct", case, mod="CBSTM03A")["tests_passed"] == 1
    assert check("bug", case, mod="CBSTM03A")["tests_passed"] == 0


def test_dependencies_find_calls_transfers_and_copybooks():
    src = ("       IDENTIFICATION DIVISION.\n       PROGRAM-ID. COX01C.\n       WORKING-STORAGE SECTION.\n"
           "       COPY COCOM01Y.\n           EXEC SQL INCLUDE DCLX END-EXEC.\n       PROCEDURE DIVISION.\n"
           "           CALL 'CEE3ABD'\n           MOVE 'COMEN01C' TO CDEMO-TO-PROGRAM\n"
           "           MOVE 'HELLO' TO WS-X\n      *    CALL 'NOTME'\n")
    d = programs.dependencies(src, {"COMEN01C", "COX01C", "CBACT01C"}, "COX01C")
    assert d == {"calls": ["CEE3ABD"], "transfers": ["COMEN01C"], "copies": ["COCOM01Y", "DCLX"]}
    real = programs.dependencies(programs.source_path("CBSTM03A").read_text(encoding="latin-1"), set(), "CBSTM03A")
    assert "CBSTM03B" in real["calls"] and "COSTM01" in real["copies"]


def test_cbimport_matches_on_bytes_that_are_not_what_the_field_expects():
    """Packed fields holding text, and a binary debit with cents: both were wrong in the translation until random
    records were tried. GnuCOBOL decides."""
    import random
    r, recs = random.Random(11), []
    fills = [lambda n: " " * n, lambda n: "".join(r.choice("ABKMXZ 0159-.") for _ in range(n)),
             lambda n: "".join(chr(r.randrange(256)) for _ in range(n))]
    for fill in fills:
        for kind in "CAXTDZ":
            recs.append(kind + fill(26) + "\0\0\0" + chr(len(recs) + 1) + fill(469))
    debit = recs[1][:27] + "\0\0\0\x63" + recs[1][31:120] + (12550).to_bytes(8, "big").decode("latin-1") + recs[1][128:]
    files = {"EXPFILE": recs + [debit]}
    got = run_test(files, module="CBIMPORT")
    assert got["ACCTOUT"][-1][90:102] == "00000001255{"
    from runner.parity import check
    case = {"test_id": "T", "files": files, "golden": {**raw_outputs(got, "CBIMPORT"), "rc": got["rc"]}}
    assert check("correct", [case], mod="CBIMPORT")["diffs"] == []


def test_called_programs_are_found_with_either_quote():
    line = lambda s: " " * 11 + s
    text = "\n".join([line("CALL 'RATEA' USING X"), line('CALL "RATEB" USING X')])
    assert programs.dependencies(text, set())["calls"] == ["RATEA", "RATEB"]
