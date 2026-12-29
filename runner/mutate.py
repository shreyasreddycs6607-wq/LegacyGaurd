"""Mutation score for a translation: make many single-change copies (mutants) of its source, run the accepted
tests through each, and count how many the tests catch. A mutant the tests miss shows where they are thin."""
import ast
import functools
import importlib
import inspect
import multiprocessing as mp
import os
import re
import threading
import time
import types
from concurrent.futures import ThreadPoolExecutor

from runner import isolated, upload_translation
from runner.parity import TRANSLATIONS, check, crash

PARALLEL = max(1, min(4, (os.cpu_count() or 1) // 2))  # mutants run at once
NOTE = ("Mutants are single changes to the correct translation. Some survivors change nothing a test could see, "
        "such as an unused width; read them before adding tests.")

SWAP_CMP = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq, ast.NotEq: ast.Eq}
SWAP_OP = {ast.Add: ast.Sub, ast.Sub: ast.Add}


class _Sites(ast.NodeTransformer):
    """Walks the tree; with target=None lists the mutation sites, with target=i applies site i only."""

    def __init__(self, target=None):
        self.target, self.n, self.sites = target, 0, []

    def _site(self, node, what) -> bool:
        i, self.n = self.n, self.n + 1
        self.sites.append((getattr(node, "lineno", 0), what))
        return i == self.target

    def visit_Compare(self, node):
        self.generic_visit(node)
        for k, op in enumerate(node.ops):
            new = SWAP_CMP.get(type(op))
            if new and self._site(node, f"{_sym(op)} became {_sym(new())}"):
                node.ops[k] = new()
        return node

    def visit_BinOp(self, node):
        self.generic_visit(node)
        new = SWAP_OP.get(type(node.op))
        if new and self._site(node, f"{_sym(node.op)} became {_sym(new())}"):
            node.op = new()
        return node

    def visit_BoolOp(self, node):
        self.generic_visit(node)
        was, new = ("and", ast.Or) if isinstance(node.op, ast.And) else ("or", ast.And)
        if self._site(node, f"{was} became {'or' if was == 'and' else 'and'}"):
            node.op = new()
        return node

    def _negate(self, node):
        """A condition that is not a comparison (those are swapped above): if x becomes if not x."""
        self.generic_visit(node)
        if not isinstance(node.test, ast.Compare) and self._site(node.test, "condition negated"):
            node.test = ast.copy_location(ast.UnaryOp(ast.Not(), node.test), node.test)
        return node

    visit_If = visit_IfExp = _negate

    def visit_Constant(self, node):
        if type(node.value) is int and 0 < node.value < 10**6 and self._site(node, f"{node.value} became {node.value + 1}"):
            return ast.copy_location(ast.Constant(node.value + 1), node)
        return node

    def visit_Call(self, node):
        self.generic_visit(node)
        name = getattr(node.func, "id", None)
        if name in ("int", "round") and len(node.args) == 1:
            other = "round" if name == "int" else "int"
            if self._site(node, f"{name}() became {other}() (rounding)"):
                node.func = ast.copy_location(ast.Name(other, ast.Load()), node.func)
        return node

    def visit_keyword(self, node):
        self.generic_visit(node)
        v = node.value
        if node.arg == "rounding" and isinstance(v, ast.Name) and v.id == "ROUND_DOWN" \
                and self._site(node, "ROUND_DOWN became ROUND_HALF_UP (rounding instead of truncation)"):
            node.value = ast.Attribute(ast.Name("decimal", ast.Load()), "ROUND_HALF_UP", ast.Load())
        return node

    def visit_FormattedValue(self, node):
        self.generic_visit(node)
        spec = node.format_spec
        if spec and len(spec.values) == 1 and isinstance(spec.values[0], ast.Constant) \
                and re.match(r"0\d", str(spec.values[0].value)) and self._site(node, "leading zeros dropped"):
            spec.values[0] = ast.Constant(spec.values[0].value[1:])
        return node


def _sym(op) -> str:
    return {ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">=", ast.Eq: "==", ast.NotEq: "!=",
            ast.Add: "+", ast.Sub: "-"}[type(op)]


@functools.lru_cache(maxsize=32)
def sites(source: str) -> list[tuple[int, str]]:
    """(line, change) for every place in the source where one thing can be changed."""
    finder = _Sites()
    finder.visit(ast.parse(source))
    return finder.sites


@functools.lru_cache(maxsize=256)
def mutant(source: str, i: int) -> str:
    """The source with change number i of sites() made."""
    return ast.unparse(ast.fix_missing_locations(_Sites(i).visit(ast.parse(source))))


def mutants(source: str) -> list[tuple[int, str, str]]:
    """(line, change, mutated source) for every single-change mutant. A long program has a thousand of them, a minute's
    work: ask for the ones you need with sites() and mutant()."""
    return [(line, what, mutant(source, i)) for i, (line, what) in enumerate(sites(source))]


def _module_from(name: str, code: str, mid: str = "") -> types.ModuleType:
    if upload_translation.is_uploaded(mid):  # changed or not, it runs in a process of its own
        return isolated.Translation(mid, code)
    mod = types.ModuleType(name)
    exec(compile("import decimal\n" + code, name, "exec"), mod.__dict__)  # decimal: for the rounding mutant
    return mod


def _outer(conn, fn, *args):
    conn.send(fn(*args))


def _isolated(fn, *args):
    """Run fn, which forks, safely. Forking a multi-threaded server can deadlock the child, so there it is done
    from a clean, single-threaded helper."""
    if threading.active_count() == 1:
        return fn(*args)
    ctx = mp.get_context("forkserver")
    a, b = ctx.Pipe(duplex=False)
    p = ctx.Process(target=_outer, args=(b, fn, *args))
    p.start()
    res = a.recv()
    p.join()
    return res


def _notices(mid: str, mod, case: dict) -> tuple[bool, list[dict]]:
    """(does this test fail on the module, its differences). A crash counts as noticing."""
    try:
        r = check("changed", [case], mod=mid, pymod=mod)
    except Exception as e:
        return True, [crash(case["test_id"], e)]
    return r["tests_passed"] < r["tests_run"], r["diffs"]


def _child_catchers(conn, mid, source, i, cases):
    """Sends one answer per test, so that a hang is blamed on the test that caused it."""
    try:
        mod = _module_from("changed", mutant(source, i), mid)
        conn.send("ready")
    except Exception:  # it does not even load
        mod = None
        conn.send("ready")
    for c in cases:
        conn.send(mod is None or _notices(mid, mod, c)[0])


def catchers(mid: str, cases: list[dict], ids: list[int] | None = None, limit: int = 150, timeout: float = 2.0,
             first: bool = False) -> dict[int, dict]:
    """{mutant id: {line, change, caught_by: [test ids]}} for the given mutants of the correct translation, or for
    at most `limit` of them, evenly spaced. A test on which a mutant runs far longer than the translation itself
    (and at least `timeout` seconds) counts as noticing it; the tests after that one are not tried on that mutant.
    first: stop at the first test that notices, for callers that only ask whether one does."""
    if upload_translation.is_uploaded(mid):  # a helper process would not know of the upload, and would run it unrestricted
        return _upload_catchers(mid, cases, ids, limit, first)
    return _isolated(_catchers, mid, cases, ids, limit, timeout, first)


def _sample(all_m: list, limit: int) -> list[int]:
    """At most limit mutant ids, evenly spaced."""
    step = max(1, len(all_m) / limit)
    return [int(i * step) for i in range(min(limit, len(all_m)))]


def _upload_catchers(mid, cases, ids, limit, first) -> dict[int, dict]:
    """catchers() for an uploaded program: each mutant gets one restricted process (runner/isolated.py), which has its
    own time limit, so nothing has to be forked here."""
    source = source_of(mid)
    all_m = sites(source)

    def one(i: int) -> tuple[int, dict]:
        try:
            r = check("changed", cases, mod=mid, pymod=isolated.Translation(mid, mutant(source, i)))
            failed = {d["test_id"] for d in r["diffs"]}
        except Exception:  # it cannot even be tried: every test notices
            failed = {c["test_id"] for c in cases}
        caught = [c["test_id"] for c in cases if c["test_id"] in failed]
        return i, {"line": all_m[i][0], "change": all_m[i][1], "caught_by": caught[:1] if first else caught}

    with ThreadPoolExecutor(PARALLEL) as pool:
        return dict(pool.map(one, _sample(all_m, limit) if ids is None else ids))


def _catchers(mid, cases, ids, limit, timeout, first=False) -> dict[int, dict]:
    source = source_of(mid)
    all_m = sites(source)
    original = isolated.Translation(mid, source) if upload_translation.is_uploaded(mid) else importlib.import_module(TRANSLATIONS[mid]["correct"])
    for c in cases:  # the machine's own speed today decides what "far longer" means
        t0 = time.perf_counter()
        _notices(mid, original, c)
        timeout = max(timeout, 20 * (time.perf_counter() - t0))
    ids = _sample(all_m, limit) if ids is None else ids
    ctx, out = mp.get_context("fork"), {}
    for k in range(0, len(ids), PARALLEL):
        started = []
        for i in ids[k:k + PARALLEL]:
            a, b = ctx.Pipe(duplex=False)
            p = ctx.Process(target=_child_catchers, args=(b, mid, source, i, cases))
            p.start()
            b.close()
            started.append((i, a, p))
        for i, a, p in started:
            caught = []
            try:  # writing and loading the changed copy is not the first test's time
                ready = a.poll(60) and a.recv()
            except EOFError:
                ready = False
            if not ready:
                caught = [c["test_id"] for c in cases[:1]]
            for c in cases if ready else []:
                if not a.poll(timeout):  # still busy with this test: it hangs here
                    caught.append(c["test_id"])
                    break
                try:
                    if a.recv():
                        caught.append(c["test_id"])
                        if first:
                            break
                except EOFError:  # the process died on this test
                    caught.append(c["test_id"])
                    break
            p.kill()
            p.join()
            out[i] = {"line": all_m[i][0], "change": all_m[i][1], "caught_by": caught}
    return out


def score(mid: str, cases: list[dict], limit: int = 60, timeout: float = 2.0) -> dict:
    """How many of at most `limit` evenly spaced mutants of the correct translation the cases notice."""
    found = catchers(mid, cases, None, limit, timeout, first=True)
    survivors = [{"line": m["line"], "change": m["change"]} for m in found.values() if not m["caught_by"]]
    return {"module": mid, "mutants": len(found), "of": len(sites(source_of(mid))), "caught": len(found) - len(survivors),
            "survivors": survivors, "tests": len(cases), "note": NOTE}


def source_of(mid: str) -> str:
    if upload_translation.is_uploaded(mid):
        return upload_translation.source(mid)
    return inspect.getsource(importlib.import_module(TRANSLATIONS[mid]["correct"]))


def edit_line(source: str, line: int, text: str) -> str:
    """The source with one line replaced. Raises ValueError for a line out of range or code that does not compile."""
    lines = source.split("\n")
    if not 1 <= line <= len(lines):
        raise ValueError(f"Line {line} is outside the translation (1-{len(lines)}).")
    lines[line - 1] = text
    code = "\n".join(lines)
    try:
        compile(code, "edited", "exec")
    except SyntaxError as e:
        raise ValueError(f"The edited line does not compile: {e.msg} (line {e.lineno}).") from None
    return code


def _try(mid: str, code: str, cases: list[dict]) -> dict:
    """Every case through the changed code, one at a time, so a crash is pinned to the test that caused it."""
    caught, diffs = [], []
    try:
        mod = _module_from("changed", code, mid)
    except Exception as e:  # it does not even load: every test fails the same way
        ids = [c["test_id"] for c in cases]
        return {"tests_run": len(ids), "tests_passed": 0, "caught_by": ids, "diffs": [crash(t, e) for t in ids]}
    for c in cases:
        noticed, found = _notices(mid, mod, c)
        if noticed:
            caught.append(c["test_id"])
            diffs += found
    return {"tests_run": len(cases), "tests_passed": len(cases) - len(caught), "caught_by": caught, "diffs": diffs[:200]}


def _try_child(conn, mid, code, cases):
    conn.send(_try(mid, code, cases))


def try_code(mid: str, code: str, cases: list[dict], timeout: float = 30.0) -> dict:
    """Run the accepted tests against a changed copy of the translation, in a separate process with a timeout.
    The real translation file is never written."""
    if upload_translation.is_uploaded(mid):  # _try only starts restricted processes for it, each with its time limit
        return _try(mid, code, cases)
    ctx = mp.get_context("forkserver")
    a, b = ctx.Pipe(duplex=False)
    p = ctx.Process(target=_try_child, args=(b, mid, code, cases))
    p.start()
    res = a.recv() if a.poll(timeout) else None
    p.join(1)
    if p.is_alive():
        p.kill()
    if res is None:
        return {"tests_run": len(cases), "tests_passed": 0, "caught_by": [c["test_id"] for c in cases], "diffs": [],
                "timed_out": True}
    return res
