"""The translations of the programs in Java, TypeScript, Go, Rust, C, C++ and C#, written by rule and not by an AI.

Each starts from the Python translation (translations/<program>.py, whose planted bug has its own file): `lower` turns it into
the small part of Python that runner/rules.py is written in, and `Writer` writes that out in the other language, statement by
statement. What the statements do is in runner/rules.py, written out the same way. runner/languages.py compiles and runs them.
"""
import ast
import re
from functools import lru_cache
from pathlib import Path

from runner.paths import ROOT

FIGURATIVE = {"SPACES": "spaces()", "ZEROS": "zeros()", "LOW_VALUES": "low_values()", "HIGH_VALUES": "high_values()", "QUOTES": "quotes()"}
COMPARE = {ast.Eq: "eq", ast.NotEq: "ne", ast.Lt: "lt", ast.LtE: "le", ast.Gt: "gt", ast.GtE: "ge"}
SAME = {"upper", "lower", "trim", "length", "numval", "numval_c", "test_numval", "test_numval_c", "integer_of_date", "date_of_integer"}
SHARED = {"DFHEIBLK": 1}  # EXTERNAL records, by their number in the table EX
VARIADIC = {"exec_command": 1, "call_program": 1, "display_line": 0}  # and how many parameters come before the list


class Unknown(Exception):
    """A statement these rules do not cover."""


# ── from the Python translation to the small part of Python ───────────────────

class Lower:
    def __init__(self, name: str, source: str):
        from translations import _machine
        self.name, self.lines = name, source.split("\n")
        self.tree = ast.parse(source)
        env = {"_": None}
        for node in self.tree.body:
            if isinstance(node, ast.Assign) and node.targets[0].id == "DATA":
                env["DATA"] = ast.literal_eval(node.value)
            if isinstance(node, ast.Assign) and node.targets[0].id == "PROGRAM":
                made = node.value
        self.title = ast.get_docstring(self.tree).split("\n")[0]
        self.paragraphs = [e.id for e in made.args[2].elts]
        options = {k.arg: ast.literal_eval(k.value) for k in made.keywords}
        self.program = _machine.Program(ast.literal_eval(made.args[0]), env["DATA"], [], options.get("using", ()), options.get("files"))
        self.layout = _machine.layout(env["DATA"])
        self.items: dict[int, tuple] = {}   # id(item) -> (its number, its constant, the item)
        self.initialized: dict[int, object] = {}
        self.taken: set[str] = set()

    # fields
    def const(self, item, path: str = "") -> str:
        if id(item) not in self.items:
            if item.depends:
                raise Unknown(f"{path} is itself a table that depends on a field")
            name = re.sub(r"\W", "_", (path or item.name).upper())
            while name in self.taken or not name[0].isalpha() or name in GLOBALS or name in RESERVED_UPPER:
                name = f"F_{name}"
            self.taken.add(name)
            self.items[id(item)] = (len(self.items), name, item)
            if item.tail:
                self.const(self.layout.find(item.tail.depends))
        return self.items[id(item)][1]

    def field(self, item, subs, path: str = "") -> str:
        if len(subs) > 2:
            raise Unknown(f"{path}: more than two subscripts")
        args = ", ".join([self.const(item, path), *subs])
        return f"f{len(subs) or ''}({args})"

    def _path(self, node):
        parts = node.elts if isinstance(node, ast.Tuple) else [node]
        return ast.literal_eval(parts[0]), [self.value(p) for p in parts[1:]]

    # values
    def literal(self, x) -> str:
        from decimal import Decimal

        from translations import _machine
        if isinstance(x, _machine.Fig):
            return next(FIGURATIVE[k] for k in FIGURATIVE if getattr(_machine, k) is x)
        if isinstance(x, str):
            return f"txt({x!r})"
        if isinstance(x, Decimal):
            whole = str(abs(x)).replace(".", "")
            return f"number_of({'-' if x < 0 else ''}{int(whole)}, {-x.as_tuple().exponent})"
        if hasattr(x, "text"):
            return f"num_text(txt({x.text!r}))"
        return f"num({x})" if abs(x) < 2 ** 31 else f"num_text(txt({str(x)!r}))"

    def value(self, n) -> str:
        if isinstance(n, ast.Constant) and isinstance(n.value, (str, int)):
            return self.literal(n.value)
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return f"num(-{n.operand.value})" if isinstance(n.operand, ast.Constant) else f"minus(num(0), {self.value(n.operand)})"
        if isinstance(n, ast.Name):
            return FIGURATIVE.get(n.id) or f"num({n.id})"
        if isinstance(n, ast.Subscript) and getattr(n.value, "id", "") == "w":
            path, subs = self._path(n.slice)
            return "return_code()" if path == "RETURN-CODE" else self.field(self.layout.find(path), subs, path)
        if isinstance(n, ast.BinOp):
            a, b = self.value(n.left), self.value(n.right)
            op = {ast.Add: "plus", ast.Sub: "minus", ast.Mult: "times"}.get(type(n.op))
            return f"{op}({a}, {b})" if op else f"over({a}, {b}, 19)"
        if isinstance(n, ast.Call):
            name = n.func.attr if isinstance(n.func, ast.Attribute) else n.func.id
            if name == "Decimal":
                from decimal import Decimal
                return self.literal(Decimal(n.args[0].value))
            if name == "part" and isinstance(n.func, ast.Name):
                return f"part({', '.join(map(self.value, n.args))})"
            if name == "mod":
                return f"remainder_of({', '.join(map(self.value, n.args))})"
            if name == "part":
                return f"part{'' if len(n.args) == 2 else '_from'}({', '.join(map(self.value, [n.func.value, *n.args]))})"
            if name == "Num":
                return f"num_text(txt({n.args[0].value!r}))"
            if name == "current_date":
                return "current_date()"
            if name in SAME:
                return f"{name}({', '.join(map(self.value, n.args))})"
        raise Unknown(f"{self.name}: value {ast.unparse(n)[:120]}")

    def condition(self, n) -> str:
        if isinstance(n, ast.BoolOp):
            return "(" + (" and " if isinstance(n.op, ast.And) else " or ").join(map(self.condition, n.values)) + ")"
        if isinstance(n, ast.UnaryOp):
            return f"not {self.condition(n.operand)}"
        if isinstance(n, ast.Constant):
            return str(bool(n.value))
        if isinstance(n, ast.Compare):
            sides = [self.value(x) for x in (n.left, *n.comparators)]
            tests = [f"{COMPARE[type(op)]}({sides[i]}, {sides[i + 1]})" for i, op in enumerate(n.ops)]
            return tests[0] if len(tests) == 1 else f"({' and '.join(tests)})"
        name = n.func.attr if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) else ""
        if name in ("is_numeric", "is_alphabetic"):
            return f"{name}({self.value(n.func.value)})"
        if name == "on":
            path = n.args[0].value
            item = self.layout.find(path, conditions=True)
            ref = self.field(item, [self.value(a) for a in n.args[1:]])
            tests = [f"eq({ref}, {self.literal(low)})" if high is None else f"(ge({ref}, {self.literal(low)}) and le({ref}, {self.literal(high)}))"
                     for low, high in item.conditions[path.split(" OF ")[0]]]
            return tests[0] if len(tests) == 1 else f"({' or '.join(tests)})"
        if name in ("read", "find"):
            fd = n.args[0].value
            into = self.value(n.args[1]) if len(n.args) > 1 else "no_field()"
            key = self._field(fd, 3) + ", " if name == "find" else ""
            return f"file_{name}(txt({self.program.files[fd][0]!r}), {key}{self._field(fd, 1)}, {into}, {self._field(fd, 2)})"
        if name in ("write", "rewrite"):
            fd = n.args[0].value
            record = self._field(fd, 1)
            if self.program.files[fd][4]:
                record = f"part({record}, num(1), {self._field(fd, 4)})"
            return f"file_{name}(txt({self.program.files[fd][0]!r}), {record}, {self._field(fd, 2)})"
        raise Unknown(f"{self.name}: condition {ast.unparse(n)[:120]}")

    def _field(self, fd: str, which: int) -> str:
        """The record (1), status (2), key (3) or length field (4) of a file."""
        name = self.program.files[fd][which]
        return self.field(self.layout.find(name), [], name) if name else "no_field()"

    # statements
    def paragraph(self, node) -> str:
        return "P_" + re.sub(r"^p_", "", node.id).upper()

    def call(self, n) -> list[str]:
        name = n.func.attr if isinstance(n.func, ast.Attribute) else n.func.id
        args, options = n.args, {k.arg: k.value for k in n.keywords}
        v = [None if isinstance(a, ast.Tuple) or name in ("perform", "set", "read", "find", "write", "rewrite", "open", "close") else self.value(a) for a in args]
        if name == "move":
            return [f"move_to({v[0]}, {t})" for t in v[1:]]
        if name in ("store", "add", "subtract"):
            return [f"{ {'store': 'store', 'add': 'add_to', 'subtract': 'subtract_from'}[name]}({v[0]}, {t})" for t in v[1:]]
        if name == "divide":
            return [f"divide({', '.join(v)})"]
        if name == "initialize":
            for a in args:
                if isinstance(a, ast.Subscript):
                    item = self.layout.find(self._path(a.slice)[0])
                    self.initialized[id(item)] = item
            return [f"initialize({t}, {'only' in options})" for t in v]
        if name == "set":
            item = self.layout.find(args[0].value, conditions=True)
            low = item.conditions[args[0].value.split(" OF ")[0]][0][0]
            return [f"move_to({self.literal(low)}, {self.field(item, [self.value(a) for a in args[1:]])})"]
        if name == "perform":
            first, last = self.paragraph(args[0]), self.paragraph(args[-1])
            return [f"if perform({first}, {last}) < 0:", "    return -1"]
        if name == "exec":
            return [f"exec_command({', '.join([self.field(self.layout.find('LG-ACT'), [], 'LG-ACT'), *v])})"]
        if name == "call":
            if args[0].value == "CSUTLDTC":
                return [f"call_date_check({', '.join(v[1:])})"]
            return [f"call_program({', '.join(v)})"]
        if name == "display":
            return [f"display_line({', '.join(v)})"]
        if name == "accept":
            return [f"accept({', '.join(v)})"]
        if name in ("read", "find", "write", "rewrite"):
            return [self.condition(n)]
        if name in ("open", "close"):
            fd = args[0].value
            extra = [self.literal(args[1].value)] if name == "open" else []
            return [f"file_{name}({', '.join([f'txt({self.program.files[fd][0]!r})', *extra, self._field(fd, 2)])})"]
        if name == "abend":
            return [f"abend({v[0]})" if v else "abend_no_code()", "return -1"]
        if name == "string_into":
            at = options.get("pointer")
            out = [f"string_from({v[0]}, {self.value(at)})" if at else f"string_begin({v[0]})"]
            out += [f"string_until({self.value(a.elts[0])}, {self.value(a.elts[1])})" if isinstance(a, ast.Tuple) else f"string_add({x})"
                    for a, x in zip(args[1:], v[1:])]
            return out + ([f"string_end({self.value(at)})"] if at else [])
        if name == "unstring":
            return [f"unstring_begin({v[0]}, {v[1]})", *(f"unstring_into({t})" for t in v[2:])]
        if name in ("replace", "tally"):
            out = ["inspect_begin()"]
            for a in args[1:]:
                first, second = a.elts
                out += [f"inspect_pair({self.value(first)}, {self.value(x)})" for x in (second.elts if isinstance(second, ast.List) else [second])]
            if name == "tally":
                return [*out, f"inspect_tally({v[0]})"]
            return [*out, f"inspect_replace_others({v[0]}, {self.value(options['others'])})" if options else f"inspect_replace({v[0]})"]
        if name == "convert":
            return [f"inspect_convert({', '.join(v)})"]
        raise Unknown(f"{self.name}: statement {ast.unparse(n)[:120]}")

    def block(self, body: list, after: int, pad: str) -> list[str]:
        out = []
        for s in body:
            out += [pad + l.strip() for l in self.lines[after:s.lineno - 1] if l.strip().startswith("#")]
            out += [pad + l for l in self.statement(s)]
            after = s.end_lineno
        return out or [pad + "pass"]

    def statement(self, s) -> list[str]:
        if isinstance(s, ast.Expr):
            return self.call(s.value)
        if isinstance(s, (ast.Pass, ast.Break)):
            return [ast.unparse(s)]
        if isinstance(s, ast.If):
            out = [f"if {self.condition(s.test)}:", *self.block(s.body, s.lineno, "    ")]
            if s.orelse:
                rest = self.block(s.orelse, s.body[-1].end_lineno, "    ")
                if len(s.orelse) == 1 and isinstance(s.orelse[0], ast.If) and not rest[0].strip().startswith("#"):
                    rest = [l[4:] for l in rest]
                    return [*out, "el" + rest[0], *rest[1:]]
                out += ["else:", *rest]
            return out
        if isinstance(s, ast.While):
            return [f"while {self.condition(s.test)}:", *self.block(s.body, s.lineno, "    ")]
        if isinstance(s, ast.Raise):
            return [f"return go_to({self.paragraph(s.exc.args[0])})" if isinstance(s.exc, ast.Call) else "return -1"]
        if isinstance(s, ast.For):  # for row in range(a, b): ... break ... else: ...
            i, (a, b) = s.target.id, (x.value for x in s.iter.args)
            body = [l.replace("break", "found = True\n    break") if l.strip() == "break" else l for l in self.block(s.body, s.lineno, "    ")]
            fixed = []
            for l in body:
                if l.strip().startswith("found = True"):
                    space = l[:len(l) - len(l.lstrip())]
                    fixed += [space + "found = True", space + "break"]
                else:
                    fixed.append(l)
            return [f"{i}: int = {a}", "found: bool = False", f"while {i} < {b}:", *fixed, f"    {i} = {i} + 1",
                    "if not found:", *self.block(s.orelse, s.body[-1].end_lineno, "    ")]
        raise Unknown(f"{self.name}: {type(s).__name__}")

    # the whole program
    def text(self) -> str:
        """The paragraphs, one function each. It answers 0 when it ended, -1 when the program did, or go_to(paragraph)."""
        out = []
        last = {f.name: f for f in self.tree.body if isinstance(f, ast.FunctionDef)}  # two paragraphs of one name are the same one
        for f in last.values():
            if f.name == "run":
                continue
            i = f.lineno - 1
            while self.lines[i - 1].startswith("#"):
                i -= 1
            out += [*self.lines[i:f.lineno - 1], f"def {f.name}() -> int:", *self.block(f.body, f.lineno, "    "), "    return 0", ""]
        return "\n".join(out)

    def data(self, order: list[str] | None = None) -> list[str]:
        """The table runner/rules.py reads (program_line), after text() has found the fields that are used."""
        from translations._machine import Machine
        for path in order or []:
            self.const(self.layout.find(path), path)
        records = self.layout.records
        number = {id(r): i for i, r in enumerate(records)}
        parts: list[tuple] = []

        def inside(at: int, it, target: int) -> None:  # the walk of _machine._initialize
            if it.kind != "G":
                self.const(it, it.name or "FILLER")
                parts.append((target, at, id(it)))
                return
            for c in it.children:
                if not c.redefines and (c.name or c.kind == "G"):
                    for k in range(c.times):
                        inside(at + c.offset - it.offset + k * c.size, c, target)

        for key, it in self.initialized.items():
            self.const(it)
            inside(0, it, key)
        out = []
        held = Machine(self.program, _Alone())
        for i, (r, copy) in enumerate(zip(records, held.layout.records)):
            base = next((number[id(x)] for x in records if x.name == r.redefines), 0) if r.redefines else 0
            kind = -2 if r.section == "LINKAGE" else -3 if r.redefines else SHARED[r.name] if r.external else -1
            size = max([r.size * r.times, 1, *(x.size * x.times for x in records if x.redefines and x.redefines == r.name)])
            out.append(f"R {kind} {size} {base}")
            if kind >= -1:
                raw = bytes(held.records[id(copy)][0])
                out += [f"V {i} {m.start()} {m[0].hex()}" for m in re.finditer(rb"[^ ](?:.{0,3}?[^ ])*", raw, re.S)]
        for _, _, it in sorted(self.items.values(), key=lambda x: x[0]):
            strides = ([t.size for t in it.strides] + [0, 0, 0])[:3]
            depends, base, each = -1, 0, 0
            if last := it.tail:
                depends, base, each = self.items[id(self.layout.find(last.depends))][0], last.offset - it.offset, last.size
            row = [it.kind, number[id(it.record)], it.offset, it.size, it.digits, it.scale, int(it.signed), int(it.just), *strides, depends, base, each]
            out.append(" ".join(["I", *map(str, row), *([it.pic] if it.kind == "E" else [])]))
        out += [f"N {self.items[t][0]} {at} {self.items[e][0]}" for t, at, e in parts]
        out += [f"U {number[id(self.layout.find(u))]}" for u in self.program.using]
        return out


class _Alone:
    """What a Machine needs of a session to fill its storage."""
    def __init__(self):
        self.external = {}

    def step(self) -> None:
        pass


# ── from the small part of Python to the other languages ──────────────────────

INT, BIG, BOOL, VAL, NONE, TEXT = "int", "big", "bool", "V", "None", "str"
ARRAYS = {"M": 8_000_000, "IT": 16 * 6000, "RC": 4 * 400, "PR": 12 * 8, "VL": 4 * 6000, "NL": 3 * 6000, "UL": 40, "EX": 16, "AV": 200}
CONSTANTS = {"MEM": 8_000_000, "RING0": 4_000_000, "STORE0": 2_100_000, "LINE0": 2_000_000}
INTS = ["RING", "STEPS", "CUR", "GOTSC", "STAT", "STSIZE", "STPOS", "UNAT", "UNSIZE", "UNSTOP", "PAIRS", "ARGS", "NAMEAT", "SHOWN", "WORDAT",
        "KEPT", "PROGS", "ITEMS", "RECS", "VALUES", "INITS", "USES", "STORED", "RCODE", "CALLEE"]
START = {"RING": CONSTANTS["RING0"], "ITEMS": 1}
GLOBALS = {*ARRAYS, *CONSTANTS, *INTS, "GOT", "GOTNEG", "V", "DATA", "PROGRAM"}
RESERVED_UPPER = {"NULL", "TRUE", "FALSE", "EOF"}
RESERVED = set("""abstract as async await auto base bool boolean break byte case catch char checked class const continue copy decimal default
delegate delete do double else enum event explicit export extends extern false final finally fixed float fn for foreach func function get go goto if
impl implicit import in instanceof int interface internal is len let lock long loop map match mod mut namespace native new nil null object
operator out override package params private protected pub public range readonly ref register return sbyte sealed select self set short signed
sizeof static strictfp string struct super switch synchronized template this throw throws trait transient true try type typeof uint ulong
unchecked union unsafe unsigned use using var virtual void volatile where while with yield main big printf div exit system index""".split())
OUTSIDE = {"to_int": ([BIG], INT), "fatal": ([TEXT], NONE), "txt": ([TEXT], VAL), "send_byte": ([INT], NONE), "send_flush": ([], NONE),
           "receive_byte": ([], INT), "paragraph": ([INT, INT], INT), "exec_command": ([VAL], NONE), "call_program": ([VAL], NONE),
           "display_line": ([], NONE)}
FIELD_TYPES = {"k": INT, "at": INT, "size": INT, "it": INT, "n": BIG, "sc": INT}


@lru_cache(maxsize=1)
def rules() -> ast.Module:
    return ast.parse((Path(__file__).parent / "rules.py").read_text(encoding="utf8"))


@lru_cache(maxsize=1)
def signatures() -> dict:
    kind = lambda a: NONE if a is None or isinstance(a, ast.Constant) else a.id
    return OUTSIDE | {f.name: ([kind(a.annotation) for a in f.args.args], kind(f.returns)) for f in rules().body if isinstance(f, ast.FunctionDef)}


def camel(name: str) -> str:
    head, *rest = [p for p in name.split("_") if p]
    return head + "".join(p[:1].upper() + p[1:] for p in rest)


def pascal(name: str) -> str:
    c = camel(name)
    return c[:1].upper() + c[1:]


class Writer:
    """One language. The defaults are those of the C family."""
    end, semi = "}", ";"
    types = {INT: "int", BIG: "big", BOOL: "bool", VAL: "V", NONE: "void"}
    indent = 1

    def __init__(self):
        self.local: dict[str, str] = {}
        self.own: set[str] = set()   # functions of the program itself

    # names
    def fname(self, name: str) -> str: return name
    def lname(self, name: str) -> str: return name + "_" if name in RESERVED else name
    def paragraph(self, name: str) -> str:
        return self.lname(name) if name not in signatures() else name + "_para"

    # pieces that differ
    def test(self, c: str) -> str: return f"({c})"
    def declare(self, name: str, kind: str, value: str) -> str: return f"{self.types[kind]} {name} = {value};"
    def head(self, name: str, args: list[tuple], kind: str) -> str:
        return f"static {self.types[kind]} {name}({', '.join(f'{self.types[k]} {n}' for n, k in args)}) {{"
    def to_big(self, code: str, literal: bool) -> str: return code
    def big_op(self, op: str, a: str, b: str) -> str: return f"{a} {'/' if op == '//' else op} {b}"
    def big_test(self, op: str, a: str, b: str) -> str: return f"{a} {op} {b}"
    def int_div(self, a: str, b: str) -> str: return f"{a} / {b}"
    def make(self, args: list[str]) -> str: return f"new V({', '.join(args)})"
    def get(self, array: str, i: str) -> str: return f"{array}[{i}]"
    def put(self, array: str, i: str, value: str) -> str: return f"{array}[{i}] = {value}"
    def global_get(self, name: str) -> str: return name
    def global_put(self, name: str, value: str) -> str: return f"{name} = {value}"
    def quote(self, s: str) -> str:
        return '"' + "".join({'"': '\\"', "\\": "\\\\", "\n": "\\n"}.get(c, c if " " <= c <= "~" else f"\\u{ord(c):04x}") for c in s) + '"'
    def variadic(self, name: str, fixed: list[str], rest: list[str]) -> str: return f"{self.fname(name)}({', '.join(fixed + rest)})"
    def not_(self, c: str) -> str: return f"!{c}"
    forever = "while (true)"
    short_if = True

    # expressions: (code, type, whether it needs no brackets)
    def expr(self, n) -> tuple[str, str, bool]:
        if isinstance(n, ast.Constant):
            if isinstance(n.value, bool):
                return str(n.value).lower(), BOOL, True
            return (self.quote(n.value), TEXT, True) if isinstance(n.value, str) else (str(n.value), INT, True)
        if isinstance(n, ast.Name):
            if n.id in self.local:
                return self.lname(n.id), self.local[n.id], True
            if n.id in ("GOT", "GOTNEG") or n.id in INTS:
                return self.global_get(n.id), {"GOT": BIG, "GOTNEG": BOOL}.get(n.id, INT), True
            return n.id, INT, True
        if isinstance(n, ast.Attribute):
            return f"{self.expr(n.value)[0]}.{n.attr}", FIELD_TYPES[n.attr], True
        if isinstance(n, ast.Subscript):
            return self.get(n.value.id, self.expr(n.slice)[0]), VAL if n.value.id == "AV" else INT, True
        if isinstance(n, ast.UnaryOp):
            if isinstance(n.op, ast.USub):
                return f"-{n.operand.value}", INT, True
            code, _, whole = self.expr(n.operand)
            return self.not_(code if whole else f"({code})"), BOOL, True
        if isinstance(n, ast.BoolOp):
            op = " && " if isinstance(n.op, ast.And) else " || "
            return op.join(self.atom(x) if isinstance(x, ast.BoolOp) else self.expr(x)[0] for x in n.values), BOOL, False
        if isinstance(n, ast.Compare):
            return self.compare(n)
        if isinstance(n, ast.BinOp):
            return self.binary(n)
        name = n.func.id
        if name == "V":
            return self.make([self.as_type(a, t) for a, t in zip(n.args, FIELD_TYPES.values())]), VAL, True
        if name in VARIADIC:
            args = [self.expr(a)[0] for a in n.args]
            return self.variadic(name, args[:VARIADIC[name]], args[VARIADIC[name]:]), NONE, True
        wants, gives = signatures()[name]
        if len(wants) != len(n.args):
            raise Unknown(f"{name} takes {len(wants)} values: {ast.unparse(n)[:120]}")
        return f"{self.fname(name)}({', '.join(self.as_type(a, t) for a, t in zip(n.args, wants))})", gives, True

    def atom(self, n) -> str:
        code, _, whole = self.expr(n)
        return code if whole else f"({code})"

    def as_type(self, n, want: str) -> str:
        code, kind, whole = self.expr(n)
        if want == BIG and kind == INT:
            return self.to_big(code, isinstance(n, (ast.Constant, ast.UnaryOp)) or _minus_one(n))
        if want != kind and want != TEXT:
            raise Unknown(f"{want} wanted, {kind} given: {ast.unparse(n)}")
        return code

    def compare(self, n):
        op = {ast.Eq: "==", ast.NotEq: "!=", ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">="}[type(n.ops[0])]
        a, b = n.left, n.comparators[0]
        if BIG in (self.expr(a)[1], self.expr(b)[1]):
            return self.big_test(op, self.side(a), self.side(b)), BOOL, False
        return f"{self.atom(a)} {op} {self.atom(b)}", BOOL, False

    def side(self, n) -> str:
        code = self.as_type(n, BIG)
        return code if self.expr(n)[2] or self.expr(n)[1] == INT and code != self.expr(n)[0] else f"({code})"

    def binary(self, n):
        op = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.FloorDiv: "//", ast.Mod: "%", ast.BitAnd: "&", ast.BitOr: "|"}[type(n.op)]
        if _minus_one(n):
            return f"-{n.right.value}", INT, True
        if BIG in (self.expr(n.left)[1], self.expr(n.right)[1]):
            return self.big_op(op, self.side(n.left), self.side(n.right)), BIG, self.big_atomic
        a, b = self.atom(n.left), self.atom(n.right)
        if op in "+-" and isinstance(n.left, ast.BinOp) and self.expr(n.left)[1] == INT:
            a = self.expr(n.left)[0]
        return (self.int_div(a, b) if op == "//" else f"{a} {op} {b}"), INT, op == "//" and self.div_atomic
    big_atomic = False
    div_atomic = False

    # statements
    def block(self, body: list, comments: "Comments | None", pad: int) -> list[str]:
        out, tab = [], "    " * pad
        for s in body:
            if comments:
                out += [tab + c for c in comments.before(s)]
            out += self.statement(s, comments, pad)
            if _ends(s):
                break
        return out

    def statement(self, s, comments, pad: int) -> list[str]:
        tab = "    " * pad
        if isinstance(s, (ast.Global, ast.Pass)) or isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant):
            return []
        if isinstance(s, ast.Expr):
            code, kind, _ = self.expr(s.value)
            return [f"{tab}{self.unused(code, kind)}{self.semi}"]
        if isinstance(s, ast.AnnAssign):
            kind = s.annotation.id
            value = self.as_type(s.value, kind)
            self.local[s.target.id] = kind
            return [f"{tab}{line}" for line in self.declare(self.lname(s.target.id), kind, value).split("\n")]
        if isinstance(s, ast.Assign):
            t = s.targets[0]
            if isinstance(t, ast.Subscript):
                value = self.as_type(s.value, VAL if t.value.id == "AV" else INT)
                return [f"{tab}{self.put(t.value.id, self.expr(t.slice)[0], value)}{self.semi}"]
            if t.id in self.local:
                return [f"{tab}{self.lname(t.id)} = {self.as_type(s.value, self.local[t.id])}{self.semi}"]
            kind = {"GOT": BIG, "GOTNEG": BOOL}.get(t.id, INT)
            return [f"{tab}{self.global_put(t.id, self.as_type(s.value, kind))}{self.semi}"]
        if isinstance(s, ast.Return):
            return [f"{tab}return{' ' + self.as_type(s.value, self.returns) if s.value else ''}{self.semi}"]
        if isinstance(s, ast.Break):
            return [f"{tab}break{self.semi}"]
        if isinstance(s, ast.While):
            forever = isinstance(s.test, ast.Constant)
            head = self.forever if forever else f"{self.while_} {self.test(self.expr(s.test)[0])}"
            return [f"{tab}{head} {{", *self.block(s.body, comments, pad + 1), f"{tab}{self.end}"]
        if isinstance(s, ast.If):
            head = f"if {self.test(self.expr(s.test)[0])}"
            if self.short_if and not s.orelse and len(s.body) == 1 and isinstance(s.body[0], (ast.Return, ast.Break)) \
                    and not (comments and comments.any(s.body[0])):
                return [f"{tab}{head} {self.block(s.body, comments, 0)[0]}"]
            out = [f"{tab}{head} {{", *self.block(s.body, comments, pad + 1)]
            if s.orelse:
                if len(s.orelse) == 1 and isinstance(s.orelse[0], ast.If) and not (comments and comments.any(s.orelse[0])):
                    short, self.short_if = self.short_if, False
                    rest = self.statement(s.orelse[0], comments, pad)
                    self.short_if = short
                    return [*out, f"{tab}}} else {rest[0].strip()}", *rest[1:]]
                out += [f"{tab}}} else {{", *self.block(s.orelse, comments, pad + 1)]
            return [*out, f"{tab}}}"]
        raise Unknown(ast.unparse(s)[:80])
    while_ = "while"

    def unused(self, code: str, kind: str) -> str: return code

    def function(self, f, comments, pad: int, name: str | None = None) -> list[str]:
        kind = lambda a: NONE if a is None or isinstance(a, ast.Constant) else a.id
        args = [(a.arg, kind(a.annotation)) for a in f.args.args]
        self.local, self.returns = dict(args), kind(f.returns)
        tab = "    " * pad
        doc = ast.get_docstring(f)
        out = [f"{tab}// {' '.join(l.split())}" for l in (doc or "").split("\n") if l.strip()] if not comments else [tab + c for c in comments.before(f)]
        out.append(tab + self.head(name or self.fname(f.name), [(self.lname(n), k) for n, k in args], self.returns))
        return [*out, *self.block(f.body, comments, pad + 1), f"{tab}}}", ""]

    # whole files
    def rules_body(self, pad: int) -> list[str]:
        return [l for f in rules().body if isinstance(f, ast.FunctionDef) for l in self.function(f, None, pad)]

    def program_body(self, low: Lower, text: str, pad: int) -> list[str]:
        tree, comments = ast.parse(text), Comments(text)
        return [l for f in tree.body for l in self.function(f, comments, pad, self.paragraph(f.name))]


def _minus_one(n) -> bool:
    return isinstance(n, ast.BinOp) and isinstance(n.op, ast.Sub) and isinstance(n.left, ast.Constant) and n.left.value == 0 and isinstance(n.right, ast.Constant)


def _ends(s) -> bool:
    """Nothing after this statement of a block can run."""
    if isinstance(s, (ast.Return, ast.Break)):
        return True
    if isinstance(s, ast.If):
        return bool(s.orelse) and any(map(_ends, s.body)) and any(map(_ends, s.orelse))
    return isinstance(s, ast.While) and isinstance(s.test, ast.Constant) and s.test.value is True \
        and not any(isinstance(x, ast.Break) for x in ast.walk(s))


class Comments:
    """The comments of a source, each given out once, before the statement it stands above."""
    def __init__(self, text: str):
        self.lines = {i: l.strip()[1:].strip() for i, l in enumerate(text.split("\n"), 1) if l.strip().startswith("#")}

    def _above(self, s) -> list[int]:
        n, out = s.lineno - 1, []
        while n in self.lines:
            out.insert(0, n)
            n -= 1
        return out

    def any(self, s) -> bool:
        return bool(self._above(s))

    def before(self, s) -> list[str]:
        return [f"// {self.lines[n]}" for n in self._above(s)]


HEAD = """// {name} translation of {title}
// Written by rule by runner/polyglot.py, not by hand and not by an AI: one function per paragraph, one statement per statement.
// {rules} holds what the statements do. The commands to CICS, DB2, IMS and MQ go to LegacyGuard's stand-in for them,
// the same one the original runs on. A paragraph answers 0 when it ended, -1 when the program did, or where it goes on."""


def _pic(it) -> str:
    use = {"B": " COMP", "N": " COMP-5", "P": " COMP-3"}.get(it.kind, "")
    return f"{it.level:02} {it.name or 'FILLER'}" + (f" PIC {it.pic}{use}" if it.kind != "G" else "") + (f" OCCURS {it.times}" if it.times > 1 else "")


class Parts:
    """A lowered program, ready for any language."""
    def __init__(self, name: str, source: str):
        self.name, self.low = name, Lower(name, source)
        self.id = self.low.program.name.ljust(8)
        self.text = self.low.text()
        named = len(self.low.items)  # data() adds the ones only an INITIALIZE touches
        self.data = self.low.data()
        self.fields = [(n, i, _pic(it)) for i, n, it in sorted(self.low.items.values(), key=lambda x: x[0]) if i < named]
        listed = self.low.paragraphs
        self.paragraphs = [("P_" + re.sub(r"^p_", "", p).upper() + (f"_{i}" if p in listed[i + 1:] else ""), i, p) for i, p in enumerate(listed)]
        self.title = self.low.title.split(" translation of ", 1)[-1]


def driver_data() -> list[str]:
    """The table of the driver the original runs under (LGDRV): its fields in the order runner/rules.py counts on."""
    from translations._machine import DRIVER
    low = Lower.__new__(Lower)
    from translations import _machine
    low.name, low.program, low.layout = "LGDRV", _machine.Program("LGDRV", DRIVER, []), _machine.layout(DRIVER)
    low.items, low.initialized, low.taken = {}, {}, set()
    return low.data(["LG-VERB", "LG-PGM", "LG-AREA", "EIBCALEN", "EIBAID", "EIBTRNID", "EIBDATE", "EIBTIME", "LG-RC", "LG-PCB1", "LG-PCB2",
                     "LG-PCB3", "LG-NEXT"])


@lru_cache(maxsize=80)
def python_of(name: str) -> Path:
    """The Python it starts from. by_rule holds it for the programs whose own Python translation is by hand."""
    path = ROOT / "translations" / "by_rule" / f"{name}.py"
    return path if path.exists() else ROOT / "translations" / f"{name}.py"


def parts(name: str) -> Parts:
    """name: cosgn00c, or cosgn00c_bug for the one with the planted bug."""
    source = python_of(name).read_text(encoding="utf8")
    if name.endswith("_bug"):
        from translations import planted
        call = next(n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "planted")
        source = planted(*map(ast.literal_eval, call.args))
    return Parts(name, source)


# ── the languages ─────────────────────────────────────────────────────────────

class C(Writer):
    ext, rules_file, main_file, name = "c", "rules.h", "main.c", "C"
    build = ["gcc", "-std=gnu11", "-O1", "-static", "-w", "-o", "{out}/prog"]
    types = Writer.types | {TEXT: "const char *"}

    def quote(self, s):
        return '"' + "".join({'"': '\\"', "\\": "\\\\"}.get(c, c if " " <= c <= "~" else f"\\{ord(c):03o}") for c in s) + '"'

    def make(self, args): return f"(V){{{', '.join(args)}}}"
    def variadic(self, name, fixed, rest): return f"{name}({', '.join(fixed + [f'(V[]){{{chr(44).join(rest)}}}'.replace(',f(', ', f('), str(len(rest))])})"

    def head(self, name, args, kind):
        return f"{self.static}{self.types[kind]} {name}({', '.join(f'{self.types[k]} {n}' for n, k in args) or 'void'}) {{"
    static = ""

    def prototypes(self) -> list[str]:
        return [self.head(f.name, [(self.lname(a.arg), a.annotation.id) for a in f.args.args],
                          f.returns.id if isinstance(f.returns, ast.Name) else NONE)[:-2] + ";" for f in rules().body if isinstance(f, ast.FunctionDef)]

    def files(self, programs):
        globals_ = [f"{'unsigned char' if a == 'M' else 'V' if a == 'AV' else 'int'} {a}[{n}];" for a, n in ARRAYS.items()]
        globals_ += [f"int {n} = {START.get(n, 0)};" for n in INTS] + ["big GOT = 0;", "bool GOTNEG = false;"]
        head = [f"// COBOL's rules in {self.name}, written out from runner/rules.py.", "#pragma once", "#include <stdbool.h>", "#include <stddef.h>", "",
                "typedef __int128 big;", "typedef struct { int k, at, size, it; big n; int sc; } V;",
                "typedef struct { const char *file, *name; const char *const *data; int paragraphs; int (*run)(int); } Program;",
                *(f"#define {k} {v}" for k, v in CONSTANTS.items()), "#define txt(s) txt_of(s, sizeof(s) - 1)", "",
                "V txt_of(const char *s, size_t size);", "void exec_command(V act, V args[], int count);",
                "void call_program(V name, V args[], int count);", "void display_line(V args[], int count);", *self.prototypes()]
        body = [f"#include \"{self.rules_file}\"", "#include <stdio.h>", "#include <stdlib.h>", "#include <string.h>", "#include <unistd.h>", "", *globals_, "", C_PRELUDE,
                *self.rules_body(0)]
        main = [f"#include \"{self.rules_file}\"", *(f"extern const Program {p.name}_program;" for p in programs),
                "const Program *const PROGRAMS[] = {" + ", ".join(f"&{p.name}_program" for p in programs) + ", NULL};",
                "const char *const DRIVER[] = {", *(f"    {self.quote(l)}," for l in driver_data()), "    NULL};"]
        return {self.rules_file: "\n".join(head) + "\n", f"rules.{self.ext}": "\n".join(body) + "\n", self.main_file: "\n".join(main) + "\n",
                **{f"{p.name}.{self.ext}": self.program(p) for p in programs}}

    def program(self, p: Parts) -> str:
        self.static = "static "
        try:
            body = self.program_body(p.low, p.text, 0)
        finally:
            self.static = ""
        return "\n".join([HEAD.format(name=self.name, title=p.title, rules=f"rules.{self.ext}"), f"#include \"{self.rules_file}\"", "",
                          "// the fields it uses, by their row in the table at the end", "enum {",
                          *(f"    {n} = {i},  // {pic}" for n, i, pic in p.fields), *(f"    {n} = {i}," for n, i, _ in p.paragraphs), "};", "", *body,
                          "static int run(int paragraph) {", "    switch (paragraph) {",
                          *(f"        case {n}: return {self.paragraph(fn)}();" for n, _, fn in p.paragraphs), "    }", "    return -1;", "}", "",
                          "// storage: records (R), their first values (V), fields (I), what INITIALIZE sets (N) and parameters (U)",
                          "static const char *const DATA[] = {", *(f"    {self.quote(l)}," for l in p.data), "    NULL};",
                          f"const Program {p.name}_program = {{\"{p.name}\", \"{p.id}\", DATA, {len(p.paragraphs)}, run}};", ""])


C_PRELUDE = r"""static const Program *LOADED[8];
extern const Program *const PROGRAMS[];
extern const char *const DRIVER[];

static unsigned char SENT[1 << 16], GOTTEN[1 << 16];
static int sent, gotten, taken;

void fatal(const char *why) { fprintf(stderr, "%s\n", why); exit(1); }
int to_int(big n) { return n > 2147483647 ? 2147483647 : n < -2147483647 ? -2147483647 : (int)n; }
V txt_of(const char *s, size_t size) { int at = alloc((int)size); memcpy(M + at, s, size); return text_at(at, (int)size); }
void send_flush(void) {
    for (int at = 0, n; at < sent; at += n) if ((n = (int)write(1, SENT + at, sent - at)) <= 0) exit(1);
    sent = 0;
}
void send_byte(int b) { if (sent == sizeof SENT) send_flush(); SENT[sent++] = (unsigned char)b; }
int receive_byte(void) {
    if (taken == gotten) { gotten = (int)read(0, GOTTEN, sizeof GOTTEN); taken = 0; if (gotten <= 0) exit(0); }
    return GOTTEN[taken++];
}
int paragraph(int program, int i) { return LOADED[program]->run(i); }
void exec_command(V act, V args[], int count) { call_begin(txt("LGEXEC")); for (int i = 0; i < count; i++) call_arg(args[i]); call_exec(act); }
void call_program(V name, V args[], int count) { call_name(name); for (int i = 0; i < count; i++) call_arg(args[i]); call_go(); }
void display_line(V args[], int count) { for (int i = 0; i < count; i++) display(args[i]); display_end(); }
static void load(const char *name, const char *const *data, int paragraphs) {
    program_begin(paragraphs, txt_of(name, 8));
    for (; *data; data++) program_line(txt_of(*data, strlen(*data)));
    program_end();
}
int main(int argc, char **argv) {
    begin();
    load("LGDRV   ", DRIVER, 0);
    for (int a = 1; a < argc; a++) {  // the program, and those it calls
        for (int i = 0; PROGRAMS[i]; i++) if (!strcmp(PROGRAMS[i]->file, argv[a])) LOADED[a] = PROGRAMS[i];
        if (!LOADED[a]) fatal("no such program");
        load(LOADED[a]->name, LOADED[a]->data, LOADED[a]->paragraphs);
    }
    serve();
}
"""


class Cpp(C):
    ext, rules_file, main_file, name = "cpp", "rules.hpp", "main.cpp", "C++"
    build = ["g++", "-std=gnu++17", "-O1", "-static", "-w", "-o", "{out}/prog"]
    types = Writer.types | {TEXT: "std::string_view"}

    def make(self, args): return f"V{{{', '.join(args)}}}"
    def variadic(self, name, fixed, rest): return f"{name}({', '.join([*fixed, '{' + ', '.join(rest) + '}'])})"
    def head(self, name, args, kind): return f"{self.static}{self.types[kind]} {name}({', '.join(f'{self.types[k]} {n}' for n, k in args)}) {{"

    def quote(self, s):
        return super().quote(s) + ("sv" if "\0" in s else "")

    def files(self, programs):
        globals_ = [f"{'unsigned char' if a == 'M' else 'V' if a == 'AV' else 'int'} {a}[{n}];" for a, n in ARRAYS.items()]
        globals_ += [f"int {n} = {START.get(n, 0)};" for n in INTS] + ["big GOT = 0;", "bool GOTNEG = false;"]
        head = ["// COBOL's rules in C++, written out from runner/rules.py.", "#pragma once", "#include <initializer_list>", "#include <string_view>",
                "#include <vector>", "", "using namespace std::string_view_literals;", "", "namespace cobol {", "using big = __int128;",
                "struct V { int k, at, size, it; big n; int sc; };",
                "struct Program { std::string_view file, name; std::vector<std::string_view> data; int paragraphs; int (*run)(int); };",
                *(f"constexpr int {k} = {v};" for k, v in CONSTANTS.items()), "", "V txt(std::string_view s);",
                "void exec_command(V act, std::initializer_list<V> args);", "void call_program(V name, std::initializer_list<V> args);",
                "void display_line(std::initializer_list<V> args);", *self.prototypes(), "}"]
        body = ["#include \"rules.hpp\"", "#include <cstdio>", "#include <cstdlib>", "#include <cstring>", "#include <unistd.h>", "", "namespace cobol {",
                *globals_, "", CPP_PRELUDE, *self.rules_body(0), "}", CPP_MAIN]
        main = ["#include \"rules.hpp\"", *(f"namespace {p.name} {{ extern const cobol::Program program; }}" for p in programs), "namespace cobol {",
                "extern const std::vector<const Program *> PROGRAMS, DUMMY;", "extern const std::vector<std::string_view> DRIVER;",
                "const std::vector<const Program *> PROGRAMS = {" + ", ".join(f"&{p.name}::program" for p in programs) + "};",
                "const std::vector<std::string_view> DRIVER = {", *(f"    {self.quote(l)}," for l in driver_data()), "};", "}"]
        return {"rules.hpp": "\n".join(head).replace("PROGRAMS, DUMMY", "PROGRAMS") + "\n", "rules.cpp": "\n".join(body) + "\n",
                "main.cpp": "\n".join(main).replace("PROGRAMS, DUMMY", "PROGRAMS") + "\n", **{f"{p.name}.cpp": self.program(p) for p in programs}}

    def program(self, p):
        return "\n".join([HEAD.format(name="C++", title=p.title, rules="rules.cpp"), "#include \"rules.hpp\"", "", f"namespace {p.name} {{",
                          "using namespace cobol;", "", "// the fields it uses, by their row in the table at the end", "enum {",
                          *(f"    {n} = {i},  // {pic}" for n, i, pic in p.fields), *(f"    {n} = {i}," for n, i, _ in p.paragraphs), "};", "",
                          *self.cpp_body(p), "static int run(int paragraph) {", "    switch (paragraph) {",
                          *(f"        case {n}: return {self.paragraph(fn)}();" for n, _, fn in p.paragraphs), "    }", "    return -1;", "}", "",
                          "// storage: records (R), their first values (V), fields (I), what INITIALIZE sets (N) and parameters (U)",
                          "extern const Program program;", f"const Program program = {{\"{p.name}\", \"{p.id}\", {{", *(f"    {self.quote(l)}," for l in p.data),
                          f"}}, {len(p.paragraphs)}, run}};", "}", ""])

    def cpp_body(self, p):
        self.static = "static "
        try:
            return self.program_body(p.low, p.text, 0)
        finally:
            self.static = ""


CPP_PRELUDE = r"""static const Program *LOADED[8];
extern const std::vector<const Program *> PROGRAMS;
extern const std::vector<std::string_view> DRIVER;

static unsigned char SENT[1 << 16], GOTTEN[1 << 16];
static int sent, gotten, taken;

void fatal(std::string_view why) { std::fprintf(stderr, "%.*s\n", (int)why.size(), why.data()); std::exit(1); }
int to_int(big n) { return n > 2147483647 ? 2147483647 : n < -2147483647 ? -2147483647 : (int)n; }
V txt(std::string_view s) { int at = alloc((int)s.size()); std::memcpy(M + at, s.data(), s.size()); return text_at(at, (int)s.size()); }
void send_flush() {
    for (int at = 0, n; at < sent; at += n) if ((n = (int)::write(1, SENT + at, sent - at)) <= 0) std::exit(1);
    sent = 0;
}
void send_byte(int b) { if (sent == sizeof SENT) send_flush(); SENT[sent++] = (unsigned char)b; }
int receive_byte() {
    if (taken == gotten) { gotten = (int)::read(0, GOTTEN, sizeof GOTTEN); taken = 0; if (gotten <= 0) std::exit(0); }
    return GOTTEN[taken++];
}
int paragraph(int program, int i) { return LOADED[program]->run(i); }
void exec_command(V act, std::initializer_list<V> args) { call_begin(txt("LGEXEC")); for (const V &a : args) call_arg(a); call_exec(act); }
void call_program(V name, std::initializer_list<V> args) { call_name(name); for (const V &a : args) call_arg(a); call_go(); }
void display_line(std::initializer_list<V> args) { for (const V &a : args) display(a); display_end(); }
void load(std::string_view name, const std::vector<std::string_view> &data, int paragraphs) {
    program_begin(paragraphs, txt(name));
    for (auto line : data) program_line(txt(line));
    program_end();
}
"""
CPP_MAIN = r"""int main(int argc, char **argv) {
    using namespace cobol;
    begin();
    load("LGDRV   ", DRIVER, 0);
    for (int a = 1; a < argc; a++) {  // the program, and those it calls
        for (auto p : PROGRAMS) if (p->file == argv[a]) LOADED[a] = p;
        if (!LOADED[a]) fatal("no such program");
        load(LOADED[a]->name, LOADED[a]->data, LOADED[a]->paragraphs);
    }
    serve();
}
"""


class Java(Writer):
    ext, name = "java", "Java"
    build = ["javac", "-nowarn", "-d", "{out}"]
    types = Writer.types | {BIG: "BigInteger", BOOL: "boolean", TEXT: "String"}
    big_atomic = True

    def fname(self, name): return camel(name)
    def lname(self, name): return camel(name) + ("_" if name in RESERVED else "")
    def paragraph(self, name): return self.lname(name) if name not in signatures() else camel(name) + "Para"
    def to_big(self, code, literal): return {"0": "BigInteger.ZERO", "1": "BigInteger.ONE"}.get(code, f"big({code})")
    def big_op(self, op, a, b): return f"{a}.{ {'+': 'add', '-': 'subtract', '*': 'multiply', '//': 'divide', '%': 'remainder'}[op]}({b})"
    def big_test(self, op, a, b): return f"{a}.compareTo({b}) {op} 0"
    def get(self, array, i): return f"(M[{i}] & 255)" if array == "M" else f"{array}[{i}]"
    def put(self, array, i, value): return f"M[{i}] = (byte) ({value})" if array == "M" else f"{array}[{i}] = {value}"

    def files(self, programs):
        globals_ = [f"static final {'byte' if a == 'M' else 'V' if a == 'AV' else 'int'}[] {a} = new {'byte' if a == 'M' else 'V' if a == 'AV' else 'int'}[{n}];"
                    for a, n in ARRAYS.items()]
        globals_ += [f"static final int {k} = {v};" for k, v in CONSTANTS.items()]
        globals_ += [f"static int {n} = {START.get(n, 0)};" for n in INTS] + ["static BigInteger GOT = BigInteger.ZERO;", "static boolean GOTNEG = false;"]
        rules_ = ["package legacy;", "", "import java.io.IOException;", "import java.math.BigInteger;", "import java.util.Map;", "import java.util.function.IntUnaryOperator;",
                  "", "// COBOL's rules in Java, written out from runner/rules.py.", "final class Rules {", *("    " + g for g in globals_), "",
                  JAVA_PRELUDE, *self.rules_body(1), "}", ""]
        main = ["package legacy;", "", "import java.util.Map;", "", "final class Programs {", "    static final Map<String, Rules.Program> ALL = Map.ofEntries("]
        main.append(",\n".join(f"        Map.entry(\"{p.name}\", new Rules.Program(\"{p.id}\", () -> {pascal(p.name)}.DATA, {len(p.paragraphs)}, i -> {pascal(p.name)}.run(i)))" for p in programs) + ");")
        main += ["    static final String[] DRIVER = {", *(f"        {self.quote(l)}," for l in driver_data()), "    };", "}", ""]
        return {"Rules.java": "\n".join(rules_), "Programs.java": "\n".join(main), **{f"{pascal(p.name)}.java": self.program(p) for p in programs}}

    def program(self, p):
        return "\n".join([HEAD.format(name="Java", title=p.title, rules="Rules.java"), "package legacy;", "", "import static legacy.Rules.*;", "",
                          f"final class {pascal(p.name)} {{", "    // the fields it uses, by their row in the table at the end",
                          *(f"    static final int {n} = {i}; // {pic}" for n, i, pic in p.fields),
                          *(f"    static final int {n} = {i};" for n, i, _ in p.paragraphs), "", *self.program_body(p.low, p.text, 1),
                          "    static int run(int paragraph) {", "        return switch (paragraph) {",
                          *(f"            case {n} -> {self.paragraph(fn)}();" for n, _, fn in p.paragraphs), "            default -> -1;", "        };", "    }", "",
                          "    // storage: records (R), their first values (V), fields (I), what INITIALIZE sets (N) and parameters (U)",
                          "    static final String[] DATA = {", *(f"        {self.quote(l)}," for l in p.data), "    };", "}", ""])


JAVA_PRELUDE = r"""    record V(int k, int at, int size, int it, BigInteger n, int sc) {}
    record Program(String name, java.util.function.Supplier<String[]> data, int paragraphs, IntUnaryOperator run) {}

    static final Program[] LOADED = new Program[8];
    static final byte[] SENT = new byte[1 << 16], GOTTEN = new byte[1 << 16];
    static int sent, gotten, taken;
    static final BigInteger[] SMALL = new BigInteger[1024];

    static BigInteger big(int n) {
        if (n < 0 || n >= SMALL.length) return BigInteger.valueOf(n);
        if (SMALL[n] == null) SMALL[n] = BigInteger.valueOf(n);
        return SMALL[n];
    }

    static void fatal(String why) { throw new IllegalStateException(why); }

    static int toInt(BigInteger n) { return n.bitLength() > 31 ? (n.signum() < 0 ? -Integer.MAX_VALUE : Integer.MAX_VALUE) : n.intValue(); }

    static V txt(String s) {
        int at = alloc(s.length());
        for (int i = 0; i < s.length(); i++) M[at + i] = (byte) s.charAt(i);
        return textAt(at, s.length());
    }

    static void sendFlush() {
        System.out.write(SENT, 0, sent);
        System.out.flush();
        sent = 0;
    }

    static void sendByte(int b) {
        if (sent == SENT.length) sendFlush();
        SENT[sent++] = (byte) b;
    }

    static int receiveByte() {
        try {
            if (taken == gotten) {
                gotten = System.in.read(GOTTEN);
                taken = 0;
                if (gotten <= 0) System.exit(0);
            }
        } catch (IOException e) {
            System.exit(1);
        }
        return GOTTEN[taken++] & 255;
    }

    static int paragraph(int program, int i) { return LOADED[program].run().applyAsInt(i); }

    static void execCommand(V act, V... args) {
        callBegin(txt("LGEXEC"));
        for (V a : args) callArg(a);
        callExec(act);
    }

    static void callProgram(V name, V... args) {
        callName(name);
        for (V a : args) callArg(a);
        callGo();
    }

    static void displayLine(V... args) {
        for (V a : args) display(a);
        displayEnd();
    }

    static void load(String name, String[] data, int paragraphs) {
        programBegin(paragraphs, txt(name));
        for (String line : data) programLine(txt(line));
        programEnd();
    }

    public static void main(String[] args) {
        begin();
        load("LGDRV   ", Programs.DRIVER, 0);
        for (int a = 0; a < args.length; a++) { // the program, and those it calls
            Program p = LOADED[a + 1] = Programs.ALL.get(args[a]);
            load(p.name(), p.data().get(), p.paragraphs());
        }
        serve();
    }
"""


class CSharp(Writer):
    ext, name = "cs", "C#"
    build = ["dotnet", "build", "-c", "Release", "-o", "{out}/app", "-nologo", "-v", "q"]
    types = Writer.types | {BIG: "Int128", TEXT: "string"}

    def fname(self, name): return pascal(name)
    def lname(self, name): return camel(name) + ("_" if name in RESERVED else "")
    def paragraph(self, name): return pascal(name) + ("Para" if name in signatures() else "")
    def head(self, name, args, kind): return self.access + super().head(name, args, kind)
    access = ""
    def put(self, array, i, value): return f"M[{i}] = (byte)({value})" if array == "M" else f"{array}[{i}] = {value}"

    def files(self, programs):
        kind = lambda a: "byte" if a == "M" else "V" if a == "AV" else "int"
        globals_ = [f"public static readonly {kind(a)}[] {a} = new {kind(a)}[{n}];" for a, n in ARRAYS.items()]
        globals_ += [f"public const int {k} = {v};" for k, v in CONSTANTS.items()]
        globals_ += [f"public static int {n} = {START.get(n, 0)};" for n in INTS] + ["public static Int128 GOT = 0;", "public static bool GOTNEG = false;"]
        self.access = "public "
        body = self.rules_body(1)
        self.access = ""
        rules_ = ["namespace Legacy;", "", "public readonly record struct V(int k, int at, int size, int it, Int128 n, int sc);",
                  "public sealed record Program(string Name, Func<string[]> Data, int Paragraphs, Func<int, int> Run);", "", "// COBOL's rules in C#, written out from runner/rules.py.",
                  "public static class Rules {", *("    " + g for g in globals_), "", CS_PRELUDE, *body, "}", ""]
        main = ["namespace Legacy;", "", "public static class Programs {", "    public static readonly Dictionary<string, Program> All = new() {",
                *(f"        [\"{p.name}\"] = new(\"{p.id}\", () => {pascal(p.name)}.DATA, {len(p.paragraphs)}, {pascal(p.name)}.Run)," for p in programs), "    };",
                "    public static readonly string[] Driver = {", *(f"        {self.quote(l)}," for l in driver_data()), "    };", "}", ""]
        return {"Rules.cs": "\n".join(rules_), "Programs.cs": "\n".join(main), "Legacy.csproj": CSPROJ, **{f"{pascal(p.name)}.cs": self.program(p) for p in programs}}

    def program(self, p):
        return "\n".join([HEAD.format(name="C#", title=p.title, rules="Rules.cs"), "using static Legacy.Rules;", "", "namespace Legacy;", "",
                          f"public static class {pascal(p.name)} {{", "    // the fields it uses, by their row in the table at the end",
                          *(f"    const int {n} = {i}; // {pic}" for n, i, pic in p.fields), *(f"    const int {n} = {i};" for n, i, _ in p.paragraphs), "",
                          *self.program_body(p.low, p.text, 1), "    public static int Run(int paragraph) => paragraph switch {",
                          *(f"        {n} => {self.paragraph(fn)}()," for n, _, fn in p.paragraphs), "        _ => -1,", "    };", "",
                          "    // storage: records (R), their first values (V), fields (I), what INITIALIZE sets (N) and parameters (U)",
                          "    public static readonly string[] DATA = {", *(f"        {self.quote(l)}," for l in p.data), "    };", "}", ""])


CSPROJ = """<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <OutputType>Exe</OutputType>
    <TargetFramework>net10.0</TargetFramework>
    <ImplicitUsings>enable</ImplicitUsings>
    <NoWarn>$(NoWarn);CS0162;CS0219;CS0168;CS8981</NoWarn>
    <InvariantGlobalization>true</InvariantGlobalization>
    <SatelliteResourceLanguages>en</SatelliteResourceLanguages>
    <TieredPGO>false</TieredPGO>
    <UseAppHost>false</UseAppHost>
  </PropertyGroup>
</Project>
"""
CS_PRELUDE = r"""    static readonly Program[] loaded = new Program[8];
    static readonly byte[] SENT = new byte[1 << 16], GOTTEN = new byte[1 << 16];
    static int sent, gotten, taken;
    static readonly Stream input = Console.OpenStandardInput(), output = Console.OpenStandardOutput();

    public static void Fatal(string why) { Console.Error.WriteLine(why); Environment.Exit(1); }
    public static int ToInt(Int128 n) => n > int.MaxValue ? int.MaxValue : n < -int.MaxValue ? -int.MaxValue : (int)n;

    public static V Txt(string s) {
        int at = Alloc(s.Length);
        for (int i = 0; i < s.Length; i++) M[at + i] = (byte)s[i];
        return TextAt(at, s.Length);
    }

    public static void SendFlush() { output.Write(SENT, 0, sent); output.Flush(); sent = 0; }
    public static void SendByte(int b) { if (sent == SENT.Length) SendFlush(); SENT[sent++] = (byte)b; }

    public static int ReceiveByte() {
        if (taken == gotten) { gotten = input.Read(GOTTEN, 0, GOTTEN.Length); taken = 0; if (gotten <= 0) Environment.Exit(0); }
        return GOTTEN[taken++];
    }

    public static int Paragraph(int which, int i) => loaded[which].Run(i);
    public static void ExecCommand(V act, params V[] args) { CallBegin(Txt("LGEXEC")); foreach (var a in args) CallArg(a); CallExec(act); }
    public static void CallProgram(V name, params V[] args) { CallName(name); foreach (var a in args) CallArg(a); CallGo(); }
    public static void DisplayLine(params V[] args) { foreach (var a in args) Display(a); DisplayEnd(); }

    static void Load(string name, string[] data, int paragraphs) {
        ProgramBegin(paragraphs, Txt(name));
        foreach (var line in data) ProgramLine(Txt(line));
        ProgramEnd();
    }

    public static void Main(string[] args) {
        Begin();
        Load("LGDRV   ", Programs.Driver, 0);
        for (int a = 0; a < args.Length; a++) { // the program, and those it calls
            var p = loaded[a + 1] = Programs.All[args[a]];
            Load(p.Name, p.Data(), p.Paragraphs);
        }
        Serve();
    }
"""


class TypeScript(Writer):
    ext, name = "ts", "TypeScript"
    build = None
    types = {INT: "number", BIG: "bigint", BOOL: "boolean", VAL: "V", NONE: "void", TEXT: "string"}
    semi = ""
    div_atomic = True

    def fname(self, name): return camel(name)
    def lname(self, name): return camel(name) + ("_" if name in RESERVED else "")
    def paragraph(self, name): return self.lname(name) if name not in signatures() else camel(name) + "Para"
    def declare(self, name, kind, value): return f"let {name}: {self.types[kind]} = {value}"
    def head(self, name, args, kind):
        return f"{self.export}function {name}({', '.join(f'{n}: {self.types[k]}' for n, k in args)}): {self.types[kind]} {{"
    export = ""
    def to_big(self, code, literal): return code + "n" if literal else f"BigInt({code})"
    def int_div(self, a, b): return f"Math.trunc({a} / {b})"
    def big_test(self, op, a, b): return super().big_test({"==": "===", "!=": "!=="}.get(op, op), a, b)

    def files(self, programs):
        array = lambda a: "Uint8Array" if a == "M" else "Int32Array"
        globals_ = [f"const {a}{': V[] = []' if a == 'AV' else f' = new {array(a)}({n})'}" for a, n in ARRAYS.items()]
        globals_ += [f"const {k} = {v}" for k, v in CONSTANTS.items()] + [f"let {n} = {START.get(n, 0)}" for n in INTS] + ["let GOT = 0n", "let GOTNEG = false"]
        self.export = "export "
        body = self.rules_body(0)
        self.export = ""
        rules_ = ["// COBOL's rules in TypeScript, written out from runner/rules.py.", 'import { readSync, writeSync } from "node:fs"', "", *globals_, "", TS_PRELUDE, *body]
        main = ['import { start } from "./rules.ts"', "", "const DRIVER = [", *(f"  {self.quote(l)}," for l in driver_data()), "]",
                "// the program, and those it calls", "start(DRIVER, await Promise.all(process.argv.slice(2).map(name => import(`./${name}.ts`))))", ""]
        return {"rules.ts": "\n".join(rules_) + "\n", "main.ts": "\n".join(main), "package.json": '{"type": "module"}\n', **{f"{p.name}.ts": self.program(p) for p in programs}}

    def program(self, p):
        body = self.program_body(p.low, p.text, 0)
        used = set(re.findall(r"\b([a-z]\w*)\(", "\n".join(body)))
        names = [n for n in sorted(map(camel, signatures())) if n in used and n not in {self.paragraph(x) for _, _, x in p.paragraphs}]
        return "\n".join([HEAD.format(name="TypeScript", title=p.title, rules="rules.ts"), f"import {{ {', '.join(names)} }} from \"./rules.ts\"", "",
                          "// the fields it uses, by their row in the table at the end", *(f"const {n} = {i} // {pic}" for n, i, pic in p.fields),
                          *(f"const {n} = {i}" for n, i, _ in p.paragraphs), "", *body,
                          f"const PARAGRAPHS = [{', '.join(self.paragraph(fn) for _, _, fn in p.paragraphs)}]",
                          f"export const name = \"{p.id}\"", "export const paragraphs = PARAGRAPHS.length", "export const run = (paragraph: number): number => PARAGRAPHS[paragraph]()", "",
                          "// storage: records (R), their first values (V), fields (I), what INITIALIZE sets (N) and parameters (U)",
                          "export const DATA = [", *(f"  {self.quote(l)}," for l in p.data), "]", ""])


TS_PRELUDE = r"""export class V {
  k: number
  at: number
  size: number
  it: number
  n: bigint
  sc: number
  constructor(k: number, at: number, size: number, it: number, n: bigint, sc: number) {
    this.k = k
    this.at = at
    this.size = size
    this.it = it
    this.n = n
    this.sc = sc
  }
}

const SENT = new Uint8Array(1 << 16), GOTTEN = new Uint8Array(1 << 16)
let sent = 0, gotten = 0, taken = 0
type Program = { name: string; DATA: string[]; paragraphs: number; run: (paragraph: number) => number }
let loaded: Program[] = []

export function fatal(why: string): void {
  console.error(why)
  process.exit(1)
}
export const toInt = (n: bigint): number => Math.max(-2147483647, Math.min(2147483647, Number(n)))
export function txt(s: string): V {
  const at = alloc(s.length)
  for (let i = 0; i < s.length; i++) M[at + i] = s.charCodeAt(i)
  return textAt(at, s.length)
}
export function sendFlush(): void {
  for (let at = 0; at < sent; ) at += writeSync(1, SENT, at, sent - at)
  sent = 0
}
export function sendByte(b: number): void {
  if (sent === SENT.length) sendFlush()
  SENT[sent++] = b
}
export function receiveByte(): number {
  if (taken === gotten) {
    gotten = readSync(0, GOTTEN)
    taken = 0
    if (gotten === 0) process.exit(0)
  }
  return GOTTEN[taken++]
}
export const paragraph = (program: number, i: number): number => loaded[program - 1].run(i)
export function execCommand(act: V, ...args: V[]): void {
  callBegin(txt("LGEXEC"))
  args.forEach(callArg)
  callExec(act)
}
export function callProgram(name: V, ...args: V[]): void {
  callName(name)
  args.forEach(callArg)
  callGo()
}
export function displayLine(...args: V[]): void {
  args.forEach(display)
  displayEnd()
}
function load(name: string, data: string[], paragraphs: number): void {
  programBegin(paragraphs, txt(name))
  for (const line of data) programLine(txt(line))
  programEnd()
}
export function start(driver: string[], programs: Program[]): void {
  begin()
  load("LGDRV   ", driver, 0)
  loaded = programs
  for (const p of programs) load(p.name, p.DATA, p.paragraphs)
  serve()
}
"""


class Go(Writer):
    ext, name = "go", "Go"
    build = ["go", "build", "-ldflags=-s -w", "-o", "{out}/prog", "."]
    types = {INT: "int", BIG: "*big.Int", BOOL: "bool", VAL: "V", NONE: "", TEXT: "string"}
    semi = ""
    big_atomic = True
    forever = "for"
    while_ = "for"
    short_if = False

    def fname(self, name): return pascal(name)
    def lname(self, name): return camel(name) + ("_" if name in RESERVED else "")
    def paragraph(self, name): return self.lname(name)
    def test(self, c): return c
    def declare(self, name, kind, value): return f"{name} := {value}"
    def head(self, name, args, kind): return f"func {name}({', '.join(f'{n} {self.types[k]}' for n, k in args)}) {self.types[kind]} {{".replace("  {", " {")
    def to_big(self, code, literal): return f"Big({code})"
    def big_op(self, op, a, b): return f"{ {'+': 'Add', '-': 'Sub', '*': 'Mul', '//': 'Div', '%': 'Mod'}[op]}Big({a}, {b})"
    def big_test(self, op, a, b): return f"{a}.Cmp({b}) {op} 0"
    def make(self, args): return f"V{{{', '.join(args)}}}"
    def put(self, array, i, value): return f"M[{i}] = byte({value})" if array == "M" else f"{array}[{i}] = {value}"
    def get(self, array, i): return f"int(M[{i}])" if array == "M" else f"{array}[{i}]"
    def expr(self, n):
        if isinstance(n, ast.Attribute):
            return f"{self.expr(n.value)[0]}.{pascal(n.attr)}", FIELD_TYPES[n.attr], True
        return super().expr(n)

    def files(self, programs):
        kind = lambda a: "byte" if a == "M" else "V" if a == "AV" else "int"
        globals_ = [f"var {a} [{n}]{kind(a)}" for a, n in ARRAYS.items()] + [f"const {k} = {v}" for k, v in CONSTANTS.items()]
        globals_ += [f"var {n} = {START.get(n, 0)}" for n in INTS] + ["var GOT = Big(0)", "var GOTNEG = false"]
        rules_ = ["// Package cobol holds COBOL's rules in Go, written out from runner/rules.py.", "package cobol", "", "import (", '\t"math/big"', '\t"os"', ")", "",
                  *globals_, "", GO_PRELUDE, *self.rules_body(0)]
        main = ["package main", "", "import (", '\t"legacy/cobol"', *(f'\t"legacy/{p.name}"' for p in programs), '\t"os"', ")", "", "var programs = map[string]cobol.Program{",
                *(f'\t"{p.name}": {p.name}.Translated,' for p in programs), "}", "", "var driver = []string{", *(f"\t{self.quote(l)}," for l in driver_data()), "}", "",
                "func main() {", "\tvar chosen []cobol.Program", "\tfor _, name := range os.Args[1:] {", "\t\tchosen = append(chosen, programs[name])", "\t}",
                 "\tcobol.Start(driver, chosen)", "}", ""]
        return {"cobol/rules.go": "\n".join(rules_) + "\n", "main.go": "\n".join(main), "go.mod": "module legacy\n\ngo 1.22\n",
                **{f"{p.name}/{p.name}.go": self.program(p) for p in programs}}

    def program(self, p):
        text = "\n".join([HEAD.format(name="Go", title=p.title, rules="cobol/rules.go"), f"package {p.name}", "", 'import . "legacy/cobol"', "",
                          "// the fields it uses, by their row in the table at the end", "const (", *(f"    {n} = {i} // {pic}" for n, i, pic in p.fields),
                          *(f"    {n} = {i}" for n, i, _ in p.paragraphs), ")", "", *self.program_body(p.low, p.text, 0),
                          "func run(paragraph int) int {", "    switch paragraph {",
                          *(f"    case {n}:\n        return {self.paragraph(fn)}()" for n, _, fn in p.paragraphs), "    }", "    return -1", "}", "",
                          "// Translated is the program and its storage: records (R), their first values (V), fields (I), what INITIALIZE sets (N) and parameters (U)",
                          f"var Translated = NewProgram(\"{p.id}\", run, " + str(len(p.paragraphs)) + ",", *(f"    {self.quote(l)}," for l in p.data), ")", ""])
        return re.sub(r"^(    )+", lambda m: "\t" * (len(m[0]) // 4), text, flags=re.M)


GO_PRELUDE = r"""// V is one COBOL value: a field, a number, a text or a figurative constant.
type V struct {
	K, At, Size, It int
	N               *big.Int
	Sc              int
}

// Program is a translated program: its paragraphs and its storage.
type Program struct {
	Name       string
	Run        func(int) int
	Paragraphs int
	Data       []string
}

func NewProgram(name string, run func(int) int, paragraphs int, data ...string) Program {
	return Program{name, run, paragraphs, data}
}

var loaded []Program
var toSend = make([]byte, 0, 1<<16)
var gotten = make([]byte, 1<<16)
var got, taken int
var small [1024]*big.Int

func Big(n int) *big.Int {
	if n < 0 || n >= len(small) {
		return big.NewInt(int64(n))
	}
	if small[n] == nil {
		small[n] = big.NewInt(int64(n))
	}
	return small[n]
}
func AddBig(a, b *big.Int) *big.Int { return new(big.Int).Add(a, b) }
func SubBig(a, b *big.Int) *big.Int { return new(big.Int).Sub(a, b) }
func MulBig(a, b *big.Int) *big.Int { return new(big.Int).Mul(a, b) }
func DivBig(a, b *big.Int) *big.Int { return new(big.Int).Quo(a, b) }
func ModBig(a, b *big.Int) *big.Int { return new(big.Int).Rem(a, b) }

func Fatal(why string) {
	os.Stderr.WriteString(why + "\n")
	os.Exit(1)
}
func ToInt(n *big.Int) int {
	if n.BitLen() > 31 {
		return n.Sign() * 2147483647
	}
	return int(n.Int64())
}
func Txt(s string) V {
	at, size := Alloc(len(s)), 0
	for _, c := range s {
		M[at+size] = byte(c)
		size++
	}
	return TextAt(at, size)
}
func SendFlush() {
	if _, err := os.Stdout.Write(toSend); err != nil {
		os.Exit(1)
	}
	toSend = toSend[:0]
}
func SendByte(b int) { toSend = append(toSend, byte(b)) }
func ReceiveByte() int {
	if taken == got {
		got, _ = os.Stdin.Read(gotten)
		taken = 0
		if got <= 0 {
			os.Exit(0)
		}
	}
	taken++
	return int(gotten[taken-1])
}
func Paragraph(program int, i int) int { return loaded[program-1].Run(i) }
func ExecCommand(act V, args ...V) {
	CallBegin(Txt("LGEXEC"))
	for _, a := range args {
		CallArg(a)
	}
	CallExec(act)
}
func CallProgram(name V, args ...V) {
	CallName(name)
	for _, a := range args {
		CallArg(a)
	}
	CallGo()
}
func DisplayLine(args ...V) {
	for _, a := range args {
		Display(a)
	}
	DisplayEnd()
}
func load(name string, data []string, paragraphs int) {
	ProgramBegin(paragraphs, Txt(name))
	for _, line := range data {
		ProgramLine(Txt(line))
	}
	ProgramEnd()
}

// Start loads a program and those it calls, and runs the tests LegacyGuard sends.
func Start(driver []string, programs []Program) {
	Begin()
	load("LGDRV   ", driver, 0)
	loaded = programs
	for _, p := range programs {
		load(p.Name, p.Data, p.Paragraphs)
	}
	Serve()
}
"""


class Rust(Writer):
    ext, name = "rs", "Rust"
    build = ["rustc", "-C", "opt-level=1", "-C", "strip=symbols", "-C", "target-feature=+crt-static", "-A", "warnings", "-o", "{out}/prog", "main.rs"]
    types = {INT: "i32", BIG: "i128", BOOL: "bool", VAL: "V", NONE: "()", TEXT: "&str"}
    forever = "loop"
    short_if = False

    def paragraph(self, name): return self.lname(name) if name not in signatures() else name + "_para"
    def test(self, c): return c
    def declare(self, name, kind, value): return f"let mut {name}: {self.types[kind]} = {value};"
    def head(self, name, args, kind):
        gives = f" -> {self.types[kind]}" if kind != NONE else ""
        return f"{self.pub}fn {name}({', '.join(f'{n}: {self.types[k]}' for n, k in args)}){gives} {{"
    pub = "pub "
    def to_big(self, code, literal): return code if literal else f"i128::from({code})"
    def make(self, args): return f"V::new({', '.join(args)})"
    def get(self, array, i): return f"{RUST_GET.get(array, array.lower())}({i})"
    def put(self, array, i, value): return f"set_{array.lower()}({i}, {value})"
    def global_get(self, name): return "*GOT.lock().unwrap()" if name == "GOT" else f"{name}.load(Relaxed)"
    def global_put(self, name, value):
        return f"set_got({value})" if name == "GOT" else f"{name}.store({value}, Relaxed)"
    def variadic(self, name, fixed, rest): return f"{name}({', '.join([*fixed, '&[' + ', '.join(rest) + ']'])})"
    def quote(self, s):
        return '"' + "".join({'"': '\\"', "\\": "\\\\"}.get(c, c if " " <= c <= "~" else f"\\u{{{ord(c):x}}}") for c in s) + '"'

    def files(self, programs):
        globals_ = []
        for a, n in ARRAYS.items():
            if a == "AV":
                globals_ += [f"static AV: Mutex<[V; {n}]> = Mutex::new([V::new(0, 0, 0, 0, 0, 0); {n}]);", "fn av(i: i32) -> V { AV.lock().unwrap()[i as usize] }",
                             "fn set_av(i: i32, v: V) { AV.lock().unwrap()[i as usize] = v; }"]
                continue
            atom, kind, zero = ("AtomicU8", "u8", "BYTE") if a == "M" else ("AtomicI32", "i32", "WORD")
            globals_ += [f"static {a}: [{atom}; {n}] = [{zero}; {n}];",
                         f"pub fn {RUST_GET[a]}(i: i32) -> i32 {{ i32::from({a}[i as usize].load(Relaxed)) }}",
                         f"pub fn set_{a.lower()}(i: i32, v: i32) {{ {a}[i as usize].store(v as {kind}, Relaxed) }}"]
        globals_ += [f"const {k}: i32 = {v};" for k, v in CONSTANTS.items()] + [f"static {n}: AtomicI32 = AtomicI32::new({START.get(n, 0)});" for n in INTS]
        globals_ += ["static GOT: Mutex<i128> = Mutex::new(0);", "fn set_got(n: i128) { *GOT.lock().unwrap() = n; }", "static GOTNEG: AtomicBool = AtomicBool::new(false);"]
        rules_ = ["// COBOL's rules in Rust, written out from runner/rules.py.", "use std::io::{Read, Write};", "use std::sync::atomic::{AtomicBool, AtomicI32, AtomicU8, Ordering::Relaxed};",
                  "use std::sync::{Mutex, OnceLock};", "", RUST_PRELUDE, *globals_, "", *self.rules_body(0)]
        main = [*(f"mod {n};" for n in ["rules", *(p.name for p in programs)]), "", "static DRIVER: &[&str] = &[", *(f"    {self.quote(l)}," for l in driver_data()), "];", "",
                "fn main() {", "    // the program, and those it calls", "    let programs = std::env::args().skip(1).map(|name| match name.as_str() {",
                *(f'        "{p.name}" => &{p.name}::PROGRAM,' for p in programs), '        _ => panic!("no such program"),', "    }).collect();", "    rules::start(DRIVER, programs);", "}", ""]
        return {"rules.rs": "\n".join(rules_) + "\n", "main.rs": "\n".join(main), **{f"{p.name}.rs": self.program(p) for p in programs}}

    def program(self, p):
        self.pub = ""
        body = self.program_body(p.low, p.text, 0)
        self.pub = "pub "
        return "\n".join([HEAD.format(name="Rust", title=p.title, rules="rules.rs"), "use crate::rules::*;", "",
                          "// the fields it uses, by their row in the table at the end", *(f"const {n}: i32 = {i}; // {pic}" for n, i, pic in p.fields),
                          *(f"const {n}: i32 = {i};" for n, i, _ in p.paragraphs), "", *body, "fn run(paragraph: i32) -> i32 {", "    match paragraph {",
                          *(f"        {n} => {self.paragraph(fn)}()," for n, _, fn in p.paragraphs), "        _ => -1,", "    }", "}", "",
                          "// storage: records (R), their first values (V), fields (I), what INITIALIZE sets (N) and parameters (U)",
                          f"pub static PROGRAM: Program = Program {{ name: \"{p.id}\", paragraphs: {len(p.paragraphs)}, run, data: &[", *(f"    {self.quote(l)}," for l in p.data), "] };", ""])


RUST_GET = {"AV": "av", "M": "byte", **{a: f"{a.lower()}_at" for a in ("IT", "RC", "PR", "VL", "NL", "UL", "EX")}}
RUST_PRELUDE = r"""#[derive(Clone, Copy)]
pub struct V { pub k: i32, pub at: i32, pub size: i32, pub it: i32, pub n: i128, pub sc: i32 }
impl V {
    pub const fn new(k: i32, at: i32, size: i32, it: i32, n: i128, sc: i32) -> V { V { k, at, size, it, n, sc } }
}
pub struct Program { pub name: &'static str, pub paragraphs: i32, pub run: fn(i32) -> i32, pub data: &'static [&'static str] }

const BYTE: AtomicU8 = AtomicU8::new(0);
const WORD: AtomicI32 = AtomicI32::new(0);
static LOADED: OnceLock<Vec<&'static Program>> = OnceLock::new();
static SENT: Mutex<Vec<u8>> = Mutex::new(Vec::new());
static GOTTEN: Mutex<(Vec<u8>, usize)> = Mutex::new((Vec::new(), 0));

pub fn fatal(why: &str) {
    eprintln!("{why}");
    std::process::exit(1);
}
pub fn to_int(n: i128) -> i32 { n.clamp(-2147483647, 2147483647) as i32 }
pub fn txt(s: &str) -> V {
    let size = s.chars().count() as i32;
    let at = alloc(size);
    for (i, c) in s.chars().enumerate() { set_m(at + i as i32, c as i32); }
    text_at(at, size)
}
pub fn send_flush() {
    let mut sent = SENT.lock().unwrap();
    let mut out = std::io::stdout().lock();
    if out.write_all(&sent).and_then(|_| out.flush()).is_err() { std::process::exit(1); }
    sent.clear();
}
pub fn send_byte(b: i32) { SENT.lock().unwrap().push(b as u8); }
pub fn receive_byte() -> i32 {
    let mut got = GOTTEN.lock().unwrap();
    if got.1 == got.0.len() {
        let mut buf = vec![0u8; 1 << 16];
        let n = std::io::stdin().read(&mut buf).unwrap_or(0);
        if n == 0 { std::process::exit(0); }
        buf.truncate(n);
        *got = (buf, 0);
    }
    got.1 += 1;
    i32::from(got.0[got.1 - 1])
}
pub fn paragraph(program: i32, i: i32) -> i32 { (LOADED.get().unwrap()[program as usize - 1].run)(i) }
pub fn exec_command(act: V, args: &[V]) {
    call_begin(txt("LGEXEC"));
    for a in args { call_arg(*a); }
    call_exec(act);
}
pub fn call_program(name: V, args: &[V]) {
    call_name(name);
    for a in args { call_arg(*a); }
    call_go();
}
pub fn display_line(args: &[V]) {
    for a in args { display(*a); }
    display_end();
}
fn load(name: &str, data: &[&str], paragraphs: i32) {
    program_begin(paragraphs, txt(name));
    for line in data { program_line(txt(line)); }
    program_end();
}
pub fn start(driver: &[&str], programs: Vec<&'static Program>) {
    begin();
    load("LGDRV   ", driver, 0);
    for p in LOADED.get_or_init(|| programs) { load(p.name, p.data, p.paragraphs); }
    serve();
}
"""

WRITERS = {"java": Java, "typescript": TypeScript, "go": Go, "rust": Rust, "c": C, "cpp": Cpp, "csharp": CSharp}


def modules() -> list[str]:
    """The programs these rules cover."""
    from runner import programs
    return sorted(m for m in programs.BATCH if m != "CBACT04C")


def names() -> tuple[str, ...]:
    from runner import programs
    return (*(m.lower() + end for m in modules() for end in ("", "_bug")), *map(str.lower, programs.SUBROUTINE_OF))


def files(lang: str, names: list[str]) -> dict[str, str]:
    """Every source file of one language, with these programs in it."""
    return WRITERS[lang]().files([parts(n) for n in names])


def path(lang: str, name: str) -> str:
    """The file of one program."""
    ext = WRITERS[lang].ext
    return f"{name}/{name}.go" if lang == "go" else f"{pascal(name) if lang in ('java', 'csharp') else name}.{ext}"


@lru_cache(maxsize=700)
def source(lang: str, name: str) -> str:
    return WRITERS[lang]().program(parts(name))
