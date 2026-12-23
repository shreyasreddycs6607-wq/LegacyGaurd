"""Mutation score of the tests on the COBOL itself: plant one small change in the program, compile it, run the
accepted tests, and see whether any output differs from the original's. It needs no translation, so it works for
every program. No AI here.

Why: a line can be covered by a test that would not notice it going wrong. Just et al. (FSE 2014) found that the
share of planted changes a suite notices goes with the real faults it finds, beyond what coverage says; Foster et
al. (Meta, 2025) kept tests for it that added no line coverage at all.
"""
import random
import re
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from runner import genrun
from runner.branches import code_lines
from runner.build import CompileError, build
from runner.mutate import PARALLEL
from runner.parity import compare
from runner.programs import patched_source
from runner.run import run_test

NOTE = ("Each planted change is one edit to a copy of the COBOL. Some of those not noticed change nothing a test could see, "
        "such as clearing a field that is already clear; read them before adding tests.")
WIDTH = 65  # columns 8-72
VERB = re.compile(r"(ACCEPT|ADD|CALL|CLOSE|COMPUTE|CONTINUE|DELETE|DISPLAY|DIVIDE|ELSE|END-[A-Z]+|EVALUATE|EXEC|EXIT|GO|GOBACK|IF|"
                  r"INITIALIZE|INSPECT|MOVE|MULTIPLY|OPEN|PERFORM|READ|RETURN|REWRITE|SEARCH|SET|START|STOP|STRING|SUBTRACT|"
                  r"UNSTRING|WHEN|WRITE)\b", re.I)
RELATION = re.compile(r"(\bNOT\s+)?(>=|<=|=|>|<|\bEQUAL\b|\bGREATER\b|\bLESS\b)", re.I)
NUMBER = re.compile(r"(?<=\s)[+-]?\d+(\.\d+)?(?=\s|\.\s*$|$)")
SWAP = {">": ">=", ">=": ">", "<": "<=", "<=": "<", "GREATER": "LESS", "LESS": "GREATER"}


def _code(line: str) -> str:
    """Columns 8-72 with quoted text blanked out, so nothing inside quotes is ever changed."""
    return re.sub(r"'[^']*'|\"[^\"]*\"", lambda m: "\x01" * len(m[0]), line[7:72])


def _fit(code: str) -> str | None:
    """The code if it fits columns 8-72, giving up indentation where it must."""
    code = code.rstrip()
    spare = len(code) - len(code.lstrip()) - 4
    if len(code) > WIDTH and 0 < len(code) - WIDTH <= spare:
        code = code[len(code) - WIDTH:]
    return code if len(code) <= WIDTH else None


def _edits(code: str, raw: str, computing: str, whole: bool) -> list[tuple[str, str, str]]:
    """(kind, what changed, new code) for every single change to one line. raw keeps the quoted text."""
    out = []
    put = lambda kind, what, a, b, new: out.append((kind, what, raw[:a] + new + raw[b:]))
    m = re.search(r"\b(IF|WHEN|UNTIL)\b|^\s*(AND|OR)\b", code, re.I)
    if m:
        for r in RELATION.finditer(code, m.start()):
            op = r[2].upper()
            new = r[2] if r[1] else SWAP.get(op) or f"NOT {r[2]}"
            put("comparison", f"{' '.join(r[0].split())} became {new}", *r.span(), new)
        for r in re.finditer(r"\b(AND|OR)\b", code[m.start():], re.I):
            new = "OR" if r[1].upper() == "AND" else "AND"
            put("logic", f"{r[1].upper()} became {new}", m.start() + r.start(), m.start() + r.end(), new)
        if r := re.fullmatch(r"\s*IF\s+(NOT\s+)?([\w-]+)(\s+THEN)?\s*", code, re.I):
            put("comparison", f"IF {r[1] or ''}{r[2]} was reversed", r.start(1) if r[1] else r.start(2), r.start(2), "" if r[1] else "NOT ")
    # Not in a MOVE: MOVE 8 TO APPL-RESULT and the like are markers that no output shows, whatever their value.
    at = m.start() if m else 0 if computing or re.match(r"\s*(ADD|SUBTRACT|MULTIPLY|DIVIDE)\b", code, re.I) else len(code)
    for r in NUMBER.finditer(code, at):
        n = Decimal(r[0])
        n += Decimal(1).scaleb(n.as_tuple().exponent)
        new = f"{'-' if n < 0 else '+' if r[0][0] == '+' else ''}{str(abs(n)).zfill(len(r[0].lstrip('+-')))}"
        put("constant", f"{r[0]} became {new}", *r.span(), new)
    if r := re.match(r"\s*(ADD)\b.*\s(TO)\s|\s*(SUBTRACT)\b.*\s(FROM)\s", code, re.I):
        g = 1 if r[1] else 3
        verb, link = ("SUBTRACT", "FROM") if r[1] else ("ADD", "TO")
        out.append(("arithmetic", f"{r[g].upper()} became {verb}",
                    raw[:r.start(g)] + verb + raw[r.end(g):r.start(g + 1)] + link + raw[r.end(g + 1):]))
    if computing:
        for r in re.finditer(r"\s([-+*/])(?=\s)", code):
            new = {"+": "-", "-": "+", "*": "/", "/": "*"}[r[1]]
            put("arithmetic", f"{r[1]} became {new}", *r.span(1), new)
        if (r := re.search(r"\bCOMPUTE\s+[\w-]+(\s*)(?==|$)", code.rstrip(), re.I)) and re.search(r"\s[*/]\s", computing):
            put("rounding", "the result is rounded instead of truncated", *r.span(1), " ROUNDED ")
    if whole and (r := re.fullmatch(r"(\s*)((MOVE)\s.+\sTO\s.+?|(PERFORM)\s+[\w-]+)\s*(\.?)\s*", code, re.I)):
        out.append(("removed", f"{' '.join(raw[r.start(2):r.end(2)].split())} was removed", f"{r[1]}CONTINUE{r[5]}"))
    return out


@lru_cache(maxsize=32)
def mutants(source: str) -> list[tuple[int, str, str, str]]:
    """(line, kind, change, changed source) for every single change to the PROCEDURE DIVISION."""
    lines, code = source.split("\n"), code_lines(source)
    start = next(i for i, (_, c) in enumerate(code) if c.strip().upper().startswith("PROCEDURE DIVISION"))
    body = [(n, _code(lines[n - 1].rstrip("\r"))) for n, _ in code[start + 1:]]
    out, in_exec, computing = [], False, ""
    for i, (n, c) in enumerate(body):
        first = c.strip()
        in_exec = in_exec or bool(re.match(r"EXEC\s", first, re.I))
        if in_exec or first.upper().startswith("COPY "):
            in_exec = in_exec and "END-EXEC" not in first.upper()
            continue
        if VERB.match(first):
            computing = ""
            if first.upper().startswith("COMPUTE "):  # the whole statement, which can run over several lines
                computing = first
                for _, more in body[i + 1:]:
                    if computing.endswith(".") or VERB.match(more.strip()):
                        break
                    computing += " " + more.strip()
        after = body[i + 1][1] if i + 1 < len(body) else "."
        whole = first.endswith(".") or bool(VERB.match(after.strip()))
        raw = lines[n - 1].rstrip("\r")
        for kind, what, new in _edits(c, raw[7:72], computing, whole):
            if new := _fit(new):
                changed = [*lines]
                changed[n - 1] = raw[:7] + new
                out.append((n, kind, what, "\n".join(changed)))
        if first.endswith("."):
            computing = ""
    return out


def sample(all_m: list, limit: int, seed: int = 7) -> list[int]:
    """At most `limit` mutant ids in a fixed shuffled order, taking the kinds in turn so that no kind crowds out
    the others. Stopping early anywhere in the list still leaves a mixed sample."""
    by_kind: dict[str, list[int]] = {}
    for i in random.Random(seed).sample(range(len(all_m)), len(all_m)):
        by_kind.setdefault(all_m[i][1], []).append(i)
    out = []
    while by_kind and len(out) < limit:
        for k in sorted(by_kind):
            out.append(by_kind[k].pop())
            if not by_kind[k]:
                del by_kind[k]
    return out[:limit]


def differs(mid: str, case: dict, r: dict) -> bool:
    """Whether this run of a changed copy gave anything other than the original's output."""
    return r["rc"] != case["golden"].get("rc", 0) or bool(compare(case["test_id"], case["golden"], {**r, "stdout": r.get("sysout", "")}, module=mid))


def _differs(mid: str, case: dict, lib: Path, timeout: float) -> bool:
    try:
        r = run_test(case["files"], timeout=timeout, module=mid, lib=lib)
    except Exception:  # it hung or could not run; the original did neither
        return True
    return differs(mid, case, r)


def workers() -> int:
    """How many copies to compile at once: one where memory is short, since each compiler takes 100 MB or more."""
    try:
        return PARALLEL if int(Path("/sys/fs/cgroup/memory.max").read_text()) > 2 ** 30 else 1
    except (OSError, ValueError):  # no limit
        return PARALLEL


def catchers(mid: str, cases: list[dict], ids: list[int] | None = None, limit: int = 40, budget: float = 60, enough: int = 1) -> dict[int, dict]:
    """{mutant id: {line, change, code, caught_by: [the first test that noticed it]}}, the shape of
    runner.mutate.catchers. Mutants that do not compile are left out, and so are those the time budget (seconds)
    did not reach. enough=2 looks for a second test; `only` is true when every test had its turn and one noticed. A case may carry lines_hit, which saves running tests that never reach the changed line."""
    source = patched_source(mid)
    all_m, until, out = mutants(source), time.monotonic() + budget, {}
    ids = sample(all_m, limit) if ids is None else ids
    if not ids or not cases:
        return out
    build() if mid == "CBACT04C" else genrun.build(mid)  # CBACT04C has its own build
    lines, repeats = source.split("\n"), {}
    with tempfile.TemporaryDirectory(prefix="lg-mut-") as tmp:
        same = Path(tmp) / "same"
        genrun.compile_copy(mid, source, same)
        t0 = time.monotonic()
        _differs(mid, cases[0], same, 30)
        slowest = max(5.0, 10 * (time.monotonic() - t0))

        def notices(case: dict, lib: Path) -> bool:
            """The output changed, and not merely because this test never gives the same output twice."""
            if not _differs(mid, case, lib, slowest):
                return False
            if case["test_id"] not in repeats:
                repeats[case["test_id"]] = not _differs(mid, case, same, 30)
            return repeats[case["test_id"]]

        def one(i: int) -> None:
            if time.monotonic() > until:
                return
            n, _, what, text = all_m[i]
            # A test that never ran the line cannot notice it. A line gcov does not count (a continuation) is tried on every test.
            ran = [c for c in cases if n in c.get("lines_hit", ())] or cases
            lib, hits, late = Path(tmp) / str(i), [], False
            try:
                genrun.compile_copy(mid, text, lib)
            except CompileError:
                return
            for c in ran:
                late = time.monotonic() > until + 10
                if late and not hits:
                    return  # out of time before every test had its turn, so nothing is known about this one
                if late or len(hits) == enough:
                    break
                if notices(c, lib):
                    hits.append(c["test_id"])
            out[i] = {"line": n, "change": what, "code": lines[n - 1][7:72].strip(), "caught_by": hits,
                      "only": len(hits) == 1 and enough > 1 and not late}

        with ThreadPoolExecutor(workers()) as pool:
            list(pool.map(one, ids))
    return {i: out[i] for i in ids if i in out}


def score(mid: str, cases: list[dict], limit: int = 40, budget: float = 60, done: dict[int, dict] | None = None) -> dict:
    """How many of a sample of changes to the COBOL the cases notice. done: what earlier calls with the same cases
    found; this call goes on from there and adds to it."""
    done = {} if done is None else done
    all_m = mutants(patched_source(mid))
    done |= catchers(mid, cases, [i for i in sample(all_m, len(all_m)) if i not in done][:limit], budget=budget, enough=2)
    left = [{k: m[k] for k in ("line", "change", "code")} for m in done.values() if not m["caught_by"]]
    only: dict[str, list] = {}
    for m in sorted(done.values(), key=lambda m: m["line"]):
        if m.get("only"):
            only.setdefault(m["caught_by"][0], []).append({k: m[k] for k in ("line", "change", "code")})
    return {"module": mid, "mutants": len(done), "of": len(all_m), "caught": len(done) - len(left),
            "survivors": sorted(left, key=lambda m: m["line"]), "tests": len(cases), "only": only, "note": NOTE}
