"""Turn a run's .gcda into COBOL line hits and branch-arm coverage. No AI here."""
import json
import shutil
import subprocess
from pathlib import Path

from runner.branches import all_arms
from runner.paths import BUILD


def lines_from_gcda(gcda: Path, mid: str = "CBACT04C") -> dict[int, int]:
    """{<mid>.cbl line: hit count} for every executable line."""
    work = gcda.parent
    shutil.copy(BUILD / f"{mid}.so-{mid}.gcno", work / f"{mid}.gcno")
    gcda.rename(work / f"{mid}.gcda")
    p = subprocess.run(["gcov", "--json-format", "--stdout", f"{mid}.gcda"],
                       cwd=work, capture_output=True, text=True)
    counts: dict[int, int] = {}
    for doc in p.stdout.splitlines():
        if not doc.startswith("{"):
            continue
        for f in json.loads(doc).get("files", []):
            if not f["file"].upper().endswith(f"{mid}.CBL"):
                continue
            for ln in f["lines"]:
                n = ln["line_number"]
                counts[n] = max(counts.get(n, 0), ln["count"])
    if not counts:
        raise RuntimeError(f"gcov gave no line data: {p.stderr.strip()}")
    return counts


def module_arms(mid: str) -> list[dict]:
    """Branch arms of a program, from the source GnuCOBOL compiles (patched lines are comments)."""
    from runner.branches import program_map
    from runner.programs import patched_source
    return all_arms(program_map(patched_source(mid)))


_executable: set[int] | None = None


def executable_lines() -> set[int]:
    if _executable is None:
        raise RuntimeError("no run yet: executable lines come from the first gcov result")
    return _executable


def remember_executable(counts: dict[int, int]) -> None:
    global _executable
    _executable = set(counts)


def arms_hit(hit: set[int], executable: set[int], arms=None, counts: dict[int, int] | None = None) -> list[str]:
    """An arm is hit when any of its executable lines ran. An arm with no executable
    lines (IF without ELSE, CONTINUE) is hit when its branch line ran and no sibling arm did,
    or, given gcov's per-line counts, when the branch line ran more often than its other arms
    were entered (an IF in a loop that took both arms in one run)."""
    arms = arms or all_arms()
    by_branch: dict[str, list[dict]] = {}
    for a in arms:
        by_branch.setdefault(a["branch"], []).append(a)
    out = []
    for bid, group in by_branch.items():
        lines_of = {a["id"]: [n for n in range(a["start"], a["end"] + 1) if n in executable]
                    if a["start"] else [] for a in group}
        direct = {aid for aid, ls in lines_of.items() if any(n in hit for n in ls)}
        out += sorted(direct)
        branch_ran = group[0]["line"] in hit
        empty = [aid for aid, ls in lines_of.items() if not ls]
        if branch_ran and not direct:
            out += empty
        elif branch_ran and empty and counts:
            entered = sum(counts.get(ls[0], 0) for ls in lines_of.values() if ls)
            if entered < counts.get(group[0]["line"], 0):
                out += empty
    return out


def summary(hit: set[int], arms_covered: set[str], executable: set[int], arms=None) -> dict:
    arms = all_arms() if arms is None else arms
    ids = [a["id"] for a in arms]
    return {
        "lines_total": len(executable),
        "lines_hit": len(hit & executable),
        "line_pct": round(100 * len(hit & executable) / max(len(executable), 1), 1),
        "arms_total": len(ids),
        "arms_hit": len(set(ids) & arms_covered),
        "arm_pct": round(100 * len(set(ids) & arms_covered) / len(ids), 1) if ids else None,  # no branches at all
        "uncovered_arms": [a for a in ids if a not in arms_covered],
    }
