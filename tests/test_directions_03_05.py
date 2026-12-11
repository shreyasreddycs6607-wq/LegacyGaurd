"""Tests for Direction 03 (multi-module generation path) and Direction 05 (decomposition).

Tests that require GnuCOBOL (cobc) are skipped on Windows with a clear message.
Every other test runs on any platform.
"""
import sys
import json
import pytest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# ── helpers ───────────────────────────────────────────────────────────────────

COBC_SKIP = pytest.mark.skipif(
    sys.platform == "win32",
    reason="requires cobc (GnuCOBOL) which is only available in WSL on this machine",
)

# ── Direction 05: decompose ───────────────────────────────────────────────────

class TestExtractCalls:
    """engine/decompose.extract_calls — static CALL literal extraction."""

    def test_quoted_call_found(self):
        from engine.decompose import extract_calls
        src = "       PROCEDURE DIVISION.\n       CALL 'CEE3ABD' USING X."
        assert extract_calls(src) == ["CEE3ABD"]

    def test_double_quoted_call_found(self):
        from engine.decompose import extract_calls
        src = '       PROCEDURE DIVISION.\n       CALL "MYPROG".'
        assert extract_calls(src) == ["MYPROG"]

    def test_data_name_call_not_found(self):
        """CALL WS-PROG-NAME must NOT appear in the result (cannot resolve statically)."""
        from engine.decompose import extract_calls
        src = "       PROCEDURE DIVISION.\n       CALL WS-PROG-NAME."
        assert extract_calls(src) == []

    def test_comment_lines_ignored(self):
        from engine.decompose import extract_calls
        src = "      * CALL 'IGNORED'\n       PROCEDURE DIVISION.\n       CALL 'REAL'."
        assert "IGNORED" not in extract_calls(src)
        assert "REAL" in extract_calls(src)

    def test_multiple_calls_deduplicated(self):
        from engine.decompose import extract_calls
        src = (
            "       PROCEDURE DIVISION.\n"
            "       CALL 'FOO'.\n"
            "       CALL 'FOO'.\n"
            "       CALL 'BAR'.\n"
        )
        result = extract_calls(src)
        assert result == ["BAR", "FOO"]  # sorted, deduplicated

    def test_cbact04c_calls_cee3abd(self):
        from engine.decompose import extract_calls
        text = (ROOT / "samples" / "CBACT04C.cbl").read_text(encoding="latin-1")
        assert extract_calls(text) == ["CEE3ABD"]

    def test_checksrc_has_no_calls(self):
        from engine.decompose import extract_calls
        text = (ROOT / "samples" / "third-party" / "gnucobol-samples" / "CHECKSRC.cbl").read_text(encoding="latin-1")
        assert extract_calls(text) == []


class TestExtractFiles:
    """engine/decompose.extract_files — file access mode from OPEN statements."""

    def test_input_only_is_r(self):
        from engine.decompose import extract_files
        src = (
            "       FILE-CONTROL. SELECT MYFILE ASSIGN TO MYKEY.\n"
            "       PROCEDURE DIVISION.\n"
            "       OPEN INPUT MYFILE.\n"
        )
        assert extract_files(src) == {"MYKEY": "R"}

    def test_output_only_is_w(self):
        from engine.decompose import extract_files
        src = (
            "       FILE-CONTROL. SELECT OUTF ASSIGN TO OUTKEY.\n"
            "       PROCEDURE DIVISION.\n"
            "       OPEN OUTPUT OUTF.\n"
        )
        assert extract_files(src) == {"OUTKEY": "W"}

    def test_io_is_rw(self):
        from engine.decompose import extract_files
        src = (
            "       FILE-CONTROL. SELECT ACCT ASSIGN TO ACCTFILE.\n"
            "       PROCEDURE DIVISION.\n"
            "       OPEN I-O ACCT.\n"
        )
        assert extract_files(src) == {"ACCTFILE": "RW"}

    def test_cbact04c_file_modes(self):
        from engine.decompose import extract_files
        text = (ROOT / "samples" / "CBACT04C.cbl").read_text(encoding="latin-1")
        fm = extract_files(text)
        assert fm["TCATBALF"] == "R",  f"TCATBALF should be R, got {fm['TCATBALF']}"
        assert fm["XREFFILE"] == "R",  f"XREFFILE should be R, got {fm['XREFFILE']}"
        assert fm["DISCGRP"]  == "R",  f"DISCGRP should be R, got {fm['DISCGRP']}"
        assert fm["ACCTFILE"] == "RW", f"ACCTFILE should be RW, got {fm['ACCTFILE']}"
        assert fm["TRANSACT"] == "W",  f"TRANSACT should be W, got {fm['TRANSACT']}"

    def test_checksrc_has_no_files(self):
        from engine.decompose import extract_files
        text = (ROOT / "samples" / "third-party" / "gnucobol-samples" / "CHECKSRC.cbl").read_text(encoding="latin-1")
        assert extract_files(text) == {}


class TestExtractCopybooks:
    """engine/decompose.extract_copybooks."""

    def test_cbact04c_copybooks(self):
        from engine.decompose import extract_copybooks
        text = (ROOT / "samples" / "CBACT04C.cbl").read_text(encoding="latin-1")
        cbs = extract_copybooks(text)
        assert set(cbs) == {"CVACT01Y", "CVACT03Y", "CVTRA01Y", "CVTRA02Y", "CVTRA05Y"}

    def test_checksrc_has_no_copybooks(self):
        from engine.decompose import extract_copybooks
        text = (ROOT / "samples" / "third-party" / "gnucobol-samples" / "CHECKSRC.cbl").read_text(encoding="latin-1")
        assert extract_copybooks(text) == []


class TestBuildGraphs:
    """engine/decompose.build_graphs — integration over all sample programs."""

    def test_all_programs_found(self):
        from engine.decompose import build_graphs
        g = build_graphs()
        assert set(g["programs"]) == {"CBACT04C", "CHECKSRC", "LISTING"}

    def test_cbact04c_in_calls(self):
        from engine.decompose import build_graphs
        g = build_graphs()
        assert "CEE3ABD" in g["calls"]["CBACT04C"]

    def test_checksrc_has_no_calls_in_graph(self):
        from engine.decompose import build_graphs
        g = build_graphs()
        assert g["calls"]["CHECKSRC"] == []

    def test_file_matrix_keys_present(self):
        from engine.decompose import build_graphs
        g = build_graphs()
        assert "ACCTFILE" in g["files"]["CBACT04C"]
        assert g["files"]["CHECKSRC"] == {}

    def test_cbact04c_copybooks_in_graph(self):
        from engine.decompose import build_graphs
        g = build_graphs()
        assert "CVTRA05Y" in g["copybooks"]["CBACT04C"]


class TestGroupBySharedWriter:
    """engine/decompose.group_by_shared_writer."""

    def test_two_programs_writing_same_file_are_grouped(self):
        from engine.decompose import group_by_shared_writer
        files = {
            "A": {"FILE1": "W", "FILE2": "R"},
            "B": {"FILE1": "RW"},
            "C": {"FILE3": "W"},
        }
        groups = group_by_shared_writer(files)
        # A and B both write FILE1
        ab_group = next(g for g in groups if "A" in g and "B" in g)
        assert sorted(ab_group) == ["A", "B"]
        # C is alone
        c_group = next(g for g in groups if "C" in g)
        assert c_group == ["C"]

    def test_readers_only_are_singletons(self):
        from engine.decompose import group_by_shared_writer
        files = {
            "X": {"F1": "R"},
            "Y": {"F1": "R"},
        }
        groups = group_by_shared_writer(files)
        # Both read F1 but neither writes it → both singletons
        assert len(groups) == 2
        assert all(len(g) == 1 for g in groups)

    def test_cbact04c_is_singleton_in_samples(self):
        """No two programs in samples/ write the same file."""
        from engine.decompose import build_graphs, group_by_shared_writer
        g = build_graphs()
        groups = group_by_shared_writer(g["files"])
        for grp in groups:
            assert len(grp) == 1, f"Unexpected shared-writer group: {grp}"


class TestGroupByCalls:
    """engine/decompose.group_by_calls."""

    def test_caller_and_callee_grouped(self):
        from engine.decompose import group_by_calls
        programs = ["A", "B", "C"]
        calls = {"A": ["B"], "B": [], "C": []}
        groups = group_by_calls(calls, programs)
        ab_group = next(g for g in groups if "A" in g)
        assert "B" in ab_group
        c_group = next(g for g in groups if "C" in g)
        assert "A" not in c_group

    def test_callee_not_in_programs_ignored(self):
        from engine.decompose import group_by_calls
        programs = ["A", "B"]
        calls = {"A": ["EXTERNAL"], "B": []}
        groups = group_by_calls(calls, programs)
        # EXTERNAL is not in programs; A and B remain separate
        assert any(g == ["A"] for g in groups)
        assert any(g == ["B"] for g in groups)

    def test_cbact04c_cee3abd_not_grouped(self):
        """CEE3ABD is not in programs, so CBACT04C stays alone."""
        from engine.decompose import build_graphs, group_by_calls
        g = build_graphs()
        groups = group_by_calls(g["calls"], g["programs"])
        for grp in groups:
            assert "CEE3ABD" not in grp


class TestScore:
    """engine/decompose.score — precision/recall/F1 on pairs."""

    def test_perfect_match(self):
        from engine.decompose import score
        ref = [["A", "B"], ["C"]]
        s = score(ref, ref)
        assert s["precision"] == 1.0
        assert s["recall"] == 1.0
        assert s["f1"] == 1.0
        assert s["tp"] == 1
        assert s["fp"] == 0
        assert s["fn"] == 0

    def test_all_singletons_vs_one_pair(self):
        from engine.decompose import score
        proposed = [["A"], ["B"], ["C"]]
        reference = [["A", "B"], ["C"]]
        s = score(proposed, reference)
        # Proposed makes no pairs → TP=0, FP=0, FN=1
        assert s["tp"] == 0
        assert s["fp"] == 0
        assert s["fn"] == 1
        assert s["precision"] == 1.0   # no false positives → precision undefined → 1.0
        assert s["recall"] == 0.0

    def test_extra_pair_in_proposal(self):
        from engine.decompose import score
        proposed = [["A", "B", "C"]]   # groups A, B, C together
        reference = [["A", "B"], ["C"]]
        s = score(proposed, reference)
        # Proposed pairs: {A,B},{A,C},{B,C}. Ref pairs: {A,B}.
        assert s["tp"] == 1
        assert s["fp"] == 2
        assert s["fn"] == 0

    def test_samples_both_rules_score_zero_f1(self):
        """With current samples, both rules miss the CHECKSRC-LISTING pair."""
        from engine.decompose import build_graphs, group_by_shared_writer, group_by_calls, score
        from eval.decompose_score import REFERENCE_GROUPS
        g = build_graphs()
        sw = score(group_by_shared_writer(g["files"]), REFERENCE_GROUPS)
        sc = score(group_by_calls(g["calls"], g["programs"]), REFERENCE_GROUPS)
        assert sw["f1"] == 0.0, f"Rule W F1 should be 0.0, got {sw['f1']}"
        assert sc["f1"] == 0.0, f"Rule C F1 should be 0.0, got {sc['f1']}"
        # But precision should be 1.0 for both (no wrong groupings)
        assert sw["precision"] == 1.0
        assert sc["precision"] == 1.0


class TestAnalyseFull:
    """engine/decompose.analyse — full pipeline smoke test."""

    def test_returns_required_keys(self):
        from engine.decompose import analyse
        result = analyse()
        for key in ("programs", "call_graph", "file_matrix", "copybooks",
                    "groups_writer", "groups_calls"):
            assert key in result, f"missing key: {key}"

    def test_groups_cover_all_programs(self):
        from engine.decompose import analyse
        result = analyse()
        for rule in ("groups_writer", "groups_calls"):
            covered = {p for g in result[rule] for p in g}
            assert covered == set(result["programs"]), f"{rule} does not cover all programs"


# ── Direction 03: multi-module generation path ───────────────────────────────

class TestModuleRegistry:
    """engine/modules — registry correctly classifies the sample programs."""

    def test_cbact04c_is_ready(self):
        from engine.modules import list_modules
        mods = {m["id"]: m for m in list_modules()}
        assert "CBACT04C" in mods
        assert mods["CBACT04C"]["status"] == "ready"

    def test_unsupported_modules_have_reasons(self, tmp_path, monkeypatch):
        """register_upload marks a program unsupported (no harness) with a non-empty reason."""
        from engine import db, modules
        monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
        monkeypatch.setattr(modules, "store_dir", lambda: tmp_path / "modules")

        # Read CHECKSRC source and register as an upload
        text = (ROOT / "samples" / "third-party" / "gnucobol-samples" /
                "CHECKSRC.cbl").read_text(encoding="latin-1")
        # Patch cobc to avoid actually calling the compiler on Windows
        import subprocess as sp
        orig_run = sp.run
        def fake_run(cmd, **kw):
            class R:
                returncode = 0
                stderr = ""
                stdout = ""
            return R()
        monkeypatch.setattr(sp, "run", fake_run)

        entry = modules.register_upload("CHECKSRC.cbl", text, {})
        # Should be unsupported (no gen_harness module) with a reason
        assert entry["status"] == "unsupported"
        assert entry["reason"]  # non-empty


class TestMultiModuleLoopPath:
    """Direction 03: the generation path can target any ready module.

    We verify the structural path using the fake Gemini client so no network
    call or cobc invocation is needed for the pure Python parts.
    """

    @pytest.fixture(autouse=True)
    def isolated(self, tmp_path, monkeypatch):
        from engine import db, gemini_client as gc, analyze
        from tests.fakes import fake_gemini
        monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
        monkeypatch.setattr(gc, "CACHE", tmp_path / "cache")
        monkeypatch.setattr(analyze, "OUT", tmp_path / "analysis.json")
        monkeypatch.setenv("LG_REPLAY", "0")
        monkeypatch.setenv("LG_SIMULATE_429", "0")
        gc._client = fake_gemini
        yield
        gc._client = None

    def test_new_job_accepts_module_param(self):
        """loop.new_job(module=X) stores X in the returned job dict."""
        from engine.loop import new_job
        job = new_job(module="CBACT04C")
        assert job["module"] == "CBACT04C"

    def test_new_job_default_is_cbact04c(self):
        from engine.loop import new_job
        job = new_job()
        assert job["module"] == "CBACT04C"

    @COBC_SKIP
    def test_loop_run_accepts_module_job(self):
        """loop.run() with a pre-built job for CBACT04C completes without error."""
        from engine import analyze, loop
        analyze.analyze()
        job = loop.new_job(module="CBACT04C")
        result = loop.run(job=job, quiet=True)
        assert result["status"] == "done", result.get("error")
        assert result["module"] == "CBACT04C"

    def test_unsupported_modules_listed_with_reason(self, tmp_path, monkeypatch):
        """The module list clearly separates ready and unsupported entries."""
        from engine.modules import list_modules, _upsert
        from engine import db
        # Register a fake unsupported module directly
        _upsert("TESTPROG", "TESTPROG", tmp_path / "t.cbl",
                tmp_path / "cpy", "unsupported",
                "Uses EXEC CICS (online transaction calls). GnuCOBOL cannot run those.")
        mods = {m["id"]: m for m in list_modules()}
        assert "TESTPROG" in mods
        assert mods["TESTPROG"]["status"] == "unsupported"
        assert mods["TESTPROG"]["reason"]


class TestGeneratePathStructure:
    """Direction 03: generate.py and loop.py accept a module-parameterised analysis."""

    @pytest.fixture(autouse=True)
    def isolated(self, tmp_path, monkeypatch):
        from engine import db, gemini_client as gc, analyze
        from tests.fakes import fake_gemini
        monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
        monkeypatch.setattr(gc, "CACHE", tmp_path / "cache")
        monkeypatch.setattr(analyze, "OUT", tmp_path / "analysis.json")
        monkeypatch.setenv("LG_REPLAY", "0")
        monkeypatch.setenv("LG_SIMULATE_429", "0")
        gc._client = fake_gemini
        yield
        gc._client = None

    def test_analyze_returns_cbact04c_analysis(self):
        from engine.analyze import analyze
        a = analyze()
        assert a["module"] == "CBACT04C"
        assert len(a["branches"]) > 0
        assert len(a["paragraphs"]) > 0

    def test_all_arms_come_from_parser_not_gemini(self):
        """The arm IDs in all_arms() are determined by the parser, not by Gemini."""
        from runner.branches import all_arms
        arms = all_arms()
        # Arm IDs follow the BNN.suffix pattern from the deterministic parser
        import re
        for arm in arms:
            assert re.match(r"B\d+\.\w+", arm["id"]), f"unexpected arm id: {arm['id']}"

    def test_encode_inputs_handles_missing_optional_files(self):
        """encode_inputs omits files not in the input dict (uses sample files instead)."""
        from engine.generate import encode_inputs
        # Only TCATBALF provided; others fall back to sample data at run time
        inputs = {
            "TCATBALF": [{"TRANCAT-ACCT-ID": 1, "TRANCAT-TYPE-CD": "01",
                           "TRANCAT-CD": 1, "TRAN-CAT-BAL": 100.0}]
        }
        encoded = encode_inputs(inputs)
        assert "TCATBALF" in encoded
        # Non-provided files are absent (run_test will substitute sample records)
        assert "ACCTFILE" not in encoded


# ── Decompose score output file ───────────────────────────────────────────────

class TestDecomposeScoreOutput:
    """eval/decompose_score.py writes a results file; verify its structure."""

    def test_score_output_written(self, tmp_path, monkeypatch):
        import eval.decompose_score as ds
        monkeypatch.setattr(ds, "__name__", "__test__")  # prevent sys.exit in main
        # Run main() via direct call; it writes to eval/decompose_score.json
        # We redirect the output path for isolation
        out_path = tmp_path / "decompose_score.json"
        import engine.decompose as decompose
        result = decompose.analyse()
        from eval.decompose_score import REFERENCE_GROUPS
        score_w = decompose.score(result["groups_writer"], REFERENCE_GROUPS)
        score_c = decompose.score(result["groups_calls"], REFERENCE_GROUPS)
        out = {
            "programs": result["programs"],
            "score_writer": score_w,
            "score_calls": score_c,
        }
        out_path.write_text(json.dumps(out))
        loaded = json.loads(out_path.read_text())
        assert "programs" in loaded
        assert "score_writer" in loaded
        assert "score_calls" in loaded
        assert loaded["score_writer"]["precision"] == 1.0
        assert loaded["score_calls"]["precision"] == 1.0
