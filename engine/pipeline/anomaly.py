"""Runs that look unlike the others, found with the Local Outlier Factor. It never changes a comparison's result.

Python and COBOL are never compared with each other here: one starts in milliseconds and the other does not, and that
says nothing about whether they agree. Each runtime is only compared with its own earlier runs.
"""
import math
from statistics import median

from engine.pipeline import store

ENOUGH = 40       # runs of one runtime before "unusual" means anything
NEIGHBOURS = 10
UNUSUAL = 2.0     # a factor near 1 is like its neighbours
FEATURES = ("time", "length of the output", "failed before")


def factors(points: list[list[float]], k: int = NEIGHBOURS) -> list[float]:
    """The Local Outlier Factor of every point (Breunig et al., 2000)."""
    n, k = len(points), min(k, len(points) - 1)
    near = []
    for i, p in enumerate(points):
        d = sorted((math.dist(p, q), j) for j, q in enumerate(points) if j != i)
        near.append(d[:k])
    reach = [sum(max(near[j][-1][0], d) for d, j in ns) / k for ns in near]
    dense = [1 / max(r, 1e-9) for r in reach]
    return [sum(dense[j] for _, j in ns) / k / dense[i] for i, ns in enumerate(near)]


def _scaled(rows: list[list[float]]) -> list[list[float]]:
    """Each feature around its median, in units of its usual spread. The floor keeps tiny jitter from counting."""
    cols = []
    for c, floor in zip(zip(*rows), (0.25, 0.1, 0.25)):
        mid = median(c)
        spread = max(median(abs(x - mid) for x in c) * 1.4826, floor)
        cols.append([(x - mid) / spread for x in c])
    return [list(r) for r in zip(*cols)]


def check(pid: str) -> dict:
    """{available, method, observations, flagged: [{test_id, runtime, factor, why}], notes, note}"""
    out = {"available": False, "method": "Local Outlier Factor", "observations": {}, "flagged": [], "notes": [],
           "note": "A hint about how a program ran. It never changes whether a test passed. The two runtimes are not compared with each other."}
    for runtime in ("cobol", "python"):
        seen, failed = [], {}
        for e in store.versions(pid, "execution", runtime):
            for tid, r in e["results"].items():
                failed[tid] = failed.get(tid, 0) + (r["status"] != "completed")
                seen.append((e["version"], tid, r))
        out["observations"][runtime] = len(seen)
        if not seen:
            continue
        last = max(v for v, _, _ in seen)
        slow = [t for v, t, r in seen if v == last and r["status"] == "timed_out"]
        out["notes"] += [f"{t} ran out of time on {runtime}." for t in slow]
        if len(seen) < ENOUGH:
            out["notes"].append(f"{runtime}: {len(seen)} runs so far. {ENOUGH} are needed before unusual ones can be told apart.")
            continue
        out["available"] = True
        rows = _scaled([[math.log1p(r["duration_ms"]), math.log1p(len(r["stdout"]) + sum(map(len, r["files"].values()))), float(failed[t])] for _, t, r in seen])
        for (v, t, r), row, f in zip(seen, rows, factors(rows)):
            if v == last and f > UNUSUAL and max(map(abs, row)) > 3:
                i = max(range(3), key=lambda i: abs(row[i]))
                out["flagged"].append({"test_id": t, "runtime": runtime, "factor": round(min(f, 999), 1), "why": f"Its {FEATURES[i]} is unlike the other runs ({r['duration_ms']} ms, {len(r['stdout'])} characters)."})
    return out
