"""Turns a CardDemo program that needs CICS, DB2, IMS or MQ into a Python translation, by rule. No AI here.

    python -m runner.cobol2py COSGN00C       write translations/cosgn00c.py
    python -m runner.cobol2py                all of them

It reads the COBOL cobc reads (runner/mainframe.py turned the EXEC blocks into calls, cobc -E put the copybooks in), and
writes one function per paragraph and one Python statement per COBOL statement, with TRACE comments naming the COBOL
lines. A statement it does not know stops it: nothing is left out silently. Whether the result behaves like the original
is not decided here but by parity, against GnuCOBOL.
"""
import keyword
import re
import sys
from pathlib import Path

from runner import mainframe, programs
from runner.build import cobc
from runner.paths import BUILD, CPY, ROOT

WORD = re.compile(r"""\s*(?:([XxGg]?'(?:[^']|'')*'|[Xx]?"(?:[^"]|"")*")|(\d*\.\d+|\d+(?![\w-]))|([A-Za-z0-9][\w-]*)|(>=|<=|<>|\*\*|[=<>+\-*/():.,;]))""")
VERBS = set("""ACCEPT ADD ALTER CALL CLOSE COMPUTE CONTINUE DISPLAY DIVIDE ENTRY EVALUATE EXIT GO GOBACK IF INITIALIZE INSPECT MOVE MULTIPLY NEXT OPEN
PERFORM READ REWRITE SEARCH SET STOP STRING SUBTRACT UNSTRING WRITE""".split())
STOPS = {"ELSE", "WHEN", "."}
FIG = {"SPACE": "SPACES", "SPACES": "SPACES", "ZERO": "ZEROS", "ZEROS": "ZEROS", "ZEROES": "ZEROS", "LOW-VALUE": "LOW_VALUES",
       "LOW-VALUES": "LOW_VALUES", "HIGH-VALUE": "HIGH_VALUES", "HIGH-VALUES": "HIGH_VALUES", "QUOTE": "QUOTES", "QUOTES": "QUOTES"}
FUNCTIONS = {"TRIM": "trim", "UPPER-CASE": "upper", "LOWER-CASE": "lower", "LENGTH": "length", "CURRENT-DATE": "current_date",
             "NUMVAL": "numval", "NUMVAL-C": "numval_c", "TEST-NUMVAL": "test_numval", "TEST-NUMVAL-C": "test_numval_c",
             "INTEGER-OF-DATE": "integer_of_date", "DATE-OF-INTEGER": "date_of_integer", "MOD": "mod"}
TAKEN = {"run", "move", "add", "subtract", "store", "divide", "initialize", "replace", "convert", "tally", "trim", "upper", "lower",
         "length", "mod", "part", "numval", "layout", "w", "play", "string_into", "unstring", "current_date"}
WIDTH = 128


class Unknown(Exception):
    """COBOL this converter has no rule for."""


def expanded(mid: str) -> str:
    """The program as cobc sees it, copybooks in place, with #line marks."""
    mainframe.write_copybooks()
    BUILD.mkdir(exist_ok=True)
    src, batch = BUILD / f"{mid}.pre.cbl", programs.BATCH.get(mid) != "region"
    text = programs.patched_source(mid)
    src.write_text(text if batch else mainframe.translate(mid, text)[0], encoding="latin-1", newline="\n")
    how = ["-I", str(CPY)] if batch else [f"-ftext-column={mainframe.WIDTH + 20}", "-I", str(mainframe.SCREEN_CPY)]
    p = cobc(["-E", "-std=ibm", *how, "-o", f"{mid}.pre.i", src.name], cwd=BUILD)
    if p.returncode:
        raise Unknown(p.stderr[:500])
    return (BUILD / f"{mid}.pre.i").read_text(encoding="latin-1")


def _lines(text: str) -> list[tuple[str, int, str]]:
    """(code, line number, copybook or "") for every line of the expanded source."""
    out, n, name, main = [], 1, "", None
    for l in text.split("\n"):
        if m := re.match(r'#line (\d+) "(.*)"', l):
            main = main or m[2]
            n, name = int(m[1]), "" if m[2] == main else Path(m[2]).stem.upper()
            continue
        out.append((l, n, name))
        n += 1
    return out


# ── the data division ─────────────────────────────────────────────────────────

def data_of(lines) -> str:
    """The DATA DIVISION with one item on a line."""
    out, item = [], ""
    for l, _, _ in lines:
        l = l.strip()
        if not l:
            continue
        if m := re.match(r"(WORKING-STORAGE|LINKAGE|FILE)\s+SECTION\s*\.(.*)", l, re.I):
            out.append(m[1].upper().replace("-STORAGE", "") + ":")
            l = m[2].strip()
        while l:
            m = re.match(r"""((?:[^'".]|\.(?!\s|$)|'(?:[^']|'')*'|"(?:[^"]|"")*")*)(\.(?=\s|$))?""", l)
            item, l = f"{item} {m[1].strip()}".strip(), l[m.end():].strip()
            if m[2]:
                if re.match(r"\d", item):
                    level, rest = (item.split(None, 1) + [""])[:2]
                    indent = 0 if int(level) in (1, 77) else 2 if int(level) == 88 else 1
                    out.append("    " * indent + f"{int(level):02} {_shorter(rest)}".rstrip())
                item = ""
            elif not m.end():
                raise Unknown(f"data: {l[:80]}")
    return "\n".join(out)


def _shorter(rest: str) -> str:
    parts = re.split(r"""('(?:[^']|'')*'|"(?:[^"]|"")*")""", rest)
    for i in range(0, len(parts), 2):
        p = re.sub(r"\s+", " ", parts[i])
        p = re.sub(r"\bPICTURE\b", "PIC", p, flags=re.I)
        p = re.sub(r"\bUSAGE( IS)?\s|\sTIMES(?=\s|$)", "", p, flags=re.I)
        p = re.sub(r"\b(PIC|VALUES?) (IS|ARE)\b", r"\1", p, flags=re.I)
        parts[i] = re.sub(r"\s+", " ", p) if i else p.lstrip()
    return "".join(parts).strip()


# ── the procedure division ────────────────────────────────────────────────────

class Tok(str):
    line: int
    copybook: str


def tokens(lines) -> list[Tok]:
    out = []
    for text, n, name in lines:
        i = 0
        while text[i:].strip():
            m = WORD.match(text, i)
            if not m:
                raise Unknown(f"line {n}: {text[i:i + 60]}")
            t = m.group().strip()
            if m[2] and m[2].startswith(".") and re.match(r"\s*\.", m.group()) and not re.match(r"\s*\.\d", m.group()):
                raise Unknown(f"line {n}: {text}")
            i = m.end()
            if t in ",;":
                continue
            tok = Tok(t if t[0] in "'\"" or t[1:2] in ("'", '"') else t.upper())
            tok.line, tok.copybook = n, name
            out.append(tok)
    return out


class Converter:
    def __init__(self, mid: str, text: str):
        from translations._machine import Layout
        self.mid, all_lines = mid, _lines(text)
        code = [l for l, _, _ in all_lines]
        at = next(i for i, l in enumerate(code) if re.match(r"\s*PROCEDURE\s+DIVISION\b", l, re.I))
        start = next(i for i, l in enumerate(code) if re.match(r"\s*DATA\s+DIVISION\b", l, re.I))
        self.toks = tokens(all_lines[at:])
        self.altered = self._altered()
        self.data = "\n".join([data_of(all_lines[start + 1:at]), *(["WORKING:"] if self.altered else []),
                               *(f"01 {field} PIC S9(4) COMP VALUE 0" for field, _ in self.altered.values())])
        self.layout = Layout(self.data)
        self.ends = self._exec_ends()
        self.files = self._files(" ".join(code[:start]), code[start:at])
        self.i, self.loops, self.leaves = 0, 0, False
        self.here = ""  # the paragraph being translated
        self.used: set[str] = set()
        self.commands = dict(mainframe.copybooks()[1]) | mainframe.translate(mid, programs.patched_source(mid))[1]
        # A paragraph name stands alone at the start of a sentence
        self.names = {self.toks[k] for k in range(1, len(self.toks) - 1)
                      if self.toks[k - 1] == "." and self.toks[k + 1] == "." and re.fullmatch(r"[A-Z0-9][A-Z0-9-]*", self.toks[k])
                      and self.toks[k] not in VERBS and not self.toks[k].startswith("END-")}
        self.functions: dict[str, str] = {}

    def _altered(self) -> dict[str, tuple[str, list[str]]]:
        """ALTER changes where the GO TO in a paragraph goes: paragraph -> (a field added for it, where it can go)."""
        out: dict[str, tuple[str, list[str]]] = {}
        for i, t in enumerate(self.toks):
            if t == "ALTER":
                _, name, *_, to = self.toks[i:i + 6]
                goes = out.setdefault(str(name), (f"LG-ALTER-{len(out) + 1}", []))[1]
                goes += [str(to)] if to not in goes else []
        return out

    def _exec_ends(self) -> dict[int, int]:
        """The line each EXEC block ends on, by the line it starts on: the call in its place is on the first line alone."""
        out, start = {}, 0
        for n, l in enumerate(programs.patched_source(self.mid).split("\n"), 1):
            if l[6:7] in ("*", "/"):
                continue
            start = n if re.search(r"\bEXEC\s+(CICS|SQL|DLI)\b", l, re.I) else start
            if start and re.search(r"\bEND-EXEC\b", l, re.I):
                out[start], start = n, 0
        return out

    def _files(self, head: str, data: list[str]) -> dict:
        out, text = {}, " ".join(data)
        for m in re.finditer(r"\bSELECT\s+([\w-]+)\s+ASSIGN\s+(?:TO\s+)?([\w-]+)(.*?)\.(?=\s|$)", head, re.I):
            status = re.search(r"STATUS\s+(?:IS\s+)?([\w-]+)", m[3], re.I)
            record = re.search(rf"\bFD\s+{m[1]}\b(.*?)\b01\s+([\w-]+)", text, re.I | re.S)
            key = re.search(r"RECORD\s+KEY\s+(?:IS\s+)?([\w-]+)", m[3], re.I) if re.search(r"ACCESS\s+(MODE\s+)?(IS\s+)?RANDOM", m[3], re.I) else None
            size = re.search(r"DEPENDING\s+(?:ON\s+)?([\w-]+)", record[1], re.I)
            found = (m[2].upper(), record[2].upper(), *(x[1].upper() if x else "" for x in (status, key, size)))
            out[m[1].upper()] = found if key or size else found[:3]
        return out

    # tokens
    @property
    def tok(self) -> Tok:
        return self.toks[self.i] if self.i < len(self.toks) else Tok("")

    def next(self) -> Tok:
        self.i += 1
        return self.toks[self.i - 1]

    def take(self, *words: str) -> bool:
        """Step over the words when they come next, in order."""
        if [str(t) for t in self.toks[self.i:self.i + len(words)]] == list(words):
            self.i += len(words)
            return True
        return False

    def skip(self, *words: str) -> None:
        while self.tok in words:
            self.i += 1

    def need(self, word: str) -> None:
        if not self.take(word):
            self.stop(f"expected {word}")

    def stop(self, why: str):
        near = " ".join(self.toks[max(0, self.i - 6):self.i + 6])
        raise Unknown(f"{self.mid} line {getattr(self.tok, 'line', '?')}: {why} near: {near}")

    def f(self, name: str) -> str:
        """Use a function of the runtime, so that it is imported."""
        self.used.add(name)
        return name

    # operands
    def literal(self, t: str) -> str:
        if t in FIG:
            return self.f(FIG[t])
        if t[0] in "'\"":
            return repr(t[1:-1].replace(t[0] * 2, t[0]))
        if t[:2] in ("X'", 'X"'):
            return repr(bytes.fromhex(t[2:-1]).decode("latin-1"))
        if "." in t:
            return f"{self.f('Decimal')}('{t}')"
        if len(t) > 1 and t[0] == "0":
            return f"{self.f('Num')}('{t}')"
        return t

    def is_operand(self) -> bool:
        t = self.tok
        return bool(t) and (t in FIG or t[0] in "'\"" or t[1:2] in ("'", '"') or t[0].isdigit() or t in ("FUNCTION", "LENGTH", "+", "-")
                            or (t in self.layout.names or t in self.layout.indexes or t == "RETURN-CODE"))

    def qualified(self) -> str:
        name = self.next()
        while self.tok in ("OF", "IN") and self.toks[self.i + 1] in self.layout.names:
            self.i += 1
            name += " OF " + self.next()
        return name

    def subscripts(self) -> tuple[list[str], str]:
        """(subscripts, reference modification) after a name."""
        subs, part = [], ""
        while self.tok == "(":
            depth, k, colon = 0, self.i, False
            while True:
                depth += {"(": 1, ")": -1}.get(self.toks[k], 0)
                colon = colon or (depth == 1 and self.toks[k] == ":")
                k += 1
                if not depth:
                    break
            self.i += 1
            if colon:
                a = self.expression()
                self.need(":")
                part = f".part({a})" if self.tok == ")" else f".part({a}, {self.expression()})"
            else:
                while self.tok != ")":
                    subs.append(self.expression())
            self.need(")")
        return subs, part

    def field(self) -> str:
        if self.tok not in self.layout.names and self.tok not in self.layout.indexes and self.tok != "RETURN-CODE":
            self.stop("not a field")
        name = self.qualified()
        subs, part = self.subscripts()
        return "w[" + ", ".join([f'"{name}"', *subs]) + "]" + part

    def atom(self) -> str:
        if self.take("("):
            e = self.expression()
            self.need(")")
            return f"({e})"
        if self.tok in ("+", "-"):
            sign = self.next()
            return ("-" if sign == "-" else "") + self.atom()
        if self.take("FUNCTION"):
            name = self.next()
            if name not in FUNCTIONS:
                self.stop(f"no function {name}")
            args = []
            if name == "CURRENT-DATE" and self.tok == "(":
                self.i += 1
                start = self.expression()
                self.need(":")
                size = self.expression()
                self.need(")")
                return f"{self.f('part')}({self.f('current_date')}(), {start}, {size})"
            if self.tok == "(":
                self.i += 1
                while self.tok != ")":
                    args.append(self.expression())
                self.need(")")
            return f"{self.f(FUNCTIONS[name])}({', '.join(args)})"
        if self.take("LENGTH"):
            self.skip("OF")
            return f"{self.f('length')}({self.field()})"
        t = self.tok
        if t in FIG or t[0] in "'\"" or t[1:2] in ("'", '"') or re.fullmatch(r"\d*\.?\d+", t):
            return self.literal(self.next())
        return self.field()

    def expression(self) -> str:
        left = self.term()
        while self.tok in ("+", "-"):
            left = f"{left} {self.next()} {self.term()}"
        return left

    def term(self) -> str:
        left = self.atom()
        while self.tok in ("*", "/"):
            left = f"{left} {self.next()} {self.atom()}"
        return left

    # conditions
    def relation(self) -> str:
        """A comparison sign, or "" when none comes next."""
        start = self.i
        self.skip("IS", "ARE")
        no = self.take("NOT")
        if self.take(">="):
            op = ">="
        elif self.take("<="):
            op = "<="
        elif self.take("<>"):
            op = "!="
        elif self.take("GREATER") or self.take(">"):
            self.skip("THAN")
            op = ">="if self.take("OR", "EQUAL") else ">"
            self.skip("TO")
        elif self.take("LESS") or self.take("<"):
            self.skip("THAN")
            op = "<=" if self.take("OR", "EQUAL") else "<"
            self.skip("TO")
        elif self.take("EQUAL") or self.take("EQUALS") or self.take("="):
            self.skip("TO")
            op = "=="
        else:
            self.i = start
            return ""
        return {">=": "<", "<=": ">", ">": "<=", "<": ">=", "==": "!=", "!=": "=="}[op] if no else op

    def condition(self) -> str:
        left, last = self.conjunction(None)
        parts = [left]
        while self.take("OR"):
            c, last = self.conjunction(last)
            parts.append(c)
        return " or ".join(parts)

    def conjunction(self, last) -> tuple[str, tuple | None]:
        c, last = self.simple(last)
        parts = [c]
        while self.take("AND"):
            c, last = self.simple(last)
            parts.append(c)
        return " and ".join(f"({p})" if " or " in p and not p.startswith("(") else p for p in parts), last

    def simple(self, last) -> tuple[str, tuple | None]:
        """One condition. last: the (left side, sign) that a shortened one, as in A = B OR C, leaves out."""
        if last and (op := self.relation()):
            left = last[0]
            return f"{left} {op} {self.expression()}", (left, op)
        if self.take("NOT"):
            c, last = self.simple(last)
            return f"not {c}" if not re.search(r" (==|!=|<|>|<=|>=|or|and) ", c) or c.startswith("(") else f"not ({c})", last
        if self.tok == "(":
            start = self.i
            try:
                self.i += 1
                c = self.condition()
                self.need(")")
                if not self.relation_follows():
                    return f"({c})", last
            except Unknown:
                pass
            self.i = start
        if self.tok in self.layout.conditions:
            name = self.next()
            while self.tok in ("OF", "IN"):
                self.i += 1
                name += " OF " + self.next()
            subs, _ = self.subscripts()
            return f"w.on({', '.join([repr_(name), *subs])})", last
        left = self.expression()
        start = self.i
        self.skip("IS")
        no = self.take("NOT")
        if self.tok in ("NUMERIC", "ALPHABETIC"):
            return f"{'not ' if no else ''}{left}.is_{self.next().lower()}()", last
        if self.tok in ("POSITIVE", "NEGATIVE"):
            return f"{left} {('<=' if no else '>') if self.next() == 'POSITIVE' else '>=' if no else '<'} 0", last
        self.i = start
        if op := self.relation():
            return f"{left} {op} {self.expression()}", (left, op)
        if last:
            return f"{last[0]} {last[1]} {left}", last
        self.stop("no comparison")

    def relation_follows(self) -> bool:
        return self.tok in ("=", "<", ">", ">=", "<=", "IS", "EQUAL", "GREATER", "LESS", "+", "-", "*", "/") or \
            (self.tok == "NOT" and self.toks[self.i + 1] in ("=", "<", ">", "EQUAL", "GREATER", "LESS"))

    # statements: each returns its lines of Python
    def block(self, stops: set[str] = frozenset()) -> list[str]:
        out = []
        while self.tok and self.tok not in STOPS and self.tok not in stops and not self.tok.startswith("END-"):
            out += self.statement()
        return out or ["pass"]

    def statement(self) -> list[str]:
        verb = self.next()
        if verb not in VERBS:
            self.i -= 1
            self.stop("not a statement")
        return getattr(self, "do_" + verb.lower())()

    def fields(self) -> list[str]:
        out = []
        while self.tok in self.layout.names or self.tok in self.layout.indexes or self.tok == "RETURN-CODE":
            out.append(self.field())
        if not out:
            self.stop("no fields")
        return out

    def do_continue(self):
        return ["pass"]

    def do_next(self):
        """NEXT SENTENCE inside a loop: on to the period after END-PERFORM, so out of the loop."""
        self.need("SENTENCE")
        if self.loops != 1:
            self.stop("NEXT SENTENCE")
        self.leaves = True
        return ["break"]

    def do_alter(self):
        field, goes = self.altered[self.next()]
        self.need("TO")
        self.need("PROCEED")
        self.need("TO")
        return [call(self.f("move"), [str(goes.index(self.next()) + 1), f'w["{field}"]'])]

    def do_exit(self):
        if self.take("PROGRAM"):
            return self.do_goback()
        if self.tok in ( "PERFORM", "PARAGRAPH", "SECTION"):
            self.stop("EXIT with a word")
        return ["pass"]

    def do_goback(self):
        return [f"raise {self.f('GoBack')}"]

    def do_stop(self):
        self.need("RUN")
        return self.do_goback()

    def do_go(self):
        self.skip("TO")
        out = [f"raise {self.f('GoTo')}({self.paragraph()})"]
        if self.here in self.altered:
            field, goes = self.altered[self.here]
            return [l for n, to in enumerate(goes, 1) for l in (f'if w["{field}"] == {n}:', f"    raise GoTo({function_name(to)})")] + out
        return out

    def do_entry(self):
        self.next()
        self.need("USING")
        self.fields()
        return ["pass  # ENTRY: the name IMS starts the program by"]

    def paragraph(self) -> str:
        if self.tok not in self.names:
            self.stop("no such paragraph")
        return function_name(self.next())

    def do_move(self):
        if self.take("CORRESPONDING") or self.take("CORR"):
            self.stop("MOVE CORRESPONDING")
        if self.take("ALL"):
            value = f"{self.f('Fig')}({self.literal(self.next())})"
        else:
            value = self.expression()
        self.need("TO")
        return [call(self.f("move"), [value, *self.fields()])]

    def do_set(self):
        out = []
        if self.tok in self.layout.conditions:
            names = []
            while self.tok != "TO":
                name = self.next()
                while self.tok in ("OF", "IN"):
                    self.i += 1
                    name += " OF " + self.next()
                subs, _ = self.subscripts()
                names.append([repr_(name), *subs])
            self.need("TO")
            self.need("TRUE")
            return [f"w.set({', '.join(n)})" for n in names]
        targets = self.fields()
        if self.take("TO"):
            out = [call(self.f("move"), [self.expression(), *targets])]
        elif self.take("UP", "BY"):
            out = [call(self.f("add"), [self.expression(), *targets])]
        elif self.take("DOWN", "BY"):
            out = [call(self.f("subtract"), [self.expression(), *targets])]
        else:
            self.stop("SET")
        return out

    def values(self, *ends: str) -> list[str]:
        """The operands of an arithmetic statement, up to one of its words."""
        out = []
        while self.tok not in ends and self.is_operand():
            out.append("0" if FIG.get(self.tok) == "ZEROS" and self.next() else self.expression())
        if not out:
            self.stop("no value")
        return out

    def targets(self) -> tuple[list[str], str]:
        """(the fields a result goes to, the function that stores it): ROUNDED is for all of them or none."""
        out, rounded = [], []
        while self.tok in self.layout.names or self.tok in self.layout.indexes or self.tok == "RETURN-CODE":
            out.append(self.field())
            rounded.append(bool(self.take("ROUNDED")))
        if not out or len(set(rounded)) > 1:
            self.stop("ROUNDED on some targets only" if out else "no fields")
        if self.tok in ("ON", "NOT", "SIZE"):
            self.stop("ON SIZE ERROR")
        return out, "rounded" if rounded[0] else "store"

    def do_add(self):
        values = self.values("TO", "GIVING")
        to = self.take("TO")
        if to and "GIVING" in self.toks[self.i:self.i + 4]:  # ADD a TO b GIVING c
            values = self.values("GIVING") + values
            to = False
        if not to:
            self.need("GIVING")
            into, store = self.targets()
            out = [call(self.f(store), [" + ".join(values), *into])]
        else:
            into, store = self.targets()
            if store == "store":
                out = [call(self.f("add"), [" + ".join(values), *into])]
            else:
                out = [call(self.f(store), [f"{t} + {' + '.join(values)}", t]) for t in into]
        self.take("END-ADD")
        return out

    def do_subtract(self):
        values = self.values("FROM")
        self.need("FROM")
        less = values[0] if len(values) == 1 else f"({' + '.join(values)})"
        start = self.i
        first = self.expression()
        if self.take("GIVING"):
            into, store = self.targets()
            out = [call(self.f(store), [f"{first} - {less}", *into])]
        else:
            self.i = start
            into, store = self.targets()
            if store == "store":
                out = [call(self.f("subtract"), [" + ".join(values), *into])]
            else:
                out = [call(self.f(store), [f"{t} - {less}", t]) for t in into]
        self.take("END-SUBTRACT")
        return out

    def do_multiply(self):
        a = self.expression()
        self.need("BY")
        start = self.i
        b = self.expression()
        if self.take("GIVING"):
            into, store = self.targets()
            out = [call(self.f(store), [f"({a}) * ({b})", *into])]
        else:
            self.i = start
            into, store = self.targets()
            out = [call(self.f(store), [f"{t} * ({a})", t]) for t in into]
        self.take("END-MULTIPLY")
        return out

    def do_compute(self):
        into, store = self.targets()
        if not self.take("="):
            self.need("EQUAL")
        out = [call(self.f(store), [self.expression(), *into])]
        if self.tok in ("ON", "NOT", "SIZE"):
            self.stop("ON SIZE ERROR")
        self.take("END-COMPUTE")
        return out

    def do_divide(self):
        a = self.expression()
        by = self.take("BY")
        if not by:
            self.need("INTO")
        start = self.i
        b = self.expression()
        dividend, divisor = (a, b) if by else (b, a)
        if self.take("GIVING"):
            into, store = self.targets()
            if self.take("REMAINDER"):
                if len(into) > 1 or store != "store":
                    self.stop("DIVIDE with a remainder and several or rounded results")
                out = [call(self.f("divide"), [dividend, divisor, into[0], self.field()])]
            else:
                out = [call(self.f("quotient"), [dividend, divisor, *into, *(["rounded_up=True"] if store == "rounded" else [])])]
        else:
            if by:
                self.stop("DIVIDE BY without GIVING")
            self.i = start
            into, store = self.targets()
            out = [call(self.f("quotient"), [t, divisor, t, *(["rounded_up=True"] if store == "rounded" else [])]) for t in into]
        self.take("END-DIVIDE")
        return out

    def do_initialize(self):
        targets = self.fields()
        if self.take("REPLACING"):
            self.need("NUMERIC")
            self.skip("DATA", "BY")
            if self.next() not in ("ZERO", "ZEROS", "ZEROES"):
                self.stop("INITIALIZE REPLACING")
            targets.append('only="NUMERIC"')
        return [call(self.f("initialize"), targets)]

    def do_display(self):
        values = []
        while self.is_operand():
            values.append(self.expression())
        return [call("w.display", values)]

    def do_accept(self):
        target = self.field()
        self.need("FROM")
        source = self.next() + (" YYYYMMDD" if self.take("YYYYMMDD") else "")
        return [f'w.accept({target}, "{source}")']

    def do_if(self):
        out = [f"if {self.condition()}:"]
        self.take("THEN")
        out += indented(self.block())
        if self.take("ELSE"):
            other = self.block()
            if other[0].startswith("if ") and not any(re.match(r"(?!else:|elif )\S", l) for l in other[1:]):
                out += ["el" + other[0], *other[1:]]  # an IF alone in the ELSE
            elif other != ["pass"]:
                out += ["else:", *indented(other)]
        self.take("END-IF")
        return out

    def do_evaluate(self):
        subjects = []
        while True:
            subjects.append(self.next().title() if self.tok in ("TRUE", "FALSE") else self.expression())
            if not self.take("ALSO"):
                break
        out, first = [], True
        while self.tok == "WHEN":
            tests, other = [], False
            while self.take("WHEN"):  # WHENs with nothing between them share what follows
                if self.take("OTHER"):
                    other = True
                    continue
                parts = []
                for k, s in enumerate(subjects):
                    if k:
                        self.need("ALSO")
                    if test := self.when(s):
                        parts.append(test)
                tests.append(" and ".join(f"({p})" if " or " in p and len(subjects) > 1 else p for p in parts) or "True")
            body = indented(self.block())
            if other:
                out += ["else:", *body] if not first else body_only(body)
            else:
                out += [f"{'if' if first else 'elif'} {joined(tests)}:", *body]
            first = False
        self.take("END-EVALUATE")
        return out

    def when(self, subject: str) -> str:
        if self.take("ANY"):
            return ""
        if subject == "True":
            return self.condition()
        no = self.take("NOT")
        low = self.expression()
        if self.take("THRU") or self.take("THROUGH"):
            test = f"{subject} >= {low} and {subject} <= {self.expression()}"
            return f"not ({test})" if no else test
        return f"{subject} {'!=' if no else '=='} {low}"

    def do_perform(self):
        body = None
        if self.tok in self.names:
            first = self.paragraph()
            target = first
            if self.take("THRU") or self.take("THROUGH"):
                target += ", " + self.paragraph()
            body = [f"w.perform({target})"]
        after = False
        if self.take("WITH") or self.tok == "TEST":
            self.need("TEST")
            after = self.next() == "AFTER"
        if self.take("UNTIL"):
            test, before, step = self.condition(), [], []
        elif self.take("VARYING"):
            counter = self.field()
            self.need("FROM")
            before = [call(self.f("move"), [self.expression(), counter])]
            self.need("BY")
            by = self.expression()
            step = [call(self.f("subtract" if by.startswith("-") else "add"), [by.lstrip("-"), counter])]
            self.need("UNTIL")
            test = self.condition()
            if self.tok == "AFTER":
                self.stop("VARYING AFTER")
        elif self.is_operand() and body is not None and self.toks[self.i + 1] == "TIMES":
            self.stop("TIMES")
        elif body is not None:
            return body
        else:
            self.stop("PERFORM")
        if body is None:
            self.loops += 1
            body = self.block()
            self.loops -= 1
            self.need("END-PERFORM")
            if self.leaves and not self.loops and self.tok != ".":
                self.stop("more in the sentence NEXT SENTENCE leaves")
            self.leaves = self.leaves and self.loops > 0
        if after:
            return [*before, "while True:", *indented([*body, f"if {test}:", "    break", *step])]
        return [*before, f"while {negated(test)}:", *indented([*body, *step])]

    def do_call(self):
        name = self.literal(self.next()) if self.tok[0] in "'\"" else self.field()
        args = []
        if name == "'CEE3ABD'" and not self.take("USING"):
            return ["w.abend()"]
        self.skip("USING")
        while self.tok != "RETURNING" and (self.is_operand() or self.tok in ("BY", "REFERENCE", "CONTENT")):
            if self.tok in ("BY", "REFERENCE", "CONTENT"):
                self.i += 1
                continue
            args.append(self.literal(self.next()) if self.tok[0] in "'\"" else self.field() if self.tok != "LENGTH" else self.expression())
        if self.take("RETURNING"):
            self.need("LG-ACT")
        self.take("END-CALL")
        if name == "'CEE3ABD'":
            return [call("w.abend", args[:1])]
        if name == "'MVSWAIT'":
            return ["pass  # CALL MVSWAIT: off the mainframe there is nothing to wait for"]
        if name == "'LGEXEC'":
            c = self.commands[args[0][1:-1]]
            return [f"# EXEC {c.kind} {c.verb}", call("w.exec", args)]
        return [call("w.call", [name, *args])]

    def do_string(self):
        parts = []
        while not self.take("INTO"):
            group = []
            while not self.take("DELIMITED"):
                group.append(self.expression())
            self.skip("BY")
            if self.take("SIZE"):
                parts += group
            else:
                stop = self.expression()
                parts += [f"({g}, {stop})" for g in group]
        target = self.field()
        if self.take("WITH", "POINTER") or self.take("POINTER"):
            parts.append(f"pointer={self.field()}")
        if self.tok in ("ON", "OVERFLOW"):
            self.stop("STRING ON OVERFLOW")
        self.take("END-STRING")
        return [call(self.f("string_into"), [target, *parts])]

    def do_unstring(self):
        source = self.field()
        self.need("DELIMITED")
        self.skip("BY")
        delimiter = self.expression()
        self.need("INTO")
        out = [call(self.f("unstring"), [source, delimiter, *self.fields()])]
        self.take("END-UNSTRING")
        return out

    def do_inspect(self):
        target = self.field()
        if self.take("CONVERTING"):
            old = self.expression()
            self.need("TO")
            return [call(self.f("convert"), [target, old, self.expression()])]
        if self.take("REPLACING"):
            args = []
            while self.tok in ("ALL", "CHARACTERS"):
                if self.take("CHARACTERS", "BY"):
                    args.append(f"others={self.expression()}")
                    continue
                self.need("ALL")
                old = self.expression()
                self.need("BY")
                args.append(f"({old}, {self.expression()})")
            return [call(self.f("replace"), [target, *args])]
        self.need("TALLYING")
        counts = []
        while self.tok in self.layout.names:
            counter = self.field()
            self.need("FOR")
            values = []
            while self.take("ALL") or (values and self.is_operand() and self.toks[self.i + 1] != "FOR"):
                values.append(self.expression())
            counts.append(f"({counter}, [{', '.join(values)}])")
        return [call(self.f("tally"), [target, *counts])]

    def do_search(self):
        """SEARCH ALL: the table is in order, so looking through it from the start finds the same row."""
        self.need("ALL")
        table = self.next()
        item = self.layout.find(table)
        index = next(k for k, t in self.layout.indexes.items() if t == table)
        missing = self.block() if self.take("AT", "END") else ["pass"]
        self.need("WHEN")
        test = self.condition()
        found = self.block()
        self.need("END-SEARCH")
        w = f'w["{index}"]'
        return [f"for row in range(1, {item.times + 1}):", *indented([call(self.f("move"), ["row", w]), f"if {test}:", *indented([*found, "break"])]),
                "else:", *indented(missing)]

    def do_open(self):
        out = []
        while self.tok in ("INPUT", "OUTPUT", "I-O"):
            mode = self.next()
            while self.tok in self.files:
                out.append(f'w.open("{self.next()}", "{mode}")')
        return out

    def do_close(self):
        out = []
        while self.tok in self.files:
            out.append(f'w.close("{self.next()}")')
        return out

    def do_read(self):
        fd = self.next()
        self.skip("NEXT", "RECORD")
        into = f", {self.field()}" if self.take("INTO") else ""
        if self.take("KEY"):
            self.skip("IS")
            self.field()  # the key it is read by anyway
        out = self.outcome(f'w.{"find" if len(self.files[fd]) > 3 and self.files[fd][3] else "read"}("{fd}"{into})')
        self.take("END-READ")
        return out

    def outcome(self, call_: str) -> list[str]:
        """A file statement with what to do when it worked and when it did not."""
        good, bad = [], []
        while True:
            if self.take("NOT", "INVALID", "KEY") or self.take("NOT", "AT", "END"):
                good = self.block({"INVALID", "AT", "NOT"})
            elif self.take("INVALID", "KEY") or self.take("AT", "END"):
                bad = self.block({"INVALID", "AT", "NOT"})
            else:
                break
        good = [] if good == ["pass"] else good
        if good:
            return [f"if {call_}:", *indented(good), *(["else:", *indented(bad)] if bad else [])]
        return [f"if not {call_}:", *indented(bad)] if bad else [call_]

    def do_write(self, verb: str = "write"):
        record = self.next()
        fd = next((fd for fd, f in self.files.items() if f[1] == record), None)
        if fd is None:
            self.stop("WRITE of a record that is not the first one of its file")
        out = [call(self.f("move"), [self.expression(), f'w["{record}"]'])] if self.take("FROM") else []
        out += self.outcome(f'w.{verb}("{fd}")')
        self.take(f"END-{verb.upper()}")
        return out

    def do_rewrite(self):
        return self.do_write("rewrite")

    # the program
    def convert(self) -> str:
        self.need("PROCEDURE")
        self.need("DIVISION")
        using = []
        if self.take("USING"):
            while self.tok != ".":
                using.append(str(self.next()))
        self.need(".")
        paragraphs = []
        while self.tok:
            if self.tok in self.names and self.toks[self.i + 1] == ".":
                name = self.next()
                self.next()
            elif not paragraphs:
                name = Tok("PROCEDURE DIVISION")
                name.line, name.copybook = self.tok.line, self.tok.copybook
            else:
                self.stop("no paragraph")
            self.here = str(name)
            paragraphs.append((name, self.sentences(name)))
        outline = {p["name"]: p for p in _outline(self.mid)}
        body, listed = [], []
        for name, statements in paragraphs:
            fn = function_name(name)
            listed.append(fn)
            body += ["", "", *self.traced(name, statements, outline), ""][:-1]
        return self.page(using, body, listed)

    def sentences(self, paragraph: str) -> list[tuple[int, int, str, list[str]]]:
        """(first line, last line, copybook, Python) of every statement up to the next paragraph."""
        out = []
        while self.tok and not (self.tok in self.names and self.toks[self.i - 1] == "." and self.toks[self.i + 1] == "."):
            if self.take("."):
                continue
            first, start = self.tok, self.i
            code = self.statement()
            last = max(self.ends.get(t.line, t.line) for t in self.toks[start:self.i] if t.copybook == first.copybook)
            out.append((first.line, last, first.copybook, code))
        return out

    def traced(self, name: Tok, statements, outline) -> list[str]:
        """The function of one paragraph, with a TRACE comment for it and one for each longer statement in it."""
        if name.copybook:
            head = [f"# Copybook {name.copybook} L{name.line} ({name})"]
        else:
            p = outline[name]
            head = [f"# TRACE: COBOL L{p['start']}-L{p['end']} ({name})"]
        out, open_chunk, before = [], False, 0
        useful = [s for s in statements if s[3] != ["pass"]]
        for a, b, copybook, code in useful:
            long = len(code) > 2 or code[0].startswith("#")
            long = long and a != before  # what a command is followed by, on its own line, belongs to it
            if len(useful) > 1 and not copybook and not name.copybook and a != before and (long or not open_chunk):
                end = b if long else max([b, *[s[1] for s in _run_from(useful, a)]])
                out.append(f"# TRACE: COBOL L{a}-L{end} ({name})")
            open_chunk, before = not long and a != before, a
            out += code
        return [*head, f"def {function_name(name)}(w):", *[x for l in indented(out or ["pass"]) for x in folded(l)]]

    def page(self, using: list[str], body: list[str], listed: list[str]) -> str:
        title = " ".join(programs_summary(self.mid).split())
        imports = sorted(self.used - {"Decimal"} | {"Program", "play"}, key=str.lower)
        head = [f'"""Python translation of {self.mid}{title}.', "",
                "Written by rule by runner/cobol2py.py, not by hand and not by an AI: one function per paragraph, one statement per",
                *(['statement. translations/_machine.py holds what the statements do."""'] if self.mid in programs.UPLOADED else
                  ["statement. translations/_machine.py holds what the statements do, and the files. The translations in other",
                   'languages are made from this one (runner/polyglot.py)."""'] if self.mid in batch() else
                  ["statement. translations/_machine.py holds what the statements do. The commands to CICS, DB2, IMS and MQ go to",
                   'LegacyGuard\'s stand-in for them (runner/region.py), the same one the original runs on."""'])]
        if "Decimal" in self.used:
            head += ["from decimal import Decimal", ""]
        if '"""' in self.data:
            raise Unknown(f"{self.mid}: a VALUE holds three quotes in a row")
        head += wrap("from translations._machine import (", imports, ")")
        head += ["", 'DATA = r"""', *self.data.split("\n"), '"""']
        tail = ["", "", *wrap(f'PROGRAM = Program("{self.mid}", DATA, [', listed, f"], using={tuple(using)!r}" + (f", files={self.files!r}" if self.files else "") + ")"),
                "", "", "def run(files: dict) -> dict:", "    return play(PROGRAM, files)", ""]
        return "\n".join([*head, *body, *tail])


def _run_from(statements, first: int):
    """The short statements that follow each other, from the one on line first."""
    out, on = [], False
    for s in statements:
        on = on or s[0] == first
        if on:
            if len(s[3]) > 2 or s[3][0].startswith("#") or s[2]:
                break
            out.append(s)
    return out


def _outline(mid: str) -> list[dict]:
    from runner import trace
    return trace.index(mid)["paragraphs"]


def programs_summary(mid: str) -> str:
    m = re.search(r"\*\s*Function\s*:?\s*(.+)", programs.patched_source(mid), re.I)
    return f": {m[1].strip().strip('*').strip().rstrip('.')}" if m else ""


def function_name(paragraph: str) -> str:
    n = paragraph.lower().replace(" ", "_").replace("-", "_")
    return f"p_{n}" if n[0].isdigit() or n in TAKEN or keyword.iskeyword(n) else n


def repr_(name: str) -> str:
    return f'"{name}"'


def indented(lines: list[str]) -> list[str]:
    return ["    " + l for l in lines]


def body_only(lines: list[str]) -> list[str]:
    return [l[4:] for l in lines]


def joined(tests: list[str]) -> str:
    return " or ".join(f"({t})" if len(tests) > 1 and " and " in t else t for t in tests)


def negated(test: str) -> str:
    return f"not ({test})"


def call(fn: str, args: list[str]) -> str:
    return f"{fn}({', '.join(args)})"


def folded(line: str) -> list[str]:
    """A call too long for one line, cut at its commas."""
    if len(line) <= WIDTH or line.lstrip().startswith("#"):
        return [line]
    pad = " " * (len(line) - len(line.lstrip()) + 4)
    text, quoted, cuts = line, "", []
    for i, c in enumerate(text):
        if quoted:
            quoted = "" if c == quoted and text[i - 1] != "\\" else quoted
        elif c in "'\"":
            quoted = c
        elif text.startswith((", ", " or ", " and "), i) and (c == "," or text.lstrip().startswith(("if ", "elif ", "while "))):
            cuts.append(i + 1)
    # a condition may only be cut inside brackets
    if text.lstrip().startswith(("if ", "elif ", "while ")):
        word, rest = text.lstrip().split(" ", 1)
        lead = text[:len(text) - len(text.lstrip())] + word + " ("
        shift = len(lead) - (len(text) - len(rest))
        text, cuts = lead + rest[:-1] + "):", [c + shift for c in cuts]
        pad += "    "
    out, at = [], 0
    for k, c in enumerate(cuts):
        after = cuts[k + 1] if k + 1 < len(cuts) else len(text)
        if after - at + (len(pad) if at else 0) > WIDTH:
            out.append((pad if at else "") + text[at:c].strip(" " if at else ""))
            at = c
    return [*[l.rstrip() for l in out], (pad if at else "") + (text[at:].strip() if at else text)]


def wrap(start: str, items: list[str], end: str) -> list[str]:
    """A long list over several lines."""
    if len(start + ", ".join(items) + end) <= WIDTH:
        return [start.replace("import (", "import ") + ", ".join(items) + (end if "import (" not in start else "")]
    out, line = [start], "   "
    for i, x in enumerate(items):
        x += "," if i < len(items) - 1 else ""
        if len(line) + len(x) + 1 > WIDTH:
            out.append(line)
            line = "   "
        line += " " + x
    return [*out, line + end]


def convert(mid: str) -> str:
    return Converter(mid, expanded(mid)).convert()


def converted() -> list[str]:
    """The programs that run on the stand-in. Their Python translation is the one written here."""
    return [m for m, k in programs.BATCH.items() if k == "region"]


def batch() -> list[str]:
    """The others have a shorter Python translation by hand. What is written here, in translations/by_rule, is what their
    translations in other languages start from (runner/polyglot.py). CBACT04C has its own of those too."""
    return [*(m for m, k in programs.BATCH.items() if k != "region" and m != "CBACT04C"), *programs.SUBROUTINE_OF]


def path_of(mid: str) -> Path:
    return ROOT / "translations" / ("by_rule" if mid in batch() else "") / f"{mid.lower()}.py"


if __name__ == "__main__":
    for m in sys.argv[1:] or [*converted(), *batch()]:
        out = path_of(m)
        out.write_text(convert(m), encoding="utf-8", newline="\n")
        print(m, len(out.read_text(encoding="utf-8").split("\n")), "lines")
