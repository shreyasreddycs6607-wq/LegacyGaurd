"""Test inputs that reach a chosen comparison and stand exactly on its limit. No AI, and nothing is run here.

A check for the credit score is reached only by someone whose age, identity and income pass first. This reads the
conditions on the way there, through nested IFs and performed paragraphs, and changes the inputs one at a time until
they all hold. What the program then answers is not guessed: the original decides that when it runs.
"""
import re
import time
from decimal import Decimal, InvalidOperation

from engine.knowledge import parser
from engine.pipeline import program

NAME = r"[A-Z0-9]*[A-Z][A-Z0-9-]*"
TOKEN = re.compile(rf"\"[^\"]*\"|'[^']*'|{NAME}|\d+(?:\.\d+)?|>=|<=|<>|\*\*|[-+*/()=<>]")
ZERO, BLANK = {"ZERO", "ZEROS", "ZEROES"}, {"SPACE", "SPACES"}
SEARCH, SECONDS = 14, 10  # steps for one input, and time for a whole program


class Unknown(Exception):
    """Something this reader does not follow. The caller leaves that comparison out."""


def _statements(text: str) -> list[tuple[int, str]]:
    """(line, statement) from the PROCEDURE DIVISION, continued lines joined."""
    out, on = [], False
    for n, raw in parser.normalize(parser.physical(text)):
        s = raw.strip().rstrip(".")
        if s.upper().startswith("PROCEDURE DIVISION"):
            on = True
        elif on and s:
            first = s.split()[0].upper()
            if first in parser.VERBS or first.startswith("END-") or raw.startswith("       ") and not raw.startswith("        "):
                out.append((n, s))
            elif out:
                out[-1] = (out[-1][0], out[-1][1] + " " + s)
    return [(n, " ".join(s.split())) for n, s in out]


class Reader:
    def __init__(self, source: str, books: str, analysis: dict):
        self.a, self.code, self.ways, self.split, self.end = analysis, _statements(source), {}, {}, time.monotonic() + SECONDS
        self.fields = program.accepted_fields(source + "\n" + books)
        self.inputs = {f["number"] or f["name"]: f for f in self.fields}
        self.typed = {f["name"]: f for f in self.fields}  # the text as it was typed in, before NUMVAL
        self.fixed = {m[1].upper(): m[2].rstrip(".").strip("\"'") for m in re.finditer(rf"^\s+\d\d\s+({NAME})\s+PIC\s+\S+\s+VALUE\s+(\S+)", source + "\n" + books, re.I | re.M)}
        self.sets: dict[str, list[tuple[int, list[str]]]] = {}
        for n, s in self.code:
            if m := re.match(rf"COMPUTE\s+({NAME})\s*(?:ROUNDED\s*)?=\s*(.+)", s, re.I):
                self.sets.setdefault(m[1].upper(), []).append((n, TOKEN.findall(m[2].upper()) if "FUNCTION" not in m[2].upper() else []))
            elif m := re.match(r"MOVE\s+(\"[^\"]*\"|'[^']*'|\S+)\s+TO\s+(.+)", s, re.I):
                for to in re.findall(NAME, m[2].upper()):
                    self.sets.setdefault(to, []).append((n, [m[1] if m[1][0] in "\"'" else m[1].upper()]))

    # --- values ---

    def value(self, name: str, inputs: dict, depth: int = 0):
        if depth > 12:
            raise Unknown(name)
        if name[0] in "\"'":
            return name[1:-1]
        if re.fullmatch(r"\d+(\.\d+)?", name):
            return Decimal(name)
        if name in ZERO:
            return Decimal(0)
        if name in BLANK:
            return ""
        if name in self.inputs:
            return inputs[self.inputs[name]["name"]] if self.inputs[name]["number"] is None else Decimal(inputs[self.inputs[name]["name"]])
        if name in self.typed:
            return inputs[name]
        for line, tokens in reversed(self.sets.get(name, [])):
            if tokens and all(self.holds(g, inputs, depth + 1) for g in self.way(line)):
                return self.calculate(tokens, inputs, depth + 1)
        if name in self.fixed and name not in self.sets:
            try:
                return Decimal(self.fixed[name])
            except InvalidOperation:
                return self.fixed[name]
        raise Unknown(name)

    def calculate(self, tokens: list[str], inputs: dict, depth: int):
        left = list(tokens)

        def atom():
            if not left:
                raise Unknown("expression")
            t = left.pop(0)
            if t == "(":
                v = total()
                if not left or left.pop(0) != ")":
                    raise Unknown("expression")
                return v
            if t in "+-":
                return atom() * (1 if t == "+" else -1)
            return self.value(t, inputs, depth)

        def product():
            v = atom()
            while left and left[0] in ("*", "/"):
                if left.pop(0) == "*":
                    v = v * atom()
                elif d := atom():
                    v = v / d
                else:
                    raise Unknown("division by zero")
            return v

        def total():
            v = product()
            while left and left[0] in ("+", "-"):
                v = v + product() if left.pop(0) == "+" else v - product()
            return v
        try:
            v = total()
        except TypeError:
            raise Unknown("text in a calculation") from None
        if left:
            raise Unknown(left[0])
        return v

    # --- conditions ---

    @staticmethod
    def parts(condition: str) -> tuple[str, list[tuple[str, str, str]]]:
        """("AND" or "OR", comparisons). Raises Unknown for anything else."""
        text = " ".join(condition.upper().rstrip(".").split()) if '"' not in condition and "'" not in condition else " ".join(condition.rstrip(".").split())
        for words, op in program.OPS.items():
            text = text.replace(words, op)
        text = re.sub(r"\bNOT\s*=", "<>", text)
        joins = set(re.findall(r"\b(AND|OR)\b", re.sub(r"\"[^\"]*\"|'[^']*'", "", text)))
        if len(joins) > 1 or "(" in text or re.search(r"\bNOT\b", text):
            raise Unknown(condition)
        out = []
        for p in re.split(r"\s+(?:AND|OR)\s+", text):
            m = re.fullmatch(rf"({NAME})\s*(>=|<=|<>|=|>|<)\s*([+-]?\d+(?:\.\d+)?|{NAME}|\"[^\"]*\"|'[^']*')", p)
            if not m:
                raise Unknown(p)
            out.append((m[1], m[2], m[3]))
        return joins.pop() if joins else "AND", out

    def read(self, condition: str) -> tuple[str, list]:
        if condition not in self.split:
            self.split[condition] = self.parts(condition)
        return self.split[condition]

    def compare(self, c: tuple[str, str, str], inputs: dict, depth: int = 0) -> bool:
        a, b = self.value(c[0], inputs, depth), self.value(c[2], inputs, depth)
        if isinstance(a, str) != isinstance(b, str):
            raise Unknown(c[0])
        if isinstance(a, str):
            a, b = a.rstrip(), b.rstrip()
        return {"=": a == b, "<>": a != b, ">": a > b, "<": a < b, ">=": a >= b, "<=": a <= b}[c[1]]

    def holds(self, goal: dict, inputs: dict, depth: int = 0) -> bool:
        if goal["kind"] == "case":
            v = self.value(goal["field"], inputs, depth)
            hit = lambda w: v == (self.value(w, inputs, depth))
            return hit(goal["is"]) if goal["is"] else not any(map(hit, goal["none_of"]))
        if goal["kind"] == "distance":
            return self.value(goal["left"], inputs) - self.value(goal["right"], inputs) == goal["by"]
        join, cs = self.read(goal["condition"])
        return (all if join == "AND" else any)(self.compare(c, inputs, depth) for c in cs) == goal["want"]

    def way(self, line: int, seen: tuple = ()) -> list[dict]:
        if (line, seen) not in self.ways:
            self.ways[line, seen] = self._way(line, seen)
        return self.ways[line, seen]

    def _way(self, line: int, seen: tuple) -> list[dict]:
        """What must hold for a line to run: the arms around it, and those around the one PERFORM that leads to it."""
        out = []
        para = next((p for p in self.a["paragraphs"] if p["start"] <= line <= p["end"]), None)
        if para and para["name"] not in seen and para != self.a["paragraphs"][0]:
            calls = [n for n, s in self.code if re.match(rf"PERFORM\s+{re.escape(para['name'])}$", s, re.I)]
            if calls:
                out += self.way(calls[0], (*seen, para["name"]))
        for b in self.a["branches"]:
            for arm in b["arms"]:
                if arm["start"] and arm["start"] <= line <= arm["end"]:
                    out.append(self._arm(b, arm))
        return out

    def _arm(self, b: dict, arm: dict) -> dict:
        if b["kind"] == "IF":
            return {"kind": "if", "condition": b["condition"], "want": arm["id"].endswith(".then")}
        whens = [a["when"] for a in b["arms"] if a["when"] != "OTHER"]
        if any(" " in w.strip() for w in whens) or not re.fullmatch(NAME, b["condition"].strip().upper()):
            raise Unknown(b["condition"])
        return {"kind": "case", "field": b["condition"].strip().upper(), "is": None if arm["when"] == "OTHER" else arm["when"], "none_of": whens}

    # --- looking for inputs ---

    def fits(self, f: dict, v: Decimal) -> bool:
        s = f["size"]
        return v == v.quantize(Decimal(1).scaleb(-s["decimals"])) and abs(v) < Decimal(10) ** s["digits"] and (v >= 0 or s["signed"])

    def show(self, f: dict, v: Decimal) -> str:
        return f"{v:.{f['size']['decimals']}f}"

    def words(self, f: dict) -> list[str]:
        """What the program compares a text field with, and something it does not know."""
        found = [q for b in self.a["branches"] for q in re.findall(rf"\b{re.escape(f['name'])}\s*(?:NOT\s*)?(?:=|<>)\s*[\"']([^\"']*)[\"']", b["condition"])]
        found += [a["when"].strip("\"'") for b in self.a["branches"] if b["kind"] == "EVALUATE" and b["condition"].strip().upper() == f["name"] for a in b["arms"] if a["when"] != "OTHER"]
        size = (f["text"] or {}).get("text", 1)
        return [*dict.fromkeys(found), next(w[:size] for w in ("X", "Z", "?") if w not in found)]

    def _offers(self, goal: dict, inputs: dict):
        """Changes of one input that could make a goal hold."""
        if goal["kind"] == "distance":
            pairs = [(goal["left"], goal["right"], [goal["by"]])]
        elif goal["kind"] == "case":
            pairs = []
        else:
            pairs = [(l, r, None) for l, _, r in self.read(goal["condition"])[1]]
        for f in self.fields:
            if f["number"] is None:
                for w in [*self.words(f), *(inputs[g["name"]] for g in self.fields if g["number"] is None and g is not f)]:
                    yield {f["name"]: w}
                continue
            step, now = Decimal(1).scaleb(-f["size"]["decimals"]), Decimal(inputs[f["name"]])
            if goal["kind"] == "case":
                for w in goal["none_of"]:
                    if re.fullmatch(r"\d+", w):
                        yield {f["name"]: self.show(f, Decimal(w))}
                yield {f["name"]: self.show(f, Decimal(0))}
            for l, r, by in pairs:
                try:
                    gap = lambda x: self.value(l, {**inputs, f["name"]: self.show(f, x)}) - self.value(r, {**inputs, f["name"]: self.show(f, x)})
                    here, slope = gap(now), gap(now + 1) - gap(now)
                    if not slope:
                        continue
                    for d in by or (25 * step, -25 * step, step, -step, 0):
                        x = (now + (d - here) / slope).quantize(step)
                        if self.fits(f, x):
                            yield {f["name"]: self.show(f, x)}
                except (Unknown, TypeError, InvalidOperation):
                    continue

    def _short(self, goal: dict, x: dict) -> int:
        """How many comparisons still stand in the way of a goal. Two at once would hide the progress of the first."""
        if self.holds(goal, x):
            return 0
        if goal["kind"] != "if":
            return 1
        join, cs = self.read(goal["condition"])
        every = (join == "AND") == goal["want"]
        return sum(self.compare(c, x) != goal["want"] for c in cs) if every else 1

    def solve(self, goals: list[dict], start: dict) -> dict | None:
        """Inputs for which every goal holds, or None when the search does not find any."""
        def missed(x):
            out = []
            for g in goals:
                try:
                    out += [g] * self._short(g, x)
                except (Unknown, TypeError, InvalidOperation):
                    out += [g] * 3  # off the way on which the value is worked out, or not readable at all
            return out
        now, left = start, missed(start)
        for _ in range(SEARCH):
            if not left:
                return now
            if time.monotonic() > self.end:
                return None
            best = None
            for g in left:
                for change in self._offers(g, now):
                    x = {**now, **change}
                    m = missed(x)
                    if best is None or len(m) < len(best[1]):
                        best = (x, m)
            if best is None or len(best[1]) >= len(left):
                return None
            now, left = best
        return None if left else now

    def start(self) -> dict:
        out = {}
        for i, f in enumerate(self.fields):
            if f["number"] and "DATE" in f["number"] and f["size"]["digits"] == 8:
                out[f["name"]] = "20260615"
            elif f["number"]:
                out[f["name"]] = self.show(f, min(Decimal(1000) / 4 ** i, Decimal(10) ** f["size"]["digits"] - 1).quantize(Decimal(1).scaleb(-f["size"]["decimals"])))
            else:
                size, words = (f["text"] or {}).get("text", 1), self.words(f)
                out[f["name"]] = words[0] if len(words) > 1 else f"{chr(65 + i % 26)}{i + 1}"[:size]
        return out


def cases(source: str, books: str, analysis: dict) -> tuple[dict | None, list[dict]]:
    """(an input that gets as far as possible, [{title, category, line, input_data}])"""
    r = Reader(source, books, analysis)
    if not r.fields:
        return None, []
    base, out = r.start(), []

    def attempt(goals, title, category, line):
        try:
            if x := r.solve(goals, base):
                out.append({"title": title, "category": category, "line": line, "input_data": x})
                return x
        except Unknown:
            pass
    # The ordinary case is the longest way through the checks.
    deep = []
    for b in analysis["branches"]:
        for arm in b["arms"]:
            try:
                goals = [*r.way(b["line"]), r._arm(b, arm)]
                if arm["start"] and len(goals) >= len(deep) and r.solve(goals, base):
                    deep = goals
            except Unknown:
                continue
    base = r.solve(deep, base) or base
    for b in analysis["branches"]:
        line = b["line"]
        try:
            way = r.way(line)
            if b["kind"] == "EVALUATE":
                for arm in b["arms"]:
                    attempt([*way, r._arm(b, arm)], f"{b['condition']} is {arm['when'] if arm['when'] != 'OTHER' else 'something else'}", "branch", line)
                continue
            join, parts = r.parts(b["condition"])
        except Unknown:
            continue
        for i, (left, op, right) in enumerate(parts):
            others = [{"kind": "if", "condition": " ".join(c), "want": join == "AND"} for j, c in enumerate(parts) if j != i]
            shown = f"{right} ({r.fixed[right]})" if right in r.fixed and right not in r.sets else right
            try:
                numeric = not isinstance(r.value(left, base), str)
            except (Unknown, InvalidOperation):
                continue
            if not numeric:
                for want in (True, False):
                    attempt([*way, *others, {"kind": "if", "condition": f"{left} = {right}", "want": want}], f"{left} is {'' if want else 'not '}{shown}", "branch", line)
                continue
            step = min((Decimal(1).scaleb(-f["size"]["decimals"]) for f in r.fields if f["number"] and _moves(r, left, right, f, base)), default=None)
            for words, by in (("is just below", -1), ("is exactly", 0), ("is just above", 1)) if step else ():
                attempt([*way, *others, {"kind": "distance", "left": left, "right": right, "by": by * step}], f"{left} {words} {shown}", "boundary", line)
    return base, out


def _moves(r: Reader, left: str, right: str, f: dict, x: dict) -> bool:
    """Whether an input changes the distance between the two sides."""
    try:
        gap = lambda y: r.value(left, y) - r.value(right, y)
        return gap(x) != gap({**x, f["name"]: r.show(f, Decimal(x[f["name"]]) + 1)})
    except (Unknown, TypeError, InvalidOperation):
        return False
