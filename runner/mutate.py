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


def _caught(mid: str, name: str, code: str, cases: list[dict]) -> bool:
    mod = types.ModuleType(name)
    try:
        exec(compile(code, name, "exec"), mod.__dict__)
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
            "note": "Mutants are single changes to the correct translation. A surviving mutant may also be "
                    "equivalent to it on every input; read the survivors before adding tests."}
