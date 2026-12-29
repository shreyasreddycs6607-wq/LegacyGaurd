"""Run accepted tests through a translation and diff against GnuCOBOL outputs."""
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from runner.codec import decode, fmt
from runner.copybook import layout
from runner.paths import INPUT_KEYS, IO_FAULT, sample_records

# Fields that vary between runs even with pinned COB_CURRENT_DATE.
# GnuCOBOL's FUNCTION CURRENT-DATE reads wall-clock time regardless of
# COB_CURRENT_DATE, so TRAN-ORIG-TS and TRAN-PROC-TS differ across runs.
# Fields that hold the wall clock (fractions of a second vary run to run): never compared.
MASKED = {"TRAN-ORIG-TS", "TRAN-PROC-TS", "DALYTRAN-ORIG-TS", "DALYTRAN-PROC-TS", "EXPORT-TIMESTAMP", "EXPORT-DATE",
          "EXPORT-TIME", "ERR-TIMESTAMP"}

NOTE = "Evidence within the tested inputs. Inputs outside them were not checked."


def check_code(mid: str, code: str, cases: list[dict], timeout: float = 30) -> dict:
    """Evaluate staged code in a fresh process, with an allowlisted environment and bounded runtime."""
    from runner.staged import validate
    failed = {"tests_run": len(cases), "tests_passed": 0, "diffs": [], "note": NOTE}
    try:
        validate(code)
        env = {k: v for k, v in os.environ.items() if k.upper() in {"SYSTEMROOT", "WINDIR", "TEMP", "TMP"}}
        with tempfile.TemporaryDirectory(prefix="lg-candidate-") as work:
            proc = subprocess.run([sys.executable, "-I", str(Path(__file__).with_name("staged.py"))],
                                  input=json.dumps({"module": mid, "code": code, "cases": cases}),
                                  text=True, encoding="utf-8", capture_output=True, cwd=work, env=env,
                                  timeout=min(timeout, 30))
        result = json.loads(proc.stdout) if proc.returncode == 0 else {"problem": "Translation worker failed."}
        return {**failed, **result}
    except subprocess.TimeoutExpired:
        return {**failed, "timed_out": True, "problem": "Translation exceeded its execution timeout."}
    except (ValueError, SyntaxError, OSError) as e:
        return {**failed, "problem": f"{type(e).__name__}: {e}"[:500]}

# Translation modules per program: each one matches GnuCOBOL on the program's sample data (tests/test_programs.py).
# 'correct' and 'bug' are the standard keys; additional bugs can be bug2, bug3...
TRANSLATIONS = {
    "CBACT04C": {
        "correct": "translations.cbact04c",
        "bug":     "translations.cbact04c_bug",
    },
    "CBACT02C": {
        "correct": "translations.cbact02c",
        "bug":     "translations.cbact02c_bug",
    },
    "CBACT03C": {
        "correct": "translations.cbact03c",
        "bug":     "translations.cbact03c_bug",
    },
    "CBCUS01C": {
        "correct": "translations.cbcus01c",
        "bug":     "translations.cbcus01c_bug",
    },
    "CBTRN01C": {
        "correct": "translations.cbtrn01c",
        "bug":     "translations.cbtrn01c_bug",
    },
    "CBTRN02C": {
        "correct": "translations.cbtrn02c",
        "bug":     "translations.cbtrn02c_bug",
    },
    "CBACT01C": {
        "correct": "translations.cbact01c",
        "bug":     "translations.cbact01c_bug",
    },
    "CBIMPORT": {
        "correct": "translations.cbimport",
        "bug":     "translations.cbimport_bug",
    },
    "CBTRN03C": {
        "correct": "translations.cbtrn03c",
        "bug":     "translations.cbtrn03c_bug",
    },
    "COBSWAIT": {
        "correct": "translations.cobswait",
        "bug":     "translations.cobswait_bug",
    },
    "CBSTM03A": {
        "correct": "translations.cbstm03a",
        "bug":     "translations.cbstm03a_bug",
    },
    "CBEXPORT": {
        "correct": "translations.cbexport",
        "bug":     "translations.cbexport_bug",
    },
    "CSUTLDTC": {
        "correct": "translations.csutldtc",
        "bug":     "translations.csutldtc_bug",
    },
}
# The online, DB2, IMS and MQ programs. runner/cobol2py.py wrote these translations by rule, and they send their commands
# to the same stand-in the original runs on (runner/region.py): parity checks the program, not the stand-in.
ONLINE = """
    CBPAUP0C COACCT01 COACTUPC COACTVWC COADM01C COBIL00C COBTUPDT COCRDLIC COCRDSLC COCRDUPC CODATE01
    COMEN01C COPAUA0C COPAUS0C COPAUS1C COPAUS2C CORPT00C COSGN00C COTRN00C COTRN01C COTRN02C COTRTLIC
    COTRTUPC COUSR00C COUSR01C COUSR02C COUSR03C DBUNLDGS PAUDBLOD PAUDBUNL
""".split()
TRANSLATIONS |= {m: {"correct": f"translations.{m.lower()}", "bug": f"translations.{m.lower()}_bug"} for m in ONLINE}


def translations_for(module: str) -> dict:
    """Return the translation key->module-path dict for a module."""
    return TRANSLATIONS.get(module, {})


def _output_keys_for(module: str) -> list[str]:
    """What to compare: every output file the program writes, and what it DISPLAYs."""
    if module == "CBACT04C":
        return ["TRANSACT", "ACCTFILE"]
    from runner import programs
    return programs.spec(module).outputs + ["stdout"]


def _layout(key, module):
    if module == "CBACT04C":
        return layout(key)
    from runner import programs
    return programs.spec(module).layout(key)


def _rows(key, records, module="CBACT04C"):
    """Decode records to field dicts, masking timestamps the program takes from the clock."""
    L = _layout(key, module)
    out = []
    for r in records:
        try:
            v = decode(L, r)
        except ValueError:  # not numeric where the layout says it should be: compare the bytes
            out.append({"record": r.rstrip()})
            continue
        out.append({f.name: fmt(f, v[f.name]).rstrip() for f in L
                    if not f.name.startswith("FILLER") and f.name not in MASKED})
    return out


def _stdout_diff(test_id, golden, actual):
    # DISPLAY pads a record with spaces; trailing spaces carry no meaning in a listing
    g = [l.rstrip() for l in (golden.get("stdout") or "").strip().splitlines()]
    a = [l.rstrip() for l in (actual.get("stdout") or "").strip().splitlines()]
    for i in range(max(len(g), len(a))):
        gl = g[i] if i < len(g) else "<missing>"
        al = a[i] if i < len(a) else "<missing>"
        if gl != al:
            return [{"test_id": test_id, "file": "stdout", "record": i, "field": "line", "expected": gl, "actual": al}]
    return []


def compare(test_id: str, golden: dict, actual: dict, module: str = "CBACT04C") -> list[dict]:
    diffs = []
    keys = _output_keys_for(module)
    if "stdout" in keys:
        diffs += _stdout_diff(test_id, golden, actual)
        keys = [k for k in keys if k != "stdout"]
    for key in keys:
        exp = _rows(key, golden.get(key, []), module)
        got = _rows(key, actual.get(key, []), module)
        for i in range(max(len(exp), len(got))):
            e = exp[i] if i < len(exp) else None
            g = got[i] if i < len(got) else None
            if e is None or g is None:
                diffs.append({"test_id": test_id, "file": key, "record": i, "field": "(record)",
                              "expected": "present" if e else "missing",
                              "actual": "present" if g else "missing"})
                continue
            for name in e:
                if e[name] != g.get(name):
                    diffs.append({"test_id": test_id, "file": key, "record": i, "field": name,
                                  "expected": e[name], "actual": g.get(name)})
    return diffs


def full_inputs(mod: str, given: dict) -> dict:
    """Exactly the files GnuCOBOL saw: those the test gives, and sample data for the others."""
    if mod == "CBACT04C":
        files = {k: given.get(k) or sample_records(k) for k in INPUT_KEYS}
    else:
        from runner import programs
        files = {k: given[k] if k in given else programs.sample_records(mod, k) for k in programs.spec(mod).inputs}
    return files | {k: v for k, v in given.items() if k not in files}


def comparable(cases: list[dict]) -> list[dict]:
    """Cases a translation can be compared on. It works on records and has no file operation to fail, so a test
    of the original's I/O error handling says nothing about it."""
    return [c for c in cases if not c.get("files", {}).get(IO_FAULT)]


def crash(test_id: str, e: Exception) -> dict:
    return {"test_id": test_id, "file": "-", "record": None, "field": "(crash)", "expected": "runs",
            "actual": f"{type(e).__name__}: {e}"[:200]}


def check(translation: str, cases: list[dict], mod: str = "CBACT04C", pymod=None) -> dict:
    """Run cases through a translation and return parity results."""
    # Support legacy callers that pass mod=None or omit it entirely
    if mod is None:
        mod = "CBACT04C"

    # pymod: an already-loaded translation module (suggest_fix passes a patched copy in memory)
    # "java:bug": the same check on a translation in another language
    lang, _, translation = translation.rpartition(":")
    if lang:
        from runner import languages
        if mod == languages.MODULE and lang in languages.LANGS and translation in ("correct", "bug"):
            pymod = languages.Program(lang, translation)
    module_path = None if lang else TRANSLATIONS.get(mod, {}).get(translation)
    if module_path is None and pymod is None:
        return {
            "translation": translation,
            "tests_run": 0,
            "tests_passed": 0,
            "diffs": [],
            "note": NOTE,
            "error": f"No translation for {mod}/{translation}",
        }

    if pymod is None and module_path == f"translations.uploaded.{mod.lower()}":
        from runner import isolated, upload_translation  # made from someone's upload: never imported here
        pymod = isolated.Translation(mod, upload_translation.source(mod))
    pymod = pymod or importlib.import_module(module_path)
    diffs, passed = [], 0
    together = pymod.run_all([full_inputs(mod, c.get("files", {})) for c in cases]) if hasattr(pymod, "run_all") else None
    for i, c in enumerate(cases):
        try:
            actual = together[i] if together else pymod.run(full_inputs(mod, c.get("files", {})))
            if isinstance(actual, Exception):
                raise actual
        except Exception as e:  # the program did not crash here, so this is a difference like any other
            diffs.append(crash(c["test_id"], e))
            continue
        d = compare(c["test_id"], c["golden"], actual, module=mod)
        if actual.get("rc", 0) != c["golden"].get("rc", 0):
            d.append({
                "test_id": c["test_id"], "file": "-", "record": None,
                "field": "return code",
                "expected": str(c["golden"].get("rc")),
                "actual": str(actual.get("rc", 0)),
            })
        diffs += d
        passed += not d
    return {
        "translation": translation,
        "tests_run": len(cases),
        "tests_passed": passed,
        "diffs": diffs,
        "note": NOTE,
        **({"language": lang} if lang else {}),
    }
