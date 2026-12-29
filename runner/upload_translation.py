"""A Python translation for an uploaded program, written by the same rules as the CardDemo ones (runner/cobol2py.py).

The source is someone else's, and the translation runs inside this server. So before it is saved, the generated file is
read as a syntax tree and refused unless it does nothing but declare data and call the COBOL runtime: a COBOL literal
or comment that broke out of its quotes would show up there as something else.
"""
import ast

from runner import cobol2py, parity
from runner.paths import ROOT

FOLDER = ROOT / "translations" / "uploaded"
WHY: dict[str, str] = {}  # program -> why it has no translation
NODES = (ast.Module, ast.Expr, ast.Constant, ast.ImportFrom, ast.alias, ast.Assign, ast.FunctionDef, ast.arguments, ast.arg,
         ast.Name, ast.Load, ast.Store, ast.Attribute, ast.Call, ast.keyword, ast.Subscript, ast.Tuple, ast.List, ast.Dict,
         ast.If, ast.For, ast.While, ast.Break, ast.Continue, ast.Return, ast.Raise, ast.Pass, ast.Try, ast.ExceptHandler,
         ast.BoolOp, ast.And, ast.Or, ast.UnaryOp, ast.Not, ast.USub, ast.UAdd, ast.BinOp, ast.Add, ast.Sub, ast.Mult,
         ast.Div, ast.Pow, ast.Compare, ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE)
METHODS = {"accept", "call", "close", "display", "exec", "is_alphabetic", "is_numeric", "on", "open", "part", "perform",
           "read", "set", "write", "abend", "find", "rewrite"}
BUILTINS = {"range", "dict"}


def check(code: str) -> None:
    """ValueError unless the file only holds what the converter writes."""
    tree = ast.parse(code)
    imported, defined = set(), {"w", "row", "files", "DATA", "PROGRAM"}
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module in ("decimal", "translations._machine"):
            imported |= {a.name for a in node.names if a.asname is None and not a.name.startswith("_")}
        elif isinstance(node, ast.FunctionDef) and not node.decorator_list and not node.name.startswith("__"):
            defined.add(node.name)
        elif not (isinstance(node, ast.Assign) and [getattr(t, "id", "") for t in node.targets] in (["DATA"], ["PROGRAM"])) \
                and not (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)):
            raise ValueError(f"line {node.lineno}: not something the converter writes")
    known = imported | defined | BUILTINS
    for node in ast.walk(tree):
        bad = (not isinstance(node, NODES)
               or (isinstance(node, ast.ImportFrom) and node not in tree.body)
               or (isinstance(node, ast.Name) and node.id not in known)
               or (isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store) and node.id not in ("DATA", "PROGRAM", "row"))
               or (isinstance(node, ast.Attribute) and (node.attr not in METHODS or not isinstance(node.ctx, ast.Load))))
        if bad:
            raise ValueError(f"line {getattr(node, 'lineno', '?')}: not something the converter writes")


def module_name(mid: str) -> str:
    return f"translations.uploaded.{mid.lower()}"


def _register(mid: str) -> None:
    parity.TRANSLATIONS[mid] = {"correct": module_name(mid)}
    WHY.pop(mid, None)


def is_uploaded(mid: str, which: str = "correct") -> bool:
    return parity.TRANSLATIONS.get(mid, {}).get(which) == module_name(mid)


def source(mid: str) -> str:
    """The text of the translation. The server reads it and never imports it (runner/isolated.py)."""
    return (FOLDER / f"{mid.lower()}.py").read_text(encoding="utf-8")


def forget(mid: str) -> None:
    if parity.TRANSLATIONS.get(mid, {}).get("correct") == module_name(mid):
        del parity.TRANSLATIONS[mid]
    (FOLDER / f"{mid.lower()}.py").unlink(missing_ok=True)


def make(mid: str) -> bool:
    """Write and register the translation of an uploaded program. False, with the reason in WHY, when there is a
    statement the converter has no rule for. Whether it behaves like the original is for parity to say."""
    forget(mid)
    try:
        code = cobol2py.convert(mid)
        check(code)
    except Exception as e:  # any construct it does not suit: the program still works without a translation
        WHY[mid] = f"{type(e).__name__}: {e}"[:300]
        return False
    FOLDER.mkdir(exist_ok=True)
    (FOLDER / f"{mid.lower()}.py").write_text(code, encoding="utf-8", newline="\n")
    _register(mid)
    return True


def restore(mid: str) -> None:
    """After a restart: register the saved translation again, or write it."""
    if mid in parity.TRANSLATIONS or mid in WHY:
        return
    saved = FOLDER / f"{mid.lower()}.py"
    if saved.is_file():
        _register(mid)
    else:
        make(mid)
