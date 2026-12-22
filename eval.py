"""Repeatable evaluation across all supported modules: sample data vs one-shot baseline vs LegacyGuard loop.
Writes eval/results.json and eval/results.md. Failed runs stay in the results.

    python eval.py            # one run per source for every supported module
    python eval.py --runs 3   # three runs per source (repeat Gemini calls come from the cache)
    python eval.py --replay   # force replay mode (cache/ only)
"""
import argparse
import json
import time
import traceback
from pathlib import Path

from engine import baseline, config, db, gemini_client, loop
from engine.analyze import analyze
from engine.baseline import compat_call
from engine.generate import encode_inputs
from runner import coverage, parity
from runner import paths as runner_paths
from runner.run import run_test

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "eval"
SOURCES = ("sample_data", "baseline", "legacyguard")
ASSUMPTIONS = [
    "Batch programs only (no CICS or DB2)",
    "ASCII sample data, not EBCDIC binary",
    "Non-deterministic timestamp/counter fields are masked before comparing",
    "GnuCOBOL is not the mainframe runtime",
    "Pass rate on unmodified code is 100% by construction; coverage and caught bugs are the real measures",
]


def gemini_usage(since_id: int) -> dict:
    r = db.query("SELECT COUNT(*) AS calls, SUM(cache_hit) AS cached, COALESCE(SUM(tokens_in),0) AS tin,"
                 " COALESCE(SUM(tokens_out),0) AS tout, model FROM gemini_calls WHERE id > ? AND"
                 " (error IS NULL OR error='fallback_after_retries') GROUP BY model", (since_id,))
    out = {"gemini_calls": 0, "cached_calls": 0, "tokens_in": 0, "tokens_out": 0, "cost_usd": 0.0}
    for row in r:
        pin, pout = config.PRICES.get(row["model"], (0, 0))
        out["gemini_calls"] += row["calls"]
        out["cached_calls"] += row["cached"] or 0
        out["tokens_in"] += row["tin"]
        out["tokens_out"] += row["tout"]
        out["cost_usd"] += row["tin"] / 1e6 * pin + row["tout"] / 1e6 * pout
    out["cost_usd"] = round(out["cost_usd"], 5)
    return out


def last_call_id() -> int:
    return db.query("SELECT COALESCE(MAX(id),0) AS n FROM gemini_calls")[0]["n"]


def discover_modules(requested: list[str] | None = None) -> tuple[list[str], list[dict]]:
    """Return (supported_module_ids, unsupported_entries)."""
    supported: list[str] = []
    unsupported: list[dict] = []

    lister = getattr(runner_paths, "list_modules", None)
    if callable(lister):
        for entry in lister():
            if isinstance(entry, dict):
                mid = entry.get("module") or entry.get("id") or entry.get("name")
                status = (entry.get("status") or "ready").lower()
                if not mid:
                    continue
                if status in ("ready", "supported"):
                    supported.append(mid)
                else:
                    unsupported.append({"module": mid, "status": status, "reason": entry.get("reason", "")})
            elif isinstance(entry, str):
                supported.append(entry)
    elif hasattr(runner_paths, "SUPPORTED_MODULES"):
        supported = list(getattr(runner_paths, "SUPPORTED_MODULES"))
    else:
        if runner_paths.SOURCE.exists():
            supported.append("CBACT04C")
        tr = getattr(parity, "TRANSLATIONS", {})
        if isinstance(tr, dict):
            for k, v in tr.items():
                if isinstance(v, dict) and k not in supported and (runner_paths.SAMPLES / f"{k}.cbl").exists():
                    supported.append(k)

    if requested:
        req = [m.upper() for m in requested]
        unknown = [m for m in req if m not in supported]
        if unknown:
            raise ValueError(f"Requested module(s) not supported: {', '.join(unknown)}")
        supported = [m for m in supported if m in req]

    return supported, unsupported


def module_translations(module: str) -> tuple[str | None, list[str]]:
    """Return (correct_translation_key, [bug_translation_keys]) for a module."""
    getter = getattr(parity, "translations_for", None)
    if callable(getter):
        tr = getter(module)
        if isinstance(tr, dict):
            correct = "correct" if "correct" in tr else None
            bugs = sorted(k for k in tr if k.startswith("bug"))
            return correct, bugs
    tr = getattr(parity, "TRANSLATIONS", {})
    if isinstance(tr.get(module), dict):
        sub = tr[module]
        correct = "correct" if "correct" in sub else None
        bugs = sorted(k for k in sub if k.startswith("bug"))
        return correct, bugs
    if module == "CBACT04C" and isinstance(tr, dict):
        correct = "correct" if "correct" in tr else None
        bugs = sorted(k for k in tr if k.startswith("bug"))
        return correct, bugs
    return None, []


def parity_for_job(job_id: str, module: str = "CBACT04C") -> dict:
    """Parity on every job test that ran on GnuCOBOL: the stand-in for "Accept all that ran" in Review.
    Expected outputs always come from GnuCOBOL, so a test that missed its named arm is still valid evidence."""
    cases = []
    for t in db.query("SELECT id, inputs FROM tests WHERE job_id=?", (job_id,)):
        run_rows = db.query("SELECT outputs, rc FROM runs WHERE test_id=? ORDER BY run_id DESC LIMIT 1", (t["id"],))
        if not run_rows:
            continue
        raw = json.loads(run_rows[0]["outputs"]).get("_raw")
        if raw is None:
            continue
        files = compat_call(encode_inputs, json.loads(t["inputs"]), module=module)
        cases.append({"test_id": t["id"], "files": files, "golden": {**raw, "rc": run_rows[0]["rc"]}})

    cases = parity.comparable(cases)
    correct_key, bug_keys = module_translations(module)
    correct_passed = None
    if correct_key:
        c_res = compat_call(parity.check, correct_key, cases, module=module)
        correct_passed = c_res["tests_passed"]

    bugs_caught = 0
    bug_diffs: list[dict] = []
    for bk in bug_keys:
        b_res = compat_call(parity.check, bk, cases, module=module)
        if b_res["tests_passed"] < b_res["tests_run"]:
            bugs_caught += 1
        for d in b_res.get("diffs", []):
            if len(bug_diffs) < 5:
                bug_diffs.append({**d, "variant": bk})

    return {
        "tests": len(cases),
        "correct_passed": correct_passed,
        "bugs_caught": bugs_caught,
        "bugs_total": len(bug_keys),
        "bug_caught": bugs_caught > 0,
        "bug_diffs": bug_diffs,
    }


def run_source(source: str, n: int, module: str = "CBACT04C") -> dict:
    since, t0 = last_call_id(), time.perf_counter()
    row = {"module": module, "source": source, "run": n, "ok": True, "error": None, "wrong_expected": None}
    try:
        if source == "sample_data":
            r = compat_call(run_test, {}, module=module)
            compat_call(loop.record_run, None, "sample_data", r, module=module)
            s = compat_call(coverage.summary, set(r["lines_hit"]), set(r["arms_hit"]),
                            set(r["executable"]), module=module)
            row.update(line_pct=s["line_pct"], arm_pct=s["arm_pct"])
        elif source == "baseline":
            b = compat_call(baseline.run, module=module)
            row.update(line_pct=b["line_pct"], arm_pct=b["arm_pct"], wrong_expected=b["wrong_pct"],
                       fields_wrong=b["fields_wrong"], fields_guessed=b["fields_guessed"])
        else:
            job = compat_call(loop.new_job, module=module)
            job = compat_call(loop.run, job=job, quiet=True, module=module)
            row.update(line_pct=job["line_pct"], arm_pct=job["arm_pct"], rounds=job["round"],
                       stop_reason=job["stop_reason"], job_id=job["job_id"])
            if job["status"] != "done" or job["stop_reason"] in ("quota", "replay_miss", "error"):
                row.update(ok=False, error=job.get("error") or job["stop_reason"])
            if job.get("job_id"):
                row["parity"] = parity_for_job(job["job_id"], module=module)
    except Exception as e:
        row.update(ok=False, error=f"{type(e).__name__}: {e}", line_pct=None, arm_pct=None)
        traceback.print_exc()
    row.update(gemini_usage(since), seconds=round(time.perf_counter() - t0, 1))
    return row


def _avg(vals: list[float]) -> float | None:
    return round(sum(vals) / len(vals), 1) if vals else None


def _bugs_stats(rs: list[dict]) -> tuple[int | None, int | None]:
    parities = [r["parity"] for r in rs if r.get("parity") and r["parity"].get("bugs_total") is not None]
    if not parities:
        return None, None
    best = max(parities, key=lambda p: p.get("bugs_caught", 0))
    return best.get("bugs_caught"), best.get("bugs_total")


def _summarize_group(rs: list[dict], source: str, module: str | None = None) -> dict:
    ok = [r for r in rs if r["ok"] and r.get("line_pct") is not None]
    caught, total = _bugs_stats(rs)
    entry = {
        "source": source,
        "runs": len(rs),
        "failed_runs": len(rs) - len(ok),
        "line_pct": _avg([r["line_pct"] for r in ok]),
        "arm_pct": _avg([r["arm_pct"] for r in ok if r.get("arm_pct") is not None]),
        "wrong_expected": _avg([r["wrong_expected"] for r in ok if r.get("wrong_expected") is not None])
        if source == "baseline" else None,
        "bugs_caught": caught,
        "bugs_total": total,
        "gemini_calls": sum(r.get("gemini_calls", 0) for r in rs),
        "tokens_in": sum(r.get("tokens_in", 0) for r in rs),
        "tokens_out": sum(r.get("tokens_out", 0) for r in rs),
        "seconds": _avg([r["seconds"] for r in rs if r.get("seconds") is not None]),
        "cost_usd": round(sum(r.get("cost_usd", 0.0) for r in rs), 5),
    }
    if module is not None:
        entry = {"module": module, **entry}
    return entry


def summarize(rows: list[dict]) -> list[dict]:
    return [_summarize_group([r for r in rows if r["source"] == source], source) for source in SOURCES]


def summarize_modules(rows: list[dict], modules: list[str],
                      analysis_usage: dict[str, dict] | None = None) -> tuple[list[dict], list[dict]]:
    analysis_usage = analysis_usage or {}
    module_rows: list[dict] = []
    modules_summary: list[dict] = []
    for mod in modules:
        mod_rs = [r for r in rows if r.get("module", "CBACT04C") == mod]
        per_src = [_summarize_group([r for r in mod_rs if r["source"] == src], src, module=mod) for src in SOURCES]
        module_rows.extend(per_src)
        au = analysis_usage.get(mod, {"gemini_calls": 0, "tokens_in": 0, "tokens_out": 0, "cost_usd": 0.0})
        caught, total = _bugs_stats(mod_rs)
        modules_summary.append({
            "module": mod,
            "rows": per_src,
            "bugs_caught": caught,
            "bugs_total": total,
            "analysis_usage": au,
            "gemini_calls": au.get("gemini_calls", 0) + sum(r.get("gemini_calls", 0) for r in mod_rs),
            "tokens_in": au.get("tokens_in", 0) + sum(r.get("tokens_in", 0) for r in mod_rs),
            "tokens_out": au.get("tokens_out", 0) + sum(r.get("tokens_out", 0) for r in mod_rs),
            "seconds": round(sum(r.get("seconds", 0.0) for r in mod_rs), 1),
            "cost_usd": round(au.get("cost_usd", 0.0) + sum(r.get("cost_usd", 0.0) for r in mod_rs), 5),
        })
    return module_rows, modules_summary


def write(rows: list[dict], runs_per_source: int, modules: list[str] | None = None,
          unsupported: list[dict] | None = None, analysis_usage: dict[str, dict] | None = None) -> dict:
    modules = modules or sorted({r.get("module", "CBACT04C") for r in rows}) or ["CBACT04C"]
    unsupported = unsupported or []
    module_rows, modules_summary = summarize_modules(rows, modules, analysis_usage)
    results = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "runs_per_source": runs_per_source,
        "models": {"analysis": config.ANALYSIS_MODEL, "generation": config.GENERATION_MODEL},
        "rows": summarize(rows),
        "module_rows": module_rows,
        "modules": modules_summary,
        "unsupported": unsupported,
        "runs": rows,
        "assumptions": ASSUMPTIONS,
    }
    OUT.mkdir(exist_ok=True)
    (OUT / "results.json").write_text(json.dumps(results, indent=2, default=str))

    def fmt_bugs(r: dict) -> str:
        if r.get("bugs_total") is None:
            return "-"
        return f"{r.get('bugs_caught', 0)}/{r['bugs_total']}"

    md = [
        f"# LegacyGuard evaluation ({results['generated_at']})",
        "",
        f"Modules: {', '.join(modules)}. Runs per source: {runs_per_source}. Models: "
        f"{config.ANALYSIS_MODEL} (analysis), {config.GENERATION_MODEL} (generation, baseline).",
        "",
        "## Summary across all modules",
        "",
        "| Source | Runs | Failed | Line % | Arm % | Wrong expected % | Bugs caught | Gemini calls | Tokens in/out | Seconds | Cost USD |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in results["rows"]:
        md.append(f"| {r['source']} | {r['runs']} | {r['failed_runs']} | {r['line_pct']} | {r['arm_pct']} | "
                  f"{'-' if r['wrong_expected'] is None else r['wrong_expected']} | {fmt_bugs(r)} | "
                  f"{r['gemini_calls']} | {r['tokens_in']}/{r['tokens_out']} | {r['seconds']} | {r['cost_usd']} |")

    md += [
        "",
        "## Results by module",
        "",
        "| Module | Source | Runs | Failed | Line % | Arm % | Wrong expected % | Bugs caught | Gemini calls | Tokens in/out | Seconds | Cost USD |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in module_rows:
        md.append(f"| {r['module']} | {r['source']} | {r['runs']} | {r['failed_runs']} | {r['line_pct']} | {r['arm_pct']} | "
                  f"{'-' if r['wrong_expected'] is None else r['wrong_expected']} | {fmt_bugs(r)} | "
                  f"{r['gemini_calls']} | {r['tokens_in']}/{r['tokens_out']} | {r['seconds']} | {r['cost_usd']} |")

    md += [
        "",
        "## Cost and time per module",
        "",
        "Totals for each module, all sources and runs, plus its analysis calls.",
        "",
        "| Module | Gemini calls | Tokens in/out | Seconds | Cost USD |",
        "| --- | --- | --- | --- | --- |",
    ]
    for m in modules_summary:
        md.append(f"| {m['module']} | {m['gemini_calls']} | {m['tokens_in']}/{m['tokens_out']} | {m['seconds']} | {m['cost_usd']} |")

    if unsupported:
        md += ["", "## Unsupported modules", "", "| Module | Status | Reason |", "| --- | --- | --- |"]
        for u in unsupported:
            md.append(f"| {u['module']} | {u['status']} | {u.get('reason', '')} |")

    md += [
        "",
        "## Every run",
        "",
        "| Module | Source | Run | OK | Line % | Arm % | Rounds / Stop | Bugs caught | Gemini calls | Tokens in/out | Seconds | Cost USD | Error |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in rows:
        p = r.get("parity") or {}
        bugs = f"{p['bugs_caught']}/{p['bugs_total']}" if p.get("bugs_total") is not None else "-"
        rs = f"{r['rounds']} / {r.get('stop_reason')}" if r.get("rounds") is not None else "-"
        md.append(f"| {r.get('module', 'CBACT04C')} | {r['source']} | {r['run']} | {r['ok']} | "
                  f"{r.get('line_pct')} | {r.get('arm_pct')} | {rs} | {bugs} | "
                  f"{r.get('gemini_calls', 0)} | {r.get('tokens_in', 0)}/{r.get('tokens_out', 0)} | "
                  f"{r.get('seconds')} | {r.get('cost_usd', 0.0)} | {r['error'] or ''} |")

    md += ["", "## Assumptions and limits", ""] + [f"- {a}" for a in ASSUMPTIONS]
    (OUT / "results.md").write_text("\n".join(md) + "\n")
    return results


def evaluate(runs_per_source: int = 1, modules: list[str] | None = None, replay: bool = False) -> dict:
    if replay:
        gemini_client.set_replay(True)
    supported, unsupported = discover_modules(modules)
    rows: list[dict] = []
    analysis_usage: dict[str, dict] = {}
    for mod in supported:
        print(f"=== Module {mod} ===", flush=True)
        since_a = last_call_id()
        try:
            compat_call(analyze, module=mod)
        except Exception as e:
            traceback.print_exc()
            rows.append({
                "module": mod, "source": "analyze", "run": 1, "ok": False,
                "error": f"{type(e).__name__}: {e}", "line_pct": None, "arm_pct": None,
                "wrong_expected": None, **gemini_usage(since_a), "seconds": 0.0,
            })
        analysis_usage[mod] = gemini_usage(since_a)
        for source in SOURCES:
            for n in range(1, runs_per_source + 1):
                print(f"-> {mod} {source} run {n}", flush=True)
                rows.append(run_source(source, n, module=mod))
    return write(rows, runs_per_source, modules=supported, unsupported=unsupported, analysis_usage=analysis_usage)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--modules", nargs="*", help="Optional subset of supported module IDs")
    ap.add_argument("--replay", action="store_true", help="Serve Gemini replies only from cache/")
    a = ap.parse_args()
    print(f"Evaluation: {a.runs} run(s) per source" + (" (quota-saving mode)" if a.runs == 1 else ""))
    evaluate(runs_per_source=a.runs, modules=a.modules, replay=a.replay)
    print((OUT / "results.md").read_text())


if __name__ == "__main__":
    main()
