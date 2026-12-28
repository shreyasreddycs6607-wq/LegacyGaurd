"""Worker for restricted generated translations. No model client or credentials imported."""
import ast
import builtins
import contextlib
import importlib
import io
import json
from pathlib import Path
import sys
import types

IMPORTS = {"decimal", "runner.codec", "runner.copybook"}
BUILTINS = ("abs all any bool bytes chr dict enumerate filter float format int isinstance len list map max min "
            "next ord range reversed round set sorted str sum tuple zip Exception ValueError ArithmeticError "
            "KeyError IndexError TypeError ZeroDivisionError").split()
# Frames, generators, tracebacks and code objects lead back to this worker's own modules.
BLOCKED_ATTRS = ("_", "gi_", "cr_", "ag_", "f_", "tb_", "co_")


def validate(code: str) -> ast.Module:
    tree = ast.parse(code)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            if any(a.name not in IMPORTS for a in node.names):
                raise ValueError("Only decimal, runner.codec and runner.copybook imports are allowed.")
        if isinstance(node, ast.ImportFrom):
            if node.level or node.module not in IMPORTS or any(a.name.startswith('_') for a in node.names):
                raise ValueError("Unsupported translation import.")
        if isinstance(node, ast.Attribute) and node.attr.startswith(BLOCKED_ATTRS):
            raise ValueError("Private, frame and code attribute access is not allowed.")
        if isinstance(node, ast.Match):  # a class pattern reads attributes without an Attribute node
            raise ValueError("match statements are not allowed.")
        if isinstance(node, ast.Name) and node.id.startswith('__'):
            raise ValueError("Private names are not allowed.")
        if isinstance(node, (ast.ClassDef, ast.AsyncFunctionDef)):
            raise ValueError("Use plain functions for the translation.")
    if not any(isinstance(n, ast.FunctionDef) and n.name == "run" for n in tree.body):
        raise ValueError("The translation must define run(files).")
    return tree


def allowed_import(name, globals=None, locals=None, fromlist=(), level=0):
    if name not in IMPORTS or level:
        raise ImportError("Unsupported translation import.")
    original = importlib.import_module(name)
    exports = {"runner.codec": ["encode", "decode", "fmt"], "runner.copybook": ["Field"],
               "decimal": ["Decimal", "InvalidOperation", "localcontext", "getcontext", "ROUND_DOWN",
                           "ROUND_HALF_UP", "ROUND_HALF_EVEN", "ROUND_UP", "ROUND_FLOOR", "ROUND_CEILING"]}
    mod = types.SimpleNamespace(**{k: getattr(original, k) for k in exports[name]})
    if fromlist or "." not in name:
        return mod
    # `import runner.codec` must not expose other runner modules.
    return types.SimpleNamespace(**{name.split('.')[1]: mod})


def execute(payload: dict) -> dict:
    from runner.parity import check
    tree = validate(payload["code"])
    module = types.ModuleType("candidate")
    module.__dict__["__builtins__"] = {k: getattr(builtins, k) for k in BUILTINS}
    module.__dict__["__builtins__"]["__import__"] = allowed_import
    with contextlib.redirect_stdout(io.StringIO()):
        exec(compile(tree, "candidate.py", "exec"), module.__dict__)
        return check("generated", payload["cases"], mod=payload["module"], pymod=module)


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    try:
        print(json.dumps(execute(json.load(sys.stdin))))
    except Exception as e:
        print(json.dumps({"problem": f"{type(e).__name__}: {e}"[:500]}))
