"""Programs that need CICS, DB2, IMS or MQ, made to compile on GnuCOBOL.

Each EXEC CICS / SQL / DLI block becomes one CALL to runner/harness/LGEXEC.c, which asks runner/region.py what
happened. The COBOL between the blocks is compiled as it is, and no line moves, so coverage maps to the original.
No AI here.
"""
import re
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

from runner.copybook import Field, parse, parse_code
from runner.paths import BUILD, CPY, HARNESS

SCREEN_CPY = BUILD / "mfcpy"  # translated copybooks, plus the IBM ones in runner/harness/cpy
WIDTH = 230                   # generated lines may be this long (cobc -ftext-column)
EXEC = re.compile(r"\bEXEC\s+(CICS|SQL|DLI)\b(.*?)\bEND-EXEC\b", re.I | re.S)
RESP = {"NORMAL": 0, "ERROR": 1, "FILENOTFOUND": 12, "NOTFND": 13, "DUPREC": 14, "DUPKEY": 15, "INVREQ": 16, "IOERR": 17,
        "ENDFILE": 20, "LENGERR": 22, "PGMIDERR": 27, "MAPFAIL": 36, "QIDERR": 44}


@dataclass
class Command:
    """One EXEC block: what the region needs to carry it out."""
    kind: str                                   # CICS, SQL or DLI
    verb: str                                   # READ, SEND, GU...; for SQL the first word of the statement
    line: int
    args: dict[str, int] = field(default_factory=dict)   # option -> parameter number of the CALL
    flags: set[str] = field(default_factory=set)
    sql: str = ""                               # with ? for every host variable
    binds: list[tuple] = field(default_factory=list)     # parameters bound to the ?s: (n,) or (length n, text n)
    into: list[tuple] = field(default_factory=list)      # parameters a SELECT INTO or FETCH fills
    cursor: str = ""


def needs_region(text: str) -> bool:
    return bool(re.search(r"EXEC\s+(CICS|SQL|DLI)|'CBLTDLI'|'MQOPEN'", text, re.I))


def _body(line: str) -> str:
    """Columns 8-72, or nothing for a comment."""
    return "" if len(line) < 8 or line[6] in "*/" else line[7:72].rstrip()


def _options(text: str) -> list[tuple[str, str | None]]:
    """[(NAME, value or None)] from "READ DATASET (X) RIDFLD(Y (1:2)) UPDATE"."""
    out, i = [], 0
    while m := re.compile(r"\s*([A-Z][\w-]*)\s*", re.I).match(text, i):
        i, value = m.end(), None
        if i < len(text) and text[i] == "(":
            depth, start = 0, i + 1
            while True:
                depth += {"(": 1, ")": -1}.get(text[i], 0)
                i += 1
                if depth == 0:
                    break
            value = " ".join(text[start:i - 1].split())
            while value.startswith("(") and value.endswith(")"):  # PSB((PSB-NAME))
                value = value[1:-1].strip()
        out.append((m.group(1).upper(), value))
    return out


class _Translator:
    def __init__(self, name: str, text: str, everything: str):
        self.name, self.lines = name, text.split("\n")
        self.commands: dict[str, Command] = {}
        self.cursors: dict[str, str] = {}
        self.varchar = {m.group(1).upper() for m in re.finditer(
            r"\b\d+\s+([\w-]+)\s*\.\s*49\s+\1-LEN\b", everything, re.I)}
        label = re.search(r"HANDLE\s+ABEND\s+LABEL\s*\(\s*([\w-]+)", everything, re.I)
        self.on_abend = label.group(1) if label else None
        cond = re.search(r"HANDLE\s+CONDITION\s+PGMIDERR\s*\(\s*([\w-]+)", everything, re.I)
        self.on_pgmid = cond.group(1) if cond else None

    def call(self, cmd: Command, params: list[str]) -> list[str]:
        key = f"{self.name}:{cmd.line}"
        self.commands[key] = cmd
        parts = [f"CALL 'LGEXEC' USING '{key}'", *params, "RETURNING LG-ACT"]
        if cmd.kind == "CICS":
            if cmd.verb == "LINK":
                parts.append(f"IF LG-ACT = 2 CALL {params[cmd.args['PROGRAM'] - 2]} USING {params[cmd.args['COMMAREA'] - 2]} END-IF")
            if cmd.verb in ("RETURN", "XCTL", "ABEND") or not cmd.flags & {"NOHANDLE", "RESP"}:
                parts.append("IF LG-ACT = 1 GOBACK END-IF")
                if self.on_abend:
                    cmd.flags.add("ON-ABEND")
                    parts.append(f"IF LG-ACT = 3 GO TO {self.on_abend} END-IF")
                if self.on_pgmid and cmd.verb == "XCTL":
                    cmd.flags.add("ON-PGMIDERR")
                    parts.append(f"IF LG-ACT = 4 GO TO {self.on_pgmid} END-IF")
        return parts

    def cics(self, body: str, line: int) -> list[str]:
        opts = _options(body)
        cmd = Command("CICS", opts[0][0], line)
        if cmd.verb == "HANDLE":
            return ["CONTINUE"]  # the handlers are wired into each command (see call)
        if cmd.verb == "RECEIVE" and "INTO" not in dict(opts):
            opts.append(("INTO", dict(opts)["MAP"].strip("'") + "I"))
        params = ["EIBRESP", "EIBRESP2"]
        for name, value in opts:
            if value is None or name == "KEYLENGTH" or (name == "LENGTH" and value.upper().startswith("LENGTH OF")):
                cmd.flags.add(name)
                continue
            cmd.flags.add(name)
            params.append(value)
            cmd.args["DATASET" if name == "FILE" else name] = len(params) + 1
        return self.call(cmd, params)

    def dli(self, body: str, line: int) -> list[str]:
        opts = _options(re.sub(r"\bUSING\b", "", body, flags=re.I))
        cmd, params, seg = Command("DLI", opts[0][0], line), ["DIBSTAT"], None
        for name, value in opts:
            if name == "SEGMENT":  # a parent, then the segment itself: the last one is what the command is about
                seg = value.upper()
                cmd.flags.add(seg)
            elif name in ("INTO", "FROM"):
                params.append(value)
                cmd.args[name] = len(params) + 1
            elif name == "WHERE":
                params.append(value.split("=")[1].strip())
                cmd.args[f"WHERE {seg}"] = len(params) + 1
        cmd.sql = seg or ""
        return self.call(cmd, params)

    def _host(self, sql: str, params: list[str], into: list[tuple]) -> str:
        def sub(m):
            name = m.group(1)
            if name.upper() in self.varchar:
                params.extend([f"{name}-LEN", f"{name}-TEXT"])
                into.append((len(params), len(params) + 1))
            else:
                params.append(name)
                into.append((len(params) + 1,))
            return "?"
        return re.sub(r":\s*([A-Z][\w-]*)", sub, sql, flags=re.I)

    def sql(self, body: str, line: int) -> list[str]:
        text = " ".join(body.split())
        up = text.upper()
        if m := re.match(r"INCLUDE\s+([\w-]+)", up):
            return [f"COPY {m.group(1)}."]
        if m := re.match(r"DECLARE\s+([\w-]+)\s+CURSOR\s+FOR\s+(.*)", text, re.I):
            self.cursors[m.group(1).upper()] = m.group(2)
            return []
        if up.startswith("DECLARE"):  # a table description; the tables are made in region.py
            return []
        cmd, params = Command("SQL", up.split()[0], line), ["SQLCODE", "SQLSTATE", "SQLERRM"]
        if m := re.match(r"(OPEN|CLOSE|FETCH)\s+([\w-]+)", up):
            cmd.cursor = m.group(2)
            if cmd.verb == "OPEN":
                cmd.sql = self._host(self.cursors[cmd.cursor], params, cmd.binds)
            elif cmd.verb == "FETCH":
                self._host(text[m.end():], params, cmd.into)
        else:
            if m := re.search(r"\bINTO\s+(:.*?)\bFROM\b", text, re.I) if cmd.verb == "SELECT" else None:
                self._host(m.group(1), params, cmd.into)
                text = text[:m.start()] + text[m.start(1) + len(m.group(1)):]
            cmd.sql = self._host(text, params, cmd.binds)
        return self.call(cmd, params)

    def run(self) -> str:
        bodies = [_body(l) for l in self.lines]
        text = "\n".join(bodies)
        starts, pos = [], 0
        for b in bodies:
            starts.append(pos)
            pos += len(b) + 1
        line_of = lambda at: next(i for i in range(len(starts) - 1, -1, -1) if starts[i] <= at)
        for m in EXEC.finditer(text):
            a, b = line_of(m.start()), line_of(m.end() - 1)
            kind = m.group(1).lower()
            parts = getattr(self, "cics" if kind == "cics" else kind)(m.group(2), a + 1)
            before, after = bodies[a][:m.start() - starts[a]], bodies[b][m.end() - starts[b]:]
            if not parts or parts[0].startswith("COPY "):
                after = after.lstrip().removeprefix(".")
            out = [before or "    "]
            for p in parts:  # as few lines as possible: each one with a statement on it would count as executable
                if len(out[-1]) + len(p) + 1 > WIDTH and len(out) <= b - a:
                    out.append("    ")
                out[-1] += p + " "
            bodies[a:b + 1] = out + [""] * (b - a + 1 - len(out))
            bodies[b] += after
        return "\n".join("" if not b else " " * 7 + b for b in self._program(bodies))

    def _program(self, bodies: list[str]) -> list[str]:
        """Give the program its EIB and its COMMAREA, and turn DFHRESP(X) into its number."""
        commarea = any(re.match(r"\s*01\s+DFHCOMMAREA\b", b, re.I) for b in bodies)
        for i, b in enumerate(bodies):
            b = re.sub(r"DFHRESP\s*\(\s*(\w+)\s*\)", lambda m: str(RESP[m.group(1).upper()]), b, flags=re.I)
            if re.match(r"WORKING-STORAGE\s+SECTION\s*\.", b, re.I):
                b += " COPY LGEIB."
            if commarea and re.match(r"PROCEDURE\s+DIVISION\s*\.", b, re.I):
                b = "PROCEDURE DIVISION USING DFHCOMMAREA."
            bodies[i] = b
        return bodies


def _everything(text: str, seen: frozenset = frozenset()) -> str:
    """A program's code with its copybooks put in, to look names up in."""
    code = " ".join(_body(l) for l in text.split("\n"))

    def sub(m):
        name = m.group(1).upper()
        p = next((d / f"{name}.cpy" for d in (CPY, HARNESS / "cpy") if (d / f"{name}.cpy").exists()), None)
        return _everything(p.read_text(encoding="latin-1"), seen | {name}) if p and name not in seen else " "
    return re.sub(r"\b(?:COPY|INCLUDE)\s+([\w-]+)", sub, code, flags=re.I)


@cache
def translate(name: str, text: str) -> tuple[str, dict[str, Command]]:
    """(COBOL for cobc with the same line numbers, its commands by CALL id)."""
    t = _Translator(name, text, _everything(text))
    return t.run(), t.commands


@cache
def copybooks() -> tuple[dict[str, str], dict[str, Command]]:
    """Every copybook as cobc should read it, and the commands inside them."""
    out, commands = {}, {}
    for p in sorted([*CPY.glob("*.cpy"), *(HARNESS / "cpy").glob("*.cpy")]):
        text = p.read_text(encoding="latin-1")
        if EXEC.search(text):
            text, cmds = translate(p.stem.upper(), text)
            commands.update(cmds)
        else:
            text = "\n".join(l[:72] for l in text.split("\n"))
        out[p.name] = text
    return out, commands


def write_copybooks() -> None:
    SCREEN_CPY.mkdir(parents=True, exist_ok=True)
    for name, text in copybooks()[0].items():
        p = SCREEN_CPY / name
        if not p.exists() or p.read_text(encoding="latin-1") != text:
            p.write_text(text, encoding="latin-1", newline="\n")


# ── what a program reads and writes, from its own source ──────────────────────

@dataclass(frozen=True)
class MapField:
    name: str
    offset: int  # of the field's 7 control bytes; the data follows
    length: int


def map_fields(copybook: str) -> list[MapField]:
    """The fields of a BMS symbolic map: 12 bytes, then per field length(2) flag(1) colour...(4) and the data."""
    code = " ".join(_body(l) for l in (CPY / f"{copybook}.cpy").read_text(encoding="latin-1").split("\n"))
    code = code.split("REDEFINES " + re.search(r"\b01\s+([\w-]+)", code).group(1))[0]
    out, at = [], 12
    for name, pic in re.findall(r"\b02\s+([\w-]+)I\s+PIC(?:TURE)?\s+(?:IS\s+)?([X9]+(?:\(\d+\))?)", code, re.I):
        m = re.fullmatch(r"([X9]+)(?:\((\d+)\))?", pic, re.I)
        n = len(m.group(1)) - 1 + int(m.group(2)) if m.group(2) else len(m.group(1))
        out.append(MapField(name.upper(), at, n))
        at += 7 + n
    return out


FILES = {  # CICS file -> (base file, record length, (key offset, length), layout copybook, unique key)
    "ACCTDAT": ("ACCTDAT", 300, (0, 11), "CVACT01Y"), "CARDDAT": ("CARDDAT", 150, (0, 16), "CVACT02Y"),
    "CUSTDAT": ("CUSTDAT", 500, (0, 9), "CVCUS01Y"), "CCXREF": ("CCXREF", 50, (0, 16), "CVACT03Y"),
    "TRANSACT": ("TRANSACT", 350, (0, 16), "CVTRA05Y"), "USRSEC": ("USRSEC", 80, (0, 8), "CSUSR01Y"),
    "CXACAIX": ("CCXREF", 50, (25, 11), "CVACT03Y"), "CARDAIX": ("CARDDAT", 150, (16, 11), "CVACT02Y"),
}
X = lambda *pairs: _run_of([(n, w, "X", 0) for n, w in pairs])


def _run_of(items) -> tuple[Field, ...]:
    out, at = [], 0
    for name, width, kind, dec in items:
        out.append(Field(name, at, width, kind, dec))
        at += width
    return tuple(out)


def _shift(fields, by: int) -> list[Field]:
    return [Field(f.name, f.offset + by, f.length, f.kind, f.decimals) for f in fields]


def _cpy(name: str) -> list[Field]:
    return parse((CPY / f"{name}.cpy").read_text(encoding="latin-1"))


SUMMARY = tuple(_cpy("CIPAUSMY"))
DETAIL = tuple([Field("ROOT-SEG-KEY", 0, 6, "SCOMP3"), *_shift(_cpy("CIPAUDTY"), 6)])
AUTHFRDS = _run_of([(n, w, "9" if k.startswith("9") else "X", d) for n, w, k, d in [
    ("CARD-NUM", 16, "X", 0), ("AUTH-TS", 26, "X", 0), ("AUTH-TYPE", 4, "X", 0), ("CARD-EXPIRY-DATE", 4, "X", 0),
    ("MESSAGE-TYPE", 6, "X", 0), ("MESSAGE-SOURCE", 6, "X", 0), ("AUTH-ID-CODE", 6, "X", 0), ("AUTH-RESP-CODE", 2, "X", 0),
    ("AUTH-RESP-REASON", 4, "X", 0), ("PROCESSING-CODE", 6, "X", 0), ("TRANSACTION-AMT", 14, "X", 0), ("APPROVED-AMT", 14, "X", 0),
    ("MERCHANT-CATAGORY-CODE", 4, "X", 0), ("ACQR-COUNTRY-CODE", 3, "X", 0), ("POS-ENTRY-MODE", 4, "X", 0),
    ("MERCHANT-ID", 15, "X", 0), ("MERCHANT-NAME", 22, "X", 0), ("MERCHANT-CITY", 13, "X", 0), ("MERCHANT-STATE", 2, "X", 0),
    ("MERCHANT-ZIP", 9, "X", 0), ("TRANSACTION-ID", 15, "X", 0), ("MATCH-STATUS", 1, "X", 0), ("AUTH-FRAUD", 1, "X", 0),
    ("FRAUD-RPT-DATE", 10, "X", 0), ("ACCT-ID", 11, "X", 0), ("CUST-ID", 9, "X", 0)]])
REPLY = X(("QUEUE", 48), ("MESSAGE", 200))
AUTH_REQUEST = X(*[(m.group(1), {"6": 6}.get(m.group(3), int(m.group(3))) if m.group(2) in "X9" else 13) for m in re.finditer(
    r"05\s+([\w-]+)\s+PIC\s+(X|9|\+9)\((\d+)\)", " ".join(_body(l) for l in (CPY / "CCPAURQY.cpy").read_text(encoding="latin-1").split("\n")))])


def region_parts(mid: str, text: str) -> dict:
    """{"files": [(key, org, modes, reclen, layout, copybook, key span)], "inputs": {name: layout}, "outputs": {...}}
    for a program that needs the region. Everything comes from the program's own source and copybooks."""
    from runner.programs import CALLEES, source_path  # programs imports this module
    code = " ".join(_body(l) for l in text.split("\n"))
    code += "".join(" " + " ".join(_body(l) for l in source_path(c).read_text(encoding="latin-1").split("\n"))
                    for c in CALLEES.get(mid, []))
    files, inputs, outputs = [], {}, {}
    cics = re.findall(r"EXEC\s+CICS\s+(.*?)END-EXEC", code, re.I | re.S)
    literal = dict(re.findall(r"([\w-]+)\s+PIC\s+X\(0?8\)\s+VALUE\s+'(\w+)\s*'", code, re.I))
    used: dict[str, set] = {}
    for c in cics:
        opts = dict(_options(c))
        ds = opts.get("DATASET") or opts.get("FILE")
        if ds and (name := literal.get(ds)) in FILES:
            verb = _options(c)[0][0]
            used.setdefault(FILES[name][0], set()).add("I-O" if verb in ("WRITE", "REWRITE", "DELETE") else "INPUT")
    for base, modes in sorted(used.items()):
        _, n, span, cb = FILES[base]
        files.append((base, "CICS FILE", {"I-O"} if "I-O" in modes else {"INPUT"}, n, tuple(_cpy(cb)), cb, span))
    if "TRANSACTION_TYPE" in code.upper():
        changed = bool(re.search(r"(INSERT\s+INTO|UPDATE|DELETE\s+FROM)\s+CARDDEMO\.TRANSACTION_TYPE", code, re.I))
        files.append(("TRANTYPE", "DB2 TABLE", {"I-O"} if changed else {"INPUT"}, 60, tuple(_cpy("CVTRA03Y")), "CVTRA03Y", (0, 2)))
        if re.search(r"DELETE\s+FROM\s+CARDDEMO\.TRANSACTION_TYPE", code, re.I):  # its foreign key can forbid the delete
            files.append(("TRANCATG", "DB2 TABLE", {"INPUT"}, 60, tuple(_cpy("CVTRA04Y")), "CVTRA04Y", (0, 6)))
    if re.search(r"INTO\s+CARDDEMO\.AUTHFRDS", code, re.I):
        files.append(("AUTHFRDS", "DB2 TABLE", {"I-O"}, sum(f.length for f in AUTHFRDS), AUTHFRDS, "AUTHFRDS", (0, 42)))
    if re.search(r"PAUTSUM0", code):
        io = {"I-O"} if re.search(r"DLI\s+(ISRT|REPL|DLET)|FUNC-ISRT\s+PAUTBPCB", code) else {"INPUT"}
        files.append(("PAUTSUM0", "IMS SEGMENT", io, 100, SUMMARY, "CIPAUSMY", (0, 6)))
        files.append(("PAUTDTL1", "IMS SEGMENT", io, 206, DETAIL, "CIPAUDTY", (0, 14)))
    if "PASFLPCB" in code:
        files.append(("PASFLDBD", "GSAM FILE", {"OUTPUT"}, 100, SUMMARY, "CIPAUSMY", None))
        files.append(("PADFLDBD", "GSAM FILE", {"OUTPUT"}, 200, tuple(_cpy("CIPAUDTY")), "CIPAUDTY", None))
    if "'MQOPEN'" in code:
        auth = "CCPAURQY" in code
        lay = AUTH_REQUEST if auth else X(("WS-FUNC", 4), ("WS-KEY", 11), ("WS-FILLER", 65))
        files.append(("MQIN", "MQ QUEUE", {"INPUT"}, sum(f.length for f in lay), lay, "CCPAURQY" if auth else None, None))
        files.append(("MQOUT", "MQ QUEUE", {"OUTPUT"}, 248, REPLY, None, None))
    if re.search(r"WRITEQ\s+TD", code, re.I):
        lay = X(("QUEUE", 4), ("RECORD", 122))
        files.append(("TDQUEUE", "TD QUEUE", {"OUTPUT"}, 126, lay, None, None))

    if cics:
        if re.search(r"\b01\s+DFHCOMMAREA\b", code, re.I) and "'MQOPEN'" not in code:
            inputs["COMMAREA"] = outputs["COMMAREAOUT"] = _commarea(code)
        if m := re.search(r"RECEIVE\s+MAP", code, re.I):
            fields = map_fields(screen_copybook(code))
            row = lambda n: re.sub(r"\d$", "", n)  # COTRTLIC reads TRTSEL1..7 as the table TRTSELI(I)
            read = [f for f in fields if re.search(rf"\b({f.name}I\b|{row(f.name)}I\s*\()", code, re.I)]
            inputs["SCREEN"] = X(("KEY", 5), *[(f.name, f.length) for f in read])
            attrs = [(f.name + s, 1) for f in fields for s in "CA"
                     if re.search(rf"\b({f.name}{s}\b|{row(f.name)}{s}\s*\()", code, re.I)]
            outputs["SCREENOUT"] = X(("STEP", 2), ("CURSOR", 8), *[(f.name, f.length) for f in fields], *attrs)
        outputs["EVENTS"] = X(("EVENT", 160))
    if "SYSIN" in code:
        inputs["SYSIN"] = X(("P-EXPIRY-DAYS", 2), ("FILLER", 1), ("P-CHKP-FREQ", 5), ("FILLER-2", 1), ("P-CHKP-DIS-FREQ", 5),
                            ("FILLER-3", 1), ("P-DEBUG-FLAG", 1), ("FILLER-4", 64))
    return {"files": files, "inputs": inputs, "outputs": outputs}


def screen_copybook(code: str) -> str:
    """The copybook of the map a program sends: the one whose 01 level is <map>I."""
    command = re.search(r"RECEIVE\s+MAP.*?END-EXEC", code, re.I | re.S).group()
    into = re.search(r"INTO\s*\(\s*([\w-]+)", command, re.I)
    area = into.group(1) if into else re.search(r"MAP\s*\(\s*'(\w+)'", command, re.I).group(1) + "I"
    for name in re.findall(r"\bCOPY\s+([\w-]+)", code, re.I):
        p = CPY / f"{name.upper()}.cpy"
        if p.exists() and re.search(rf"\b01\s+{re.escape(area)}\b", p.read_text(encoding="latin-1"), re.I):
            return name.upper()
    raise ValueError(f"no copybook has the map {area}")


def _commarea(code: str) -> tuple[Field, ...]:
    """The shared CardDemo COMMAREA plus the fields a program adds right after it, or its own DFHCOMMAREA."""
    m = re.search(r"\bCOPY\s+COCOM01Y\s*\.(.*?)(?=\bCOPY\b|\b01\s|\bLINKAGE\b)", code, re.I | re.S)
    if m:
        base = _cpy("COCOM01Y")
        return tuple([*base, *_shift(parse_code(m.group(1)), sum(f.length for f in base))])
    own = re.search(r"\b01\s+DFHCOMMAREA\s*\.(.*?)PROCEDURE\s+DIVISION", code, re.I | re.S).group(1)
    own = re.sub(r"\bCOPY\s+([\w-]+)\s*\.", lambda c: " ".join(
        _body(l) for l in (CPY / f"{c.group(1)}.cpy").read_text(encoding="latin-1").split("\n")), own)
    return tuple(parse_code(own))
