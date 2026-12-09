"""Run accepted tests through a Python translation and diff against GnuCOBOL's golden outputs."""
import importlib

from runner.codec import decode, fmt
from runner.copybook import layout
from runner.paths import INPUT_KEYS, sample_records

MASKED = {"TRAN-ORIG-TS", "TRAN-PROC-TS"}
TRANSLATIONS = {"correct": "translations.cbact04c", "bug": "translations.cbact04c_bug"}
NOTE = "Evidence within the tested inputs, not a guarantee of equivalence."


def _rows(key, records):
    L = layout(key)
    out = []
    for r in records:
        v = decode(L, r)
        out.append({f.name: fmt(f, v[f.name]) for f in L
                    if not f.name.startswith("FILLER") and f.name not in MASKED})
    return out


def compare(test_id: str, golden: dict, actual: dict) -> list[dict]:
    diffs = []
    for key in ("TRANSACT", "ACCTFILE"):
        exp, got = _rows(key, golden[key]), _rows(key, actual[key])
        for i in range(max(len(exp), len(got))):
            e, g = (exp[i] if i < len(exp) else None), (got[i] if i < len(got) else None)
            if e is None or g is None:
                diffs.append({"test_id": test_id, "file": key, "record": i, "field": "(record)",
                              "expected": "present" if e else "missing", "actual": "present" if g else "missing"})
                continue
            for name in e:
                if e[name] != g.get(name):
                    diffs.append({"test_id": test_id, "file": key, "record": i, "field": name,
                                  "expected": e[name], "actual": g.get(name)})
    return diffs


def check(translation: str, cases: list[dict], mod=None) -> dict:
    """cases: [{"test_id", "files": {key: [records]} (missing = sample), "golden": {"TRANSACT", "ACCTFILE", "rc"}}]"""
    mod = mod or importlib.import_module(TRANSLATIONS[translation])
    diffs, passed = [], 0
    for c in cases:
        files = {k: c["files"].get(k) or sample_records(k) for k in INPUT_KEYS}
        actual = mod.run(files)
        d = compare(c["test_id"], c["golden"], actual)
        if actual["rc"] != c["golden"].get("rc", 0):
            d.append({"test_id": c["test_id"], "file": "-", "record": None, "field": "return code",
                      "expected": str(c["golden"].get("rc")), "actual": str(actual["rc"])})
        diffs += d
        passed += not d
    return {"translation": translation, "tests_run": len(cases), "tests_passed": passed,
            "diffs": diffs, "note": NOTE}
