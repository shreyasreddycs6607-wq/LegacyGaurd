"""Generate -> run on GnuCOBOL -> measure -> send uncovered arms back. Up to MAX_ROUNDS."""
import json
import re
import time
from datetime import datetime, timezone

from engine import config, db
from engine.analyze import load as load_analysis
from engine.gemini_client import GeminiUnavailable, ReplayMiss, provider
from engine.generate import encode_inputs, fault_tests, generate, generate_for_mutants, io_fault_tests
from engine.layout_inputs import layout_tests
from engine.limit_search import limit_pairs
from engine.overflow_search import overflow_tests
from runner import coverage, programs
from runner.branches import all_arms, open_error_arms, program_map
from runner.build import CompileError
from runner.codec import decode, fmt
from runner.copybook import layout
from runner.mutate import catchers, source_of, try_code
from runner.parity import ONLINE, MASKED, comparable, translations_for
from runner.paths import IO_FAULT
from runner.run import run_test

# Timestamps the programs take from the wall clock (fractions of a second vary even with the date pinned).


def output_keys(result: dict, mid: str = "CBACT04C") -> list[str]:
    return ["TRANSACT", "ACCTFILE"] if mid == "CBACT04C" else result.get("output_keys", [])


def decode_outputs(result: dict, mid: str = "CBACT04C") -> dict:
    out = {}
    for key in output_keys(result, mid):
        L = layout(key) if mid == "CBACT04C" else programs.spec(mid).layout(key)
        recs = []
        for raw in result[key]:
            try:
                vals = decode(L, raw)
                row = {f.name: (int(vals[f.name]) if f.kind != "X" and not f.decimals else fmt(f, vals[f.name]))
                       for f in L if not f.name.startswith("FILLER")}
            except ValueError as e:
                row = {"_undecodable": str(e)}
            for m in MASKED:
                if m in row:
                    row[m] = "<masked>"
            recs.append(row)
        out[key] = recs
    return out


def arms_text(s: dict) -> str:
    return "none in this program" if s["arm_pct"] is None else f"{s['arm_pct']}%"


def program_messages(stdout: str, limit: int = 200) -> str:
    """The program's own error lines (e.g. ACCOUNT NOT FOUND), so Gemini learns why a test abended."""
    lines = [ln.strip() for ln in stdout.splitlines()
             if not ln.startswith("libcob") and re.search(r"ERROR|NOT FOUND|ABEND|STATUS", ln)]
    return " / ".join(lines)[:limit]


def raw_outputs(result: dict, mid: str) -> dict:
    """What GnuCOBOL produced, record for record: the expected side of parity."""
    raw = {k: result[k] for k in output_keys(result, mid)}
    if mid != "CBACT04C":  # display-only programs: the program's own output is their result
        raw["stdout"] = result.get("sysout", result.get("stdout", ""))
    return raw


def record_run(test_id: str | None, source: str, result: dict, error: str | None = None,
               mid: str = "CBACT04C") -> dict:
    run_id = db.next_id("runs", "run_id", "R", 4)
    outputs = decode_outputs(result, mid) if result else {}
    if result:
        outputs["_raw"] = raw_outputs(result, mid)
    db.execute("INSERT INTO runs (run_id, test_id, source, rc, duration_ms, outputs, lines_hit, arms_hit,"
               " stdout, error) VALUES (?,?,?,?,?,?,?,?,?,?)",
               (run_id, test_id, source, result.get("rc") if result else None,
                result.get("duration_ms") if result else None, db.dumps(outputs),
                db.dumps(result.get("lines_hit", []) if result else []),
                db.dumps(result.get("arms_hit", []) if result else []),
                (result or {}).get("stdout", ""), error))
    return {"run_id": run_id, "outputs": outputs}


def executable_of(mid: str) -> set[int]:
    """The lines GnuCOBOL can run in a program, as its runs have shown them. Empty before the first run."""
    row = db.query("SELECT lines FROM executable_lines WHERE module=?", (mid,))
    if row:
        return set(json.loads(row[0]["lines"]))
    old = db.query("SELECT snapshot FROM jobs WHERE module=? AND snapshot IS NOT NULL ORDER BY job_id DESC LIMIT 1", (mid,))
    return set(json.loads(old[0]["snapshot"]).get("executable") or []) if old else set()  # a database from before this table


def remember_executable(mid: str, lines) -> None:
    known = executable_of(mid)
    if not set(lines) <= known:
        db.execute("INSERT OR REPLACE INTO executable_lines (module, lines) VALUES (?,?)", (mid, db.dumps(sorted(known | set(lines)))))


def suite_coverage(mid: str) -> dict:
    """What the module's tests reach together: every test that was not rejected, generated or written by hand, each
    by its latest run. The job's own figures leave out tests added after it finished."""
    rows = db.query("SELECT t.id, t.provenance, r.lines_hit, r.arms_hit FROM tests t JOIN runs r ON r.test_id = t.id"
                    " WHERE t.module=? AND t.decision != 'rejected' AND r.run_id ="
                    " (SELECT MAX(run_id) FROM runs WHERE test_id = t.id)", (mid,))
    hit = {n for r in rows for n in json.loads(r["lines_hit"] or "[]")}
    covered = {a for r in rows for a in json.loads(r["arms_hit"] or "[]")}
    executable = executable_of(mid)
    s = coverage.summary(hit, covered, executable, coverage.module_arms(mid))
    return {"tests": len(rows), "by_hand": sum(json.loads(r["provenance"] or "{}").get("source") == "engineer" for r in rows),
            "line_pct": s["line_pct"] if rows else None, "arm_pct": s["arm_pct"] if rows else None,
            "lines_hit": sorted(hit & executable), "executable": sorted(executable), "arms_covered": sorted(covered)}


def execute_test(test_id: str, inputs: dict, target_arm: str, mid: str = "CBACT04C", result: dict | None = None) -> dict:
    """Encode, run on GnuCOBOL (unless it just ran: result), store the run, set Verified/Unverified."""
    result = result or run_test(encode_inputs(inputs, mid), module=mid)
    record_run(test_id, "legacyguard", result, mid=mid)
    remember_executable(mid, result.get("executable", []))
    status = "verified" if target_arm in result["arms_hit"] else "unverified"
    db.execute("UPDATE tests SET status=? WHERE id=?", (status, test_id))
    return result


def priority(arm: dict) -> int:
    # ponytail: main loop and business paragraphs (lines < 233 or 325-520) first; file open/close
    # error arms last, since input data cannot make an OPEN or CLOSE fail.
    return 0 if arm["line"] < 233 or 325 <= arm["line"] <= 520 else 1


def new_job(module: str = "CBACT04C") -> dict:
    job_id = db.next_id("jobs", "job_id", "J", 4)
    db.execute("INSERT INTO jobs (job_id, module, status) VALUES (?,?,?)", (job_id, module, "queued"))
    return {"job_id": job_id, "module": module, "status": "queued", "round": 0,
            "max_rounds": config.MAX_ROUNDS, "line_pct": 0.0, "arm_pct": 0.0, "stop_reason": None,
            "log": [], "rounds": [], "model": config.generation_model()}


def run(job: dict | None = None, quiet: bool = False, translation_code: str | None = None) -> dict:
    job = job or new_job()
    t_start = time.perf_counter()
    first_call = db.query("SELECT COALESCE(MAX(id),0) AS n FROM gemini_calls")[0]["n"]

    def log(msg: str):
        line = f"{datetime.now().strftime('%H:%M:%S')} {msg}"
        job["log"].append(line)
        if not quiet:
            print(line, flush=True)

    def add(t: dict, rnd: int, prov: dict, ran: dict | None = None) -> tuple[str, dict, bool]:
        """Store a test, run it on GnuCOBOL and fold its coverage into the job."""
        test_id = db.next_id("tests", "id", "T", 3)
        provenance = {**prov, "round": rnd, "job_id": job["job_id"],
                      "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        db.execute("INSERT INTO tests (id, module, job_id, round, target_arm, rationale, inputs, status,"
                   " provenance) VALUES (?,?,?,?,?,?,?,?,?)",
                   (test_id, job["module"], job["job_id"], rnd, t["target_arm"], t["rationale"],
                    db.dumps(t["inputs"]), "unverified", db.dumps(provenance)))
        result = execute_test(test_id, t["inputs"], t["target_arm"], mid, ran)
        hit.update(result["lines_hit"])
        executable.update(result["executable"])
        covered.update(result["arms_hit"])
        cases.append(case(test_id, t["inputs"], result))
        return test_id, result, t["target_arm"] in result["arms_hit"]

    def case(test_id: str, inputs: dict, result: dict) -> dict:
        return {"test_id": test_id, "files": encode_inputs(inputs, mid), "golden": {**raw_outputs(result, mid), "rc": result["rc"]}}

    def close(rnd: int, targets: list[str], n_tests: int, verified: int, enc_errors: int = 0) -> dict:
        s = coverage.summary(hit, covered, executable or coverage.executable_lines(), arms)
        job["line_pct"], job["arm_pct"] = s["line_pct"], s["arm_pct"]
        job["lines_hit"], job["executable"], job["arms_covered"] = sorted(hit), sorted(executable), sorted(covered)
        job["rounds"].append({"round": rnd, "targets": targets, "tests": n_tests, "verified": verified,
                              "encode_errors": enc_errors, "line_pct": s["line_pct"], "arm_pct": s["arm_pct"]})
        db.execute("INSERT INTO rounds (job_id, round, targets, tests, verified, encode_errors, line_pct, arm_pct)"
                   " VALUES (?,?,?,?,?,?,?,?)", (job["job_id"], rnd, db.dumps(targets), n_tests, verified,
                                                 enc_errors, s["line_pct"], s["arm_pct"]))
        return s

    def keep_new(cands: list[dict], source: str, name: str, what: str) -> None:
        """Run each candidate once and keep only those that reach a line or arm nothing before reached."""
        kept, never = [], set()
        log(f"{name}: {len(cands)} {what} (written by LegacyGuard, not Gemini); keeping those that reach new code")
        for t in cands:
            fault = t["inputs"].get(IO_FAULT, "")
            if fault.split(" #")[0] in never:
                continue  # there is no 2nd such statement, so no 3rd either
            try:
                r = run_test(encode_inputs(t["inputs"], mid), module=mid)
            except ValueError as e:
                log(f"  skipped: {e}")
                continue
            if fault and not r["fault_fired"]:  # the program never got to that operation
                never.add(fault.split(" #")[0])
                continue
            new_arms = [a for a in r["arms_hit"] if a not in covered]
            if not new_arms and set(r["lines_hit"]) <= hit:
                if not fault:
                    spare.append((t, r))  # no new code, but its values may still expose a mistake (mutation_step)
                continue
            t = {**t, "target_arm": (new_arms or r["arms_hit"] or [""])[0]}
            test_id, result, ok = add(t, 0, {"source": source}, r)
            kept.append(t["target_arm"])
            log(f"  {test_id} -> {t['target_arm']}: {'hit' if ok else 'missed'} (rc {result['rc']})")
        if kept:
            s = close(0, kept, len(kept), len(kept))
            log(f"After the {name if name[1].isupper() or name[1] == '/' else name.lower()}: {len(kept)} tests kept, lines {s['line_pct']}%, arms {arms_text(s)}")

    def mutation_step(ask: bool) -> None:
        """Change the translation one operator at a time and look for tests that notice. First among the records
        already tried above, then (ask) by asking the model for inputs. A test is kept only if it notices a change
        that no earlier test noticed. GnuCOBOL still decides every expected output."""
        found = catchers(mid, comparable(cases), first=True)
        left = {i: m for i, m in found.items() if not m["caught_by"]}
        if not found:  # nothing to change in the translation, so nothing can rank the boundary records: keep them all
            for t, r in spare:
                add({**t, "target_arm": ""}, 0, {"source": "layout"}, r)
            log(f"The translation has nothing to change; kept all {len(spare)} boundary records as tests")
            if spare:
                close(0, [], len(spare), len(spare))
            return
        log(f"Mutation check: {len(found) - len(left)} of {len(found)} single changes to the translation are noticed by the tests so far")

        def keep(cands: list[tuple[dict, dict]], rnd: int, prov: dict) -> list[str]:
            """Add the candidates that notice something new. Returns what the others were, for the next request."""
            named = {f"C{k}": (t, r) for k, (t, r) in enumerate(cands)}
            tried = comparable([case(c, t["inputs"], r) for c, (t, r) in named.items()])
            wrong = set(try_code(mid, source_of(mid), tried)["caught_by"])
            by = catchers(mid, [c for c in tried if c["test_id"] not in wrong], list(left)) if left else {}
            misses = []
            for c, (t, r) in named.items():
                new = [i for i, m in by.items() if i in left and c in m["caught_by"]]
                if c in wrong:
                    why = "The checked translation itself differs from GnuCOBOL on this input."
                    log(f"  Found a difference between the checked translation and GnuCOBOL: {t['rationale']}")
                elif new:
                    m = left[new[0]]
                    more = f" and {len(new) - 1} more" if len(new) > 1 else ""
                    why = f"Notices a change no earlier test noticed: translation line {m['line']}, {m['change']}{more}."
                else:
                    misses.append(f"- {t.get('target_arm') or 'boundary values'}: {t['rationale']}")
                    continue
                test_id, _, _ = add({**t, "target_arm": "", "rationale": f"{t['rationale']} {why}"}, rnd, prov, r)
                db.execute("UPDATE tests SET status='verified' WHERE id=?", (test_id,))  # verified against its own aim
                log(f"  {test_id}: {why}")
                for i in new:
                    del left[i]
            return misses

        if left and spare:
            before = len(cases)
            keep(spare, 0, {"source": "layout"})
            if len(cases) > before:
                close(0, [], len(cases) - before, len(cases) - before)
        history: list[str] = []
        asked: set[int] = set()
        for k in range(config.MUTATION_ROUNDS if ask else 0):
            batch = {i: left[i] for i in sorted(left, key=lambda i: i in asked)[:12]}  # those not asked about first
            if not batch:
                break
            asked |= set(batch)
            rnd = config.MAX_ROUNDS + 1 + k
            log(f"Mutation round {k + 1}: asking {provider('generate')} ({config.generation_model()}) for inputs that expose "
                f"{len(batch)} of {len(left)} unnoticed changes")
            try:
                tests, errors, prov = generate_for_mutants(analysis, batch, history, mid, on_event=log)
            except (GeminiUnavailable, ReplayMiss) as e:  # the branch rounds are done; this step is extra
                log(str(e))
                break
            history += [f"- {e['target_arm']}: {e['problem']}" for e in errors]
            before = len(cases)
            history += keep([(t, run_test(encode_inputs(t["inputs"], mid), module=mid)) for t in tests], rnd, prov)
            close(rnd, [f"M{i}" for i in batch], len(tests), len(cases) - before, len(errors))
        job["mutation"] = {"caught": len(found) - len(left), "mutants": len(found)}
        log(f"Mutation check done: {len(found) - len(left)} of {len(found)} changes noticed")

    job["status"] = "running"
    mid = job["module"]
    cases: list[dict] = []
    spare: list[tuple[dict, dict]] = []
    analysis = load_analysis(mid)
    pmap = program_map(programs.patched_source(mid))
    arms = sorted(all_arms(pmap), key=priority) if mid == "CBACT04C" else all_arms(pmap)
    dead = {a["id"] for a in arms if a.get("dead")}
    covered: set[str] = set()
    hit: set[int] = set()
    executable: set[int] = set()
    history: list[dict] = []
    db.execute("DELETE FROM tests WHERE module=? AND decision='pending'", (job["module"],))
    stop = "round_limit"
    try:
        faults = [t for t in fault_tests(open_error_arms(pmap)) if t["target_arm"] not in covered]
        if faults:
            log(f"Fault injection: {len(faults)} tests with one file missing, for the OPEN-error arms "
                "that no input data can reach (written by LegacyGuard, not Gemini)")
            for t in faults:
                test_id, result, ok = add(t, 0, {"source": "fault-injection"})
                log(f"  {test_id} -> {t['target_arm']}: {'hit' if ok else 'missed'} (rc {result['rc']}, {result['duration_ms']} ms)")
            ok_n = sum(t["target_arm"] in covered for t in faults)
            s = close(0, [t["target_arm"] for t in faults], len(faults), ok_n)
            log(f"After fault injection: lines {s['line_pct']}%, arms {arms_text(s)}")
        if config.LAYOUT_ROUND:
            # Boundary values per PIC and seeded random records, from the layouts alone.
            keep_new(layout_tests(mid), "layout", "Layout round", "screen conversations and boundary records" if "SCREEN" in programs.spec(mid).extras
                     else "boundary and random records from the record layouts")
            # The exact input at which each IF with < or > changes sides, found by running the program.
            pairs = limit_pairs(mid)
            for t, r in pairs:
                test_id, _, _ = add(t, 0, {"source": "layout"}, r)
                log(f"  {test_id} -> {t['target_arm']}: {t['rationale']}")
            if pairs:
                s = close(0, [t["target_arm"] for t, _ in pairs], len(pairs), len(pairs))
                log(f"Limit search: {len(pairs)} tests exactly where a condition changes its answer, lines {s['line_pct']}%, arms {arms_text(s)}")
            # Inputs whose results do not fit their fields: the original drops the leading digits, and so must a translation.
            try:
                lost = overflow_tests(mid)
            except CompileError as e:  # an uploaded program the check does not suit
                log(f"Lost digits: not checked ({str(e)[:200]})")
                lost = []
            for t, _ in lost:
                test_id, _, _ = add(t, 0, {"source": "layout"})
                db.execute("UPDATE tests SET status='verified' WHERE id=?", (test_id,))  # verified against its own aim
                log(f"  {test_id}: {t['rationale']}")
            if lost:
                close(0, [], len(lost), len(lost))
                log(f"Lost digits: {len(lost)} tests with a result too big for its field, at {sum(len(n) for _, n in lost)} statements")
            # Then each READ, WRITE, REWRITE and CLOSE made to fail (runner/harness/IOFAULT.c).
            keep_new(io_fault_tests(mid), "fault-injection", "I/O failure round", "file operations made to fail")
        for a in arms:
            if a.get("dead"):
                log(f"Dead code, not targeted: {a['id']} (line {a['line']}). {a['dead']}")
        idle = 0  # rounds in a row that added nothing
        for rnd in range(1, config.MAX_ROUNDS + 1):
            job["round"] = rnd
            targets = [a["id"] for a in arms if a["id"] not in covered | dead][: config.MAX_ARMS_PER_CALL]
            if not targets:
                stop = "only_dead_code_left" if dead - covered else "all_arms_covered"
                break
            log(f"Round {rnd}: asking {provider('generate')} ({config.generation_model()}) for tests on {len(targets)} arms: {', '.join(targets)}")
            try:
                tests, errors, prov = generate(analysis, targets, history, on_event=log, mid=mid, missing=sorted(set(executable_of(mid)) - hit))
            except (GeminiUnavailable, ReplayMiss) as e:
                log(str(e))
                stop = "quota" if isinstance(e, GeminiUnavailable) else "replay_miss"
                job["error"] = str(e)
                break
            for err in errors:
                log(f"Invalid record from {provider('generate')} for {err['target_arm']}: {err['problem']} (sent back next round)")
            history += errors
            before_lines, before_arms = len(hit), len(covered)
            verified = 0
            for t in tests:
                test_id, result, ok = add(t, rnd, prov)
                verified += ok
                if not ok:
                    why = program_messages(result.get("stdout", "")) if result["rc"] else ""
                    history.append({"target_arm": t["target_arm"],
                                    "problem": f"ran (rc {result['rc']}) but did not reach the arm; it hit "
                                               f"{len(result['arms_hit'])} arms."
                                               + (f" The program said: {why}." if why else "")
                                               + f" Rationale was: {t['rationale']}"})
                log(f"  {test_id} -> {t['target_arm']}: {'hit' if ok else 'missed'} (rc {result['rc']}, {result['duration_ms']} ms)")
            s = close(rnd, targets, len(tests), verified, len(errors))
            log(f"Round {rnd} done: {len(tests)} tests, {verified} verified, lines {s['line_pct']}%, arms {arms_text(s)}")
            if len(hit) == before_lines and len(covered) == before_arms and not errors:
                idle += 1
                if idle == 2:  # the second one was told what the program said to the first one's inputs
                    stop = "plateau"
                    break
                log("Nothing new. Asking once more, with what the program said to these inputs.")
            else:
                idle = 0
        # Not for the online programs: they have up to a thousand possible changes, and looking for tests that notice them
        # made a run five times as long. Their mutation score is on the Parity screen.
        if config.MUTATION_ROUNDS and mid not in ONLINE and translations_for(mid) and comparable(cases):
            mutation_step(ask=stop not in ("quota", "replay_miss"))
        if translation_code is not None:
            from runner.parity import check_code
            job["translation_parity"] = check_code(mid, translation_code, comparable(cases))
        final = "done"
    except Exception as e:  # keep the failure visible in the UI and the report
        final, stop, job["error"] = "failed", "error", f"{type(e).__name__}: {e}"
        log(f"Loop failed: {job['error']}")
    job["stop_reason"] = stop
    calls = db.query("SELECT COUNT(*) AS n, COALESCE(SUM(tokens_in),0) AS ti, COALESCE(SUM(tokens_out),0) AS tout"
                     " FROM gemini_calls WHERE id > ? AND cache_hit=0 AND error IS NULL", (first_call,))[0]
    job.update(gemini_calls=calls["n"], tokens_in=calls["ti"], tokens_out=calls["tout"],
               seconds=round(time.perf_counter() - t_start, 1), lines_hit=sorted(hit), executable=sorted(executable),
               arms_covered=sorted(covered))
    db.execute("UPDATE jobs SET status=?, stop_reason=?, line_pct=?, arm_pct=?, rounds=?, gemini_calls=?,"
               " tokens_in=?, tokens_out=?, seconds=?, error=? WHERE job_id=?",
               (final, stop, job["line_pct"], job["arm_pct"], job["round"], calls["n"], calls["ti"],
                calls["tout"], job["seconds"], job.get("error"), job["job_id"]))
    log(f"Stopped: {stop}")
    # The whole finished job, so a reload or a server restart shows its log, rounds and covered lines.
    # Saved before the job reports its final status, so a reader that sees "done" always finds the snapshot.
    db.execute("UPDATE jobs SET snapshot=? WHERE job_id=?", (db.dumps({**job, "status": final}), job["job_id"]))
    job["status"] = final
    if not quiet:
        print(f"\n{'round':>5} {'tests':>5} {'verif':>5} {'lines%':>7} {'arms%':>6}")
        for r in job["rounds"]:
            print(f"{r['round']:>5} {r['tests']:>5} {r['verified']:>5} {r['line_pct']:>7} {r['arm_pct']:>6}")
    return job


if __name__ == "__main__":
    run()
