"""Repeatable evaluation: shipped sample data vs one-shot Gemini baseline vs the LegacyGuard loop.
Writes eval/results.json and eval/results.md. Failed runs stay in the results.

    python eval.py            # one run per source
    python eval.py --runs 3   # three runs per source (repeat Gemini calls come from the cache)
"""
import argparse
import json
import time
import traceback
from pathlib import Path

from engine import baseline, config, db, loop
from engine.analyze import analyze
from runner import coverage
from runner.parity import check
from runner.run import run_test

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "eval"
ASSUMPTIONS = ["Batch programs only (no CICS or DB2)", "ASCII sample data, not EBCDIC binary",
               "TRAN-ORIG-TS and TRAN-PROC-TS are masked before comparing", "GnuCOBOL is not the mainframe runtime",
               "Pass rate on unmodified code is 100% by construction; coverage and caught bugs are the real measures"]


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


def run_source(source: str, n: int) -> dict:
    since, t0 = last_call_id(), time.perf_counter()
    row = {"source": source, "run": n, "ok": True, "error": None, "wrong_expected": None}
    try:
        if source == "sample_data":
            r = run_test({})
            loop.record_run(None, "sample_data", r)
            s = coverage.summary(set(r["lines_hit"]), set(r["arms_hit"]), set(r["executable"]))
            row.update(line_pct=s["line_pct"], arm_pct=s["arm_pct"])
        elif source == "baseline":
            b = baseline.run()
            row.update(line_pct=b["line_pct"], arm_pct=b["arm_pct"], wrong_expected=b["wrong_pct"],
                       fields_wrong=b["fields_wrong"], fields_guessed=b["fields_guessed"])
        else:
            job = loop.run(quiet=True)
            row.update(line_pct=job["line_pct"], arm_pct=job["arm_pct"], rounds=job["round"],
                       stop_reason=job["stop_reason"], job_id=job["job_id"])
            if job["status"] != "done" or job["stop_reason"] in ("quota", "replay_miss", "error"):
                row.update(ok=job["status"] == "done", error=job.get("error"))
            row["parity"] = parity_for_job(job["job_id"])
    except Exception as e:
        row.update(ok=False, error=f"{type(e).__name__}: {e}", line_pct=None, arm_pct=None)
        traceback.print_exc()
    row.update(gemini_usage(since), seconds=round(time.perf_counter() - t0, 1))
    return row


def parity_for_job(job_id: str) -> dict:
    """Parity on the job's verified tests (stand-in for reviewer acceptance during eval)."""
    cases = []
    for t in db.query("SELECT id, inputs FROM tests WHERE job_id=? AND status='verified'", (job_id,)):
        run = db.query("SELECT outputs, rc FROM runs WHERE test_id=? ORDER BY run_id DESC LIMIT 1", (t["id"],))[0]
        raw = json.loads(run["outputs"])["_raw"]
        from engine.generate import encode_inputs
        cases.append({"test_id": t["id"], "files": encode_inputs(json.loads(t["inputs"])),
                      "golden": {**raw, "rc": run["rc"]}})
    res = {k: check(k, cases) for k in ("correct", "bug")}
    return {"tests": len(cases), "correct_passed": res["correct"]["tests_passed"],
            "bug_caught": res["bug"]["tests_passed"] < res["bug"]["tests_run"],
            "bug_diffs": res["bug"]["diffs"][:5]}


def summarize(rows: list[dict]) -> list[dict]:
    out = []
    for source in ("sample_data", "baseline", "legacyguard"):
        rs = [r for r in rows if r["source"] == source]
        ok = [r for r in rs if r["ok"] and r.get("line_pct") is not None]

        def avg(k):
            vals = [r[k] for r in ok if r.get(k) is not None]
            return round(sum(vals) / len(vals), 1) if vals else None

        out.append({"source": source, "runs": len(rs), "failed_runs": len(rs) - len(ok),
                    "line_pct": avg("line_pct"), "arm_pct": avg("arm_pct"),
                    "wrong_expected": avg("wrong_expected") if source == "baseline" else None,
                    "gemini_calls": sum(r["gemini_calls"] for r in rs), "tokens_in": sum(r["tokens_in"] for r in rs),
                    "tokens_out": sum(r["tokens_out"] for r in rs), "seconds": avg("seconds"),
                    "cost_usd": round(sum(r["cost_usd"] for r in rs), 5)})
    return out


def write(rows: list[dict], runs_per_source: int) -> dict:
    results = {"generated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "runs_per_source": runs_per_source,
               "models": {"analysis": config.ANALYSIS_MODEL, "generation": config.GENERATION_MODEL},
               "rows": summarize(rows), "runs": rows, "assumptions": ASSUMPTIONS}
    OUT.mkdir(exist_ok=True)
    (OUT / "results.json").write_text(json.dumps(results, indent=2, default=str))
    md = [f"# LegacyGuard evaluation ({results['generated_at']})", "",
          f"Runs per source: {runs_per_source}. Models: {config.ANALYSIS_MODEL} (analysis), "
          f"{config.GENERATION_MODEL} (generation, baseline).", "",
          "| Source | Runs | Failed | Line % | Arm % | Wrong expected % | Gemini calls | Tokens in/out | Seconds | Cost USD |",
          "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in results["rows"]:
        md.append(f"| {r['source']} | {r['runs']} | {r['failed_runs']} | {r['line_pct']} | {r['arm_pct']} | "
                  f"{'-' if r['wrong_expected'] is None else r['wrong_expected']} | {r['gemini_calls']} | "
                  f"{r['tokens_in']}/{r['tokens_out']} | {r['seconds']} | {r['cost_usd']} |")
    md += ["", "## Every run", "", "| Source | Run | OK | Line % | Arm % | Error |", "| --- | --- | --- | --- | --- | --- |"]
    md += [f"| {r['source']} | {r['run']} | {r['ok']} | {r.get('line_pct')} | {r.get('arm_pct')} | {r['error'] or ''} |"
           for r in rows]
    md += ["", "## Assumptions and limits", ""] + [f"- {a}" for a in ASSUMPTIONS]
    (OUT / "results.md").write_text("\n".join(md) + "\n")
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=1)
    a = ap.parse_args()
    print(f"Evaluation: {a.runs} run(s) per source" + (" (quota-saving mode)" if a.runs == 1 else ""))
    analyze()
    rows = []
    for source in ("sample_data", "baseline", "legacyguard"):
        for n in range(1, a.runs + 1):
            print(f"-> {source} run {n}", flush=True)
            rows.append(run_source(source, n))
    res = write(rows, a.runs)
    print((OUT / "results.md").read_text())
    return res


if __name__ == "__main__":
    main()
