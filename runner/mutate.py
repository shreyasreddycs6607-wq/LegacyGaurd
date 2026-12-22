"""Mutation score for a translation: make many single-change copies (mutants) of its source, run the accepted
tests through each, and count how many the tests catch. A mutant the tests miss shows where they are thin."""
import ast
import importlib
import inspect
import multiprocessing as mp
import re
import threading
import types

from runner.parity import TRANSLATIONS, check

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


def mutants(source: str) -> list[tuple[int, str, str]]:
    """(line, change, mutated source) for every single-change mutant of the source."""
    finder = _Sites()
    finder.visit(ast.parse(source))
    out = []
    for i, (line, what) in enumerate(finder.sites):
        tree = _Sites(i).visit(ast.parse(source))
        out.append((line, what, ast.unparse(ast.fix_missing_locations(tree))))
    return out


def _module_from(name: str, code: str) -> types.ModuleType:
    mod = types.ModuleType(name)
    exec(compile("import decimal\n" + code, name, "exec"), mod.__dict__)  # decimal: for the rounding mutant
    return mod


def _caught(mid: str, name: str, code: str, cases: list[dict]) -> bool:
    try:
        mod = _module_from(name, code)
        r = check("mutant", cases, mod=mid, pymod=mod)
    except Exception:  # the mutant crashes on a tested input: the tests notice
        return True
    return r["tests_passed"] < r["tests_run"]


def _child(conn, mid, name, code, cases):
    conn.send(_caught(mid, name, code, cases))


def _outer(conn, *args):
    conn.send(_score(*args))


def score(mid: str, cases: list[dict], limit: int = 60, timeout: float = 10.0) -> dict:
    """Mutants of the correct translation, run against the cases. Each runs in its own process with a
    timeout, since a mutated loop condition can loop for ever (a hang counts as caught)."""
    if threading.active_count() == 1:
        return _score(mid, cases, limit, timeout)
    # Forking a multi-threaded server can deadlock the child: fork from a clean, single-threaded helper instead.
    ctx = mp.get_context("forkserver")
    a, b = ctx.Pipe(duplex=False)
    p = ctx.Process(target=_outer, args=(b, mid, cases, limit, timeout))
    p.start()
    res = a.recv()
    p.join()
    return res


def _score(mid: str, cases: list[dict], limit: int, timeout: float) -> dict:
    name = TRANSLATIONS[mid]["correct"]
    all_m = mutants(inspect.getsource(importlib.import_module(name)))
    # ponytail: evenly spaced sample of at most `limit` mutants keeps a run under a minute; raise it offline
    step = max(1, len(all_m) / limit)
    chosen = [all_m[int(i * step)] for i in range(min(limit, len(all_m)))]
    ctx = mp.get_context("fork")
    survivors, caught = [], 0
    for line, what, code in chosen:
        a, b = ctx.Pipe(duplex=False)
        p = ctx.Process(target=_child, args=(b, mid, name, code, cases))
        p.start()
        got = a.recv() if a.poll(timeout) else True
        p.join(1)
        if p.is_alive():
            p.kill()
        caught += got
        if not got:
            survivors.append({"line": line, "change": what})
    return {"module": mid, "mutants": len(chosen), "of": len(all_m), "caught": caught,
            "survivors": survivors, "tests": len(cases),
            "note": NOTE}


def source_of(mid: str) -> str:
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
        mod = _module_from("changed", code)
    except Exception as e:  # it does not even load: every test fails the same way
        crash = {"file": "-", "record": None, "field": "(crash)", "expected": "runs", "actual": f"{type(e).__name__}: {e}"[:200]}
        ids = [c["test_id"] for c in cases]
        return {"tests_run": len(ids), "tests_passed": 0, "caught_by": ids, "diffs": [{"test_id": t, **crash} for t in ids]}
    for c in cases:
        try:
            r = check("changed", [c], mod=mid, pymod=mod)
        except Exception as e:
            caught.append(c["test_id"])
            diffs.append({"test_id": c["test_id"], "file": "-", "record": None, "field": "(crash)",
                          "expected": "runs", "actual": f"{type(e).__name__}: {e}"[:200]})
            continue
        if r["tests_passed"] < r["tests_run"]:
            caught.append(c["test_id"])
            diffs += r["diffs"]
    return {"tests_run": len(cases), "tests_passed": len(cases) - len(caught), "caught_by": caught, "diffs": diffs[:200]}


def _try_child(conn, mid, code, cases):
    conn.send(_try(mid, code, cases))


def try_code(mid: str, code: str, cases: list[dict], timeout: float = 30.0) -> dict:
    """Run the accepted tests against a changed copy of the translation, in a separate process with a timeout.
    The real translation file is never written."""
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
