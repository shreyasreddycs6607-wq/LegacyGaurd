"""Run accepted tests through a Python translation and diff against GnuCOBOL outputs."""
import importlib

from runner.codec import decode, fmt
from runner.copybook import layout
from runner.paths import INPUT_KEYS, MISSING, sample_records

# Fields that vary between runs even with pinned COB_CURRENT_DATE.
# GnuCOBOL's FUNCTION CURRENT-DATE reads wall-clock time regardless of
# COB_CURRENT_DATE, so TRAN-ORIG-TS and TRAN-PROC-TS differ across runs.
MASKED = {"TRAN-ORIG-TS", "TRAN-PROC-TS", "DALYTRAN-ORIG-TS", "DALYTRAN-PROC-TS"}

NOTE = "Evidence within the tested inputs. Inputs outside them were not checked."

# Translation modules per program.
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
    "CBTRN03C": {
        "correct": "translations.cbtrn03c",
        "bug":     "translations.cbtrn03c_bug",
    },
    "CBACT01C": {
        "correct": "translations.cbact01c",
        "bug":     "translations.cbact01c_bug",
    },
}


def translations_for(module: str) -> dict:
    """Return the translation key->module-path dict for a module."""
    return TRANSLATIONS.get(module, {})


def _output_keys_for(module: str) -> list[str]:
    """Which output file keys to compare for a given module."""
    output_map = {
        "CBACT04C": ["TRANSACT", "ACCTFILE"],
        "CBACT02C": [],   # output is stdout only
        "CBACT03C": [],
        "CBCUS01C": [],
        "CBTRN01C": [],   # output is stdout only
        "CBTRN02C": ["DALYREJS"],
        "CBTRN03C": ["TRANREPT"],
        "CBACT01C": ["OUTFILE"],
    }
    return output_map.get(module, [])


def _rows(key, records, module="CBACT04C"):
    """Decode records to field dicts, masking non-deterministic fields."""
    # For modules whose outputs don't have copybooks (plain text), return as-is
    plain_keys = {"DALYREJS", "TRANREPT", "OUTFILE", "CARDFILE_OUT"}
    if key in plain_keys:
        return [{"line": r} for r in records]

    from runner.paths import FILES
    try:
        if key in FILES:
            L = layout(key)
        else:
            return [{"line": r} for r in records]
    except Exception:
        return [{"line": r} for r in records]

    out = []
    for r in records:
        v = decode(L, r)
        out.append({f.name: fmt(f, v[f.name]) for f in L
                    if not f.name.startswith("FILLER") and f.name not in MASKED})
    return out


def compare(test_id: str, golden: dict, actual: dict, module: str = "CBACT04C") -> list[dict]:
    diffs = []
    keys = _output_keys_for(module)

    # For programs with no file output, compare stdout
    if not keys:
        g_out = (golden.get("stdout") or "").strip()
        a_out = (actual.get("stdout") or "").strip()
        if g_out != a_out:
            g_lines = g_out.splitlines()
            a_lines = a_out.splitlines()
            for i in range(max(len(g_lines), len(a_lines))):
                gl = g_lines[i] if i < len(g_lines) else "<missing>"
                al = a_lines[i] if i < len(a_lines) else "<missing>"
                if gl != al:
                    diffs.append({"test_id": test_id, "file": "stdout", "record": i,
                                  "field": "line", "expected": gl, "actual": al})
                    break
        return diffs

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


def check(translation: str, cases: list[dict], mod: str = "CBACT04C", pymod=None) -> dict:
    """Run cases through a Python translation and return parity results."""
    # Support legacy callers that pass mod=None or omit it entirely
    if mod is None:
        mod = "CBACT04C"

    # pymod: an already-loaded translation module (suggest_fix passes a patched copy in memory)
    module_path = TRANSLATIONS.get(mod, {}).get(translation)
    if module_path is None and pymod is None:
        return {
            "translation": translation,
            "tests_run": 0,
            "tests_passed": 0,
            "diffs": [],
            "note": NOTE,
            "error": f"No translation for {mod}/{translation}",
        }

    pymod = pymod or importlib.import_module(module_path)
    diffs, passed = [], 0
    for c in cases:
        # For CBACT04C (original behaviour), fill in missing input keys from sample data
        if mod == "CBACT04C":
            files = {k: c.get("files", {}).get(k) or sample_records(k) for k in INPUT_KEYS}
            if c.get("files", {}).get("TRANSACT") == MISSING:
                files["TRANSACT"] = MISSING
        else:
            files = c.get("files", {})
        actual = pymod.run(files)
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
    }
