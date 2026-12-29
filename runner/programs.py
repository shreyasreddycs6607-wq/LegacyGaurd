"""Every CardDemo program LegacyGuard knows: its status, and for batch programs a spec read from the source.

The spec (files, record layouts, keys, open modes) comes from each program's own SELECT and FD entries,
so a batch program needs no hand-written harness. Programs that need CICS, DB2, IMS or MQ run on the stand-in in
runner/region.py, with a spec read from their EXEC commands and copybooks. No AI here.
"""
import re
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

from runner import mainframe
from runner.codec import encode
from runner.copybook import Field, parse, parse_code
from runner.paths import CPY, DATA, SAMPLES

# Programs that run on GnuCOBOL. "main" runs on its own, "call" is a subroutine driven by a harness
# program, "parm" gets a PARM string (CBACT04C, which keeps its own runner in runner/run.py), "region" runs on
# the stand-in for CICS, DB2, IMS and MQ (runner/region.py).
BATCH = {
    "CBACT01C": "main", "CBACT02C": "main", "CBACT03C": "main", "CBACT04C": "parm", "CBCUS01C": "main",
    "CBEXPORT": "main", "CBIMPORT": "main", "CBSTM03A": "main", "CBTRN01C": "main", "CBTRN02C": "main",
    "CBTRN03C": "main", "COBSWAIT": "main", "CSUTLDTC": "call",
}
BATCH |= {p.stem: "region" for p in sorted(SAMPLES.glob("*.cbl")) if mainframe.needs_region(p.read_text(encoding="latin-1"))}
CALLEES = {"CBSTM03A": ["CBSTM03B"], "COPAUS1C": ["COPAUS2C"],
           **{m: ["CSUTLDTC"] for m in ("COACTUPC", "CORPT00C", "COTRN02C")}}  # compiled with the caller; their files belong to the caller's tests
SUBROUTINE_OF = {"CBSTM03B": "CBSTM03A"}

# Line-for-line compatibility patches: the line count never changes, so coverage maps to the original.
# Each is shown to the engineer next to the program.
PATCHES = {
    "CBEXPORT": ([(68, "               RECORD KEY IS EXP-OUT-SEQ"),
                  (92, "       01  EXPORT-OUTPUT-RECORD. 05 FILLER PIC X(27)."),
                  (93, "           05 EXP-OUT-SEQ PIC 9(9) COMP. 05 FILLER PIC X(469).")],
                 "The RECORD KEY (EXPORT-SEQUENCE-NUM) is declared in WORKING-STORAGE, not in the file's record, "
                 "which GnuCOBOL rejects. Lines 68, 92-93 give the record a key field at the same offset (27)."),
    "CBIMPORT": ([(40, "               RECORD KEY IS EXP-IN-SEQ"),
                  (79, "       01  EXPORT-INPUT-RECORD. 05 FILLER PIC X(27). 05 EXP-IN-SEQ"),
                  (80, "           PIC 9(9) COMP. 05 FILLER PIC X(469).")],
                 "Same defect as CBEXPORT: the RECORD KEY is declared outside the file's record. "
                 "Lines 40, 79-80 give the record a key field at offset 27."),
    "CBSTM03A": ([(n, None) for n in range(266, 293)],
                 "Lines 266-292 read z/OS control blocks (PSA, TCB, TIOT) at address 0 only to DISPLAY the job's "
                 "DD names. Those blocks do not exist off the mainframe, so these lines are commented out."),
}

SAMPLE_DATA = {"ACCTFILE": "acctdata.txt", "CARDFILE": "carddata.txt", "XREFFILE": "cardxref.txt",
               "CARDXREF": "cardxref.txt", "CUSTFILE": "custdata.txt", "DALYTRAN": "dailytran.txt",
               "TCATBALF": "tcatbal.txt", "DISCGRP": "discgrp.txt", "TRANTYPE": "trantype.txt",
               "TRANCATG": "trancatg.txt", "ACCTDAT": "acctdata.txt", "CARDDAT": "carddata.txt",
               "CUSTDAT": "custdata.txt", "CCXREF": "cardxref.txt",
               # CVTRA05Y and CVTRA06Y have the same layout, so the daily transactions serve as a transaction file
               "TRANSACT": "dailytran.txt", "TRANFILE": "posted.dat",  # posted.dat: TRANFILE written by CBTRN02C
               "EXPFILE": "export.dat"}  # written by CBEXPORT from the samples above (fixed 500-byte records)
# TRNXFILE (CBSTM03A/B, layout COSTM01) is the daily transactions with the card number moved to the front.
DERIVED = {"TRNXFILE": ("dailytran.txt", lambda d: d[262:278] + d[0:16] + d[16:262] + d[278:350])}
# Record layouts by file name, when the program reads the record INTO a copybook in WORKING-STORAGE.
KNOWN_LAYOUT = {"ACCTFILE": "CVACT01Y", "CARDFILE": "CVACT02Y", "XREFFILE": "CVACT03Y", "CARDXREF": "CVACT03Y",
                "CUSTFILE": "CVCUS01Y", "TCATBALF": "CVTRA01Y", "DISCGRP": "CVTRA02Y", "TRANTYPE": "CVTRA03Y",
                "TRANCATG": "CVTRA04Y", "TRANSACT": "CVTRA05Y", "TRANFILE": "CVTRA05Y", "DALYTRAN": "CVTRA06Y",
                "EXPFILE": "CVEXPORT", "TRNXFILE": "COSTM01"}
# Inputs that are not files: SYSIN lines, or the parameters of a CALL.
EXTRA_INPUTS = {
    "COBSWAIT": {"SYSIN": 80},
    "CSUTLDTC": {"CALLS": 20},
}
EXTRA_LAYOUTS = {
    "CALLS": [Field("LS-DATE", 0, 10, "X"), Field("LS-DATE-FORMAT", 10, 10, "X")],
    "RESULTS": [Field("LS-RESULT", 0, 80, "X")],
    "SYSIN": [Field("PARM-VALUE", 0, 8, "X"), Field("FILLER", 8, 72, "X")],
    "DATEPARM": [Field("WS-START-DATE", 0, 10, "X"), Field("FILLER-1", 10, 1, "X"),
                 Field("WS-END-DATE", 11, 10, "X"), Field("FILLER", 21, 59, "X")],
    "ERROUT": [Field("ERR-TIMESTAMP", 0, 26, "X"), Field("FILLER", 26, 1, "X"), Field("ERR-RECORD-TYPE", 27, 1, "X"),
               Field("FILLER-2", 28, 1, "X"), Field("ERR-SEQUENCE", 29, 7, "9"), Field("FILLER-3", 36, 1, "X"),
               Field("ERR-MESSAGE", 37, 50, "X"), Field("FILLER-4", 87, 45, "X")],  # CBIMPORT's WS-ERROR-RECORD
}
EXTRA_LAYOUTS |= {"INFILE1": list(mainframe.SUMMARY), "OUTFIL1": list(mainframe.SUMMARY),
                  "INFILE2": list(mainframe.DETAIL), "OUTFIL2": list(mainframe.DETAIL)}
DEFAULT_RECORDS = {"DATEPARM": ["2022-01-01 2022-12-31"], "SYSIN": ["00000001"],
                   "CALLS": ["2022-07-18YYYY-MM-DD"]}


@dataclass
class FileSpec:
    key: str                 # ASSIGN TO name: the DD_ environment variable and the test-data key
    fd: str
    org: str                 # INDEXED, SEQUENTIAL or LINE SEQUENTIAL
    modes: set[str]          # INPUT, OUTPUT, I-O, EXTEND
    reclen: int
    layout: tuple[Field, ...]
    copybook: str | None
    key_span: tuple[int, int] | None = None              # (offset, length) of the RECORD KEY
    alt_keys: list[tuple[int, int, bool]] = field(default_factory=list)  # (offset, length, duplicates)
    status: str | None = None
    varying: bool = False    # RECORD IS VARYING: each record starts with a 4-byte length header (RDW)

    @property
    def is_input(self) -> bool:
        return bool(self.modes & {"INPUT", "I-O"})

    @property
    def is_output(self) -> bool:
        return bool(self.modes & {"OUTPUT", "I-O", "EXTEND"})


@dataclass
class Program:
    id: str
    entry: str
    files: list[FileSpec]
    extras: dict[str, int]   # non-file inputs: name -> record length
    out_extras: list[str] = field(default_factory=list)  # non-file outputs of the region: SCREENOUT, COMMAREAOUT, EVENTS
    layouts: dict[str, tuple[Field, ...]] = field(default_factory=dict)  # this program's own layouts for either

    @property
    def inputs(self) -> list[str]:
        return [f.key for f in self.files if f.is_input] + list(self.extras)

    @property
    def outputs(self) -> list[str]:
        return [f.key for f in self.files if f.is_output] + (["RESULTS"] if self.entry == "call" else []) + self.out_extras

    def file(self, key: str) -> FileSpec | None:
        return next((f for f in self.files if f.key == key), None)

    def layout(self, key: str) -> tuple[Field, ...]:
        f = self.file(key)
        return f.layout if f else tuple(self.layouts.get(key) or EXTRA_LAYOUTS[key])

    def reclen(self, key: str) -> int:
        f = self.file(key)
        return f.reclen if f else (self.extras.get(key) or sum(x.length for x in self.layout(key)))


# Uploaded batch programs: id -> (source file, folder of the copybooks uploaded with it). Filled by add_upload.
UPLOADED: dict[str, tuple[Path, Path]] = {}
# Programs the harness provides stand-ins for (runner/harness), so a CALL to them needs nothing uploaded.
STUBBED = {"CEE3ABD", "COBDATFT", "MVSWAIT", "CEEDAYS"}


def source_path(mid: str) -> Path:
    return UPLOADED[mid][0] if mid in UPLOADED else SAMPLES / f"{mid}.cbl"


def cpy_dirs(mid: str) -> tuple[Path, ...]:
    """Where a program's copybooks are looked up: its own uploaded ones first, then the CardDemo ones."""
    return (UPLOADED[mid][1], CPY) if mid in UPLOADED else (CPY,)


def _find_cpy(name: str, dirs: tuple[Path, ...]) -> Path | None:
    for d in dirs:
        hit = next((p for p in d.glob("*") if p.stem.upper() == name.upper() and p.suffix.lower() in (".cpy", ".cbl", "")),
                   None) if d.exists() else None
        if hit:
            return hit
    return None


def add_upload(mid: str, src: Path, cpy_dir: Path) -> None:
    """Make an uploaded program known to the spec reader and genrun, as a program that runs on its own."""
    UPLOADED[mid] = (Path(src), Path(cpy_dir))
    spec.cache_clear()


def is_batch(mid: str) -> bool:
    """A program genrun can run: a bundled program or a runnable upload."""
    return mid in BATCH or mid in UPLOADED


def kind(mid: str) -> str:
    """What to call the program in a prompt."""
    return "online program" if "SCREEN" in spec(mid).extras else "program" if BATCH.get(mid) == "region" else "batch program"


def check_upload(mid: str) -> tuple[str, str]:
    """(status, reason) for an uploaded batch program: ready when it compiles and every file has a record
    layout, else what exactly is missing. Builds it with genrun (needs cobc)."""
    from runner import genrun
    from runner.build import CompileError
    code = _code(source_path(mid).read_text(encoding="latin-1"))
    if re.search(r"PROCEDURE\s+DIVISION\s+USING", code, re.I):
        return "unsupported", ("It takes parameters (PROCEDURE DIVISION USING), so it is a subroutine or needs a PARM. "
                               "Only programs that run on their own can be tested here so far.")
    called = sorted({c.upper() for c in re.findall(r"\bCALL\s+['\"]([\w-]+)['\"]", code, re.I)} - STUBBED - {mid})
    missing = [c for c in called if not (SAMPLES / f"{c}.cbl").exists()]
    if missing:
        return "unsupported", (f"It calls {', '.join(missing)}, which is not here. Programs that call other "
                               "programs can be tested only when every called program is available.")
    CALLEES[mid] = called
    try:
        p = spec(mid)
    except ValueError as e:
        return "unsupported", f"Its record layouts could not be read: {e}"
    if not p.files and not p.extras:
        return "unsupported", "It has no files (no SELECT ... ASSIGN), so there is nothing for a test to feed it or check."
    blank = [f.key for f in p.files if f.reclen == 0]
    if blank:
        return "unsupported", (f"No record length for {', '.join(blank)}: the FD has no record description, and no "
                               "copybook it names was uploaded.")
    try:
        genrun.build(mid)
    except CompileError as e:
        msg = str(e)
        cpy = re.findall(r"(\w+): (?:No such file or directory|not found)", msg)
        if cpy:
            return "failed", f"A copybook is missing: {', '.join(sorted(set(cpy)))}. Upload it with the program."
        return "failed", f"cobc could not compile it:\n{msg}"
    raw = [f.key for f in p.files if len(f.layout) == 1 and f.layout[0].name == "RECORD"]
    note = (f" No field layout for {', '.join(raw)}: tests treat those records as plain text." if raw else "")
    samples = [k for k in p.inputs if sample_records(mid, k)]
    return "ready", ("Runs on GnuCOBOL with the record layouts in its own FD entries." + note
                     + ("" if samples else " No sample data: tests start from generated inputs."))


def patched_source(mid: str) -> str:
    """The source GnuCOBOL compiles: the original with its line-for-line patches applied."""
    lines = source_path(mid).read_text(encoding="latin-1").split("\n")
    for n, new in PATCHES.get(mid, ([], ""))[0]:
        old = lines[n - 1]
        lines[n - 1] = (old[:6] + "*" + old[7:]) if new is None else new
    return "\n".join(lines)


def _needs(text: str) -> list[str]:
    return [name for name, pat in (("CICS", r"EXEC\s+CICS"), ("DB2", r"EXEC\s+SQL"),
                                   ("IMS", r"CBLTDLI|EXEC\s+DLI|AIBTDLI"), ("MQ", r"'MQ(OPEN|PUT|GET|CONN)"))
            if re.search(pat, text.upper())]


def classify_needs(text: str) -> str:
    return " and ".join(", ".join(_needs(text)).rsplit(", ", 1))


def classify(text: str) -> tuple[str, str]:
    """(status, reason) for an upload, from what it needs at run time."""
    needs = _needs(text)
    if needs:
        what = {"CICS": "an online CICS transaction (screens and CICS file calls)", "DB2": "embedded DB2 SQL",
                "IMS": "IMS DL/I database calls", "MQ": "IBM MQ messaging"}
        return "unsupported", ("Uses " + ", ".join(what[n] for n in needs)
                               + ". The stand-in for " + "/".join(needs) + " covers the bundled CardDemo programs, not uploads yet.")
    return "batch", ""


def catalog() -> list[dict]:
    """All programs in samples/: id, status (ready, subroutine, unsupported) and the reason."""
    out = []
    for p in sorted(SAMPLES.glob("*.cbl")):
        mid = p.stem.upper()
        status, reason = classify(p.read_text(encoding="latin-1"))
        if BATCH.get(mid) == "region":
            status, reason = "ready", f"Runs on LegacyGuard's stand-in for {classify_needs(p.read_text(encoding='latin-1'))}, not on a mainframe."
        elif mid in BATCH:
            status, reason = "ready", PATCHES.get(mid, ([], ""))[1]
        elif mid in SUBROUTINE_OF:
            status, reason = "subroutine", f"Called by {SUBROUTINE_OF[mid]}; it runs, and is tested, through that program."
        elif status == "batch":
            status, reason = "unsupported", "Batch program without a harness yet."
        out.append({"id": mid, "status": status, "reason": reason, "patched": mid in PATCHES})
    return out


def dependencies(text: str, known: set[str], mid: str = "") -> dict:
    """What a program uses: CALL targets, other programs it transfers to (a literal naming a known program,
    as in MOVE 'COMEN01C' TO CDEMO-TO-PROGRAM before an EXEC CICS XCTL), and copybooks (COPY, EXEC SQL INCLUDE)."""
    code = _code(text)
    calls = sorted({c.upper() for c in re.findall(r"""\bCALL\s+['"]([\w-]+)['"]""", code, re.I)})
    xfers = sorted({w.upper() for w in re.findall(r"'([A-Z0-9]{4,8})'", code, re.I)} & known - set(calls) - {mid})
    copies = sorted({c.upper() for c in re.findall(r"\bCOPY\s+([\w-]+)", code, re.I)}
                    | {c.upper() for c in re.findall(r"\bINCLUDE\s+([\w-]+)", code, re.I) if c.upper() != "SQLCA"})
    return {"calls": calls, "transfers": xfers, "copies": copies}


# ── reading SELECT / FD entries ───────────────────────────────────────────────

def _code(text: str) -> str:
    """Columns 8-72 of every non-comment line, joined: one string of COBOL."""
    return " ".join(l[7:72] for l in text.split("\n") if len(l) > 6 and l[6] not in "*/")


def _expand_copies(block: str, dirs: tuple[Path, ...] = (CPY,)) -> str:
    def sub(m):
        p = _find_cpy(m.group(1), dirs)
        return _code(p.read_text(encoding="latin-1")) if p else ""
    return re.sub(r"\bCOPY\s+([\w-]+)\s*\.", sub, block, flags=re.I)


def _fd_blocks(code: str) -> dict[str, str]:
    fs = re.search(r"FILE\s+SECTION\.(.*?)(WORKING-STORAGE\s+SECTION|LINKAGE\s+SECTION|PROCEDURE\s+DIVISION)",
                   code, re.I | re.S)
    if not fs:
        return {}
    parts = re.split(r"\bFD\s+([\w-]+)", fs.group(1), flags=re.I)
    return {parts[i].upper(): parts[i + 1] for i in range(1, len(parts) - 1, 2)}


def _span(block: str, name: str) -> tuple[int, int] | None:
    """(offset, length) of a data item, elementary or group, inside an FD record."""
    fields = parse_block(block)
    items = [(int(m.group(1)), m.group(2).upper())
             for m in re.finditer(r"(?:^|\.)\s*(\d+)\s+([\w-]+)", block)]
    idx = next((i for i, (_, n) in enumerate(items) if n == name.upper()), None)
    if idx is None:
        return None
    level, names = items[idx][0], {name.upper()}
    for lv, n in items[idx + 1:]:
        if lv <= level or lv == 88:
            if lv != 88:
                break
            continue
        names.add(n)
    sel = [f for f in fields if re.sub(r"-\d+$", "", f.name) in names or f.name in names]
    return (sel[0].offset, sum(f.length for f in sel)) if sel else None


def parse_block(block: str) -> list[Field]:
    """Fields of an FD or WORKING-STORAGE block (columns already stripped)."""
    return parse_code(block)


def _layout_for(key: str, block: str, reclen: int, dirs: tuple[Path, ...] = (CPY,)) -> tuple[tuple[Field, ...], str | None]:
    if key in EXTRA_LAYOUTS and sum(f.length for f in EXTRA_LAYOUTS[key]) == reclen:
        return tuple(EXTRA_LAYOUTS[key]), None
    cands = re.findall(r"\bCOPY\s+([\w-]+)", block, re.I) + [KNOWN_LAYOUT.get(key, "")]
    for cb in filter(None, cands):
        p = _find_cpy(cb, dirs)
        if not p:
            continue
        try:
            fl = parse(p.read_text(encoding="latin-1"))
        except ValueError:
            continue
        if sum(f.length for f in fl) == reclen:
            return tuple(fl), cb.upper()
    inline = [f for f in parse_block(block)]
    if inline and sum(f.length for f in inline) == reclen and any(not f.name.startswith("FILLER") for f in inline):
        return tuple(inline), None
    return (Field("RECORD", 0, reclen, "X"),), None


@cache
def spec(mid: str) -> Program:
    texts = [patched_source(mid)] + [patched_source(c) for c in CALLEES.get(mid, [])]
    files, seen = [], set()
    for text in texts:
        code = _code(text)
        blocks = _fd_blocks(code)
        for m in re.finditer(r"SELECT\s+([\w-]+)\s+ASSIGN\s+TO\s+([\w-]+)(.*?)\.", code, re.I):
            fd, key, rest = m.group(1).upper(), m.group(2).upper(), m.group(3).upper()
            if key in seen:
                continue
            seen.add(key)
            org = re.search(r"ORGANIZATION\s+IS\s+(LINE\s+SEQUENTIAL|[\w-]+)", rest)
            org = re.sub(r"\s+", " ", org.group(1)) if org else "SEQUENTIAL"
            name = r"(?!(?:INPUT|OUTPUT|I-O|EXTEND)\b)[\w-]+\s+"  # a file name, not the next open mode
            modes = set(re.findall(rf"OPEN\s+(?:(?:INPUT|OUTPUT|I-O|EXTEND)\s+(?:{name})+)*?"
                                   rf"(INPUT|OUTPUT|I-O|EXTEND)\s+(?:{name})*?{re.escape(fd)}\b", code.upper()))
            block = _expand_copies(blocks.get(fd, ""), cpy_dirs(mid))
            contains = re.search(r"RECORD\s+CONTAINS\s+(\d+)", block, re.I)
            fl = parse_block(re.sub(r"^.*?(?=\b01\s)", "", block, flags=re.S)) if re.search(r"\b01\s", block) else []
            reclen = int(contains.group(1)) if contains else sum(f.length for f in fl)
            layout, cb = _layout_for(key, block, reclen, cpy_dirs(mid))
            rk = re.search(r"RECORD\s+KEY\s+IS\s+([\w-]+)", rest)
            alts = [(m2.group(1), bool(m2.group(2)))
                    for m2 in re.finditer(r"ALTERNATE\s+RECORD\s+KEY\s+IS\s+([\w-]+)(\s+WITH\s+DUPLICATES)?", rest)]
            status = re.search(r"FILE\s+STATUS\s+IS\s+([\w-]+)", rest)
            files.append(FileSpec(
                key=key, fd=fd, org=org, modes=modes, reclen=reclen, layout=layout, copybook=cb,
                key_span=_span(block, rk.group(1)) if rk else None,
                alt_keys=[(*s, d) for n, d in alts if (s := _span(block, n))],
                status=status.group(1) if status else None,
                varying=bool(re.search(r"\bVARYING\b", block, re.I))))
    entry = BATCH.get(mid, "main")  # uploads run on their own
    if entry != "region":
        return Program(mid, entry, files, EXTRA_INPUTS.get(mid, {}))
    parts = mainframe.region_parts(mid, texts[0])
    files += [FileSpec(key, key, org, modes, reclen, layout, cb, span) for key, org, modes, reclen, layout, cb, span in parts["files"]]
    size = lambda layout: sum(f.length for f in layout)
    return Program(mid, entry, files, {k: size(v) for k, v in parts["inputs"].items()}, list(parts["outputs"]),
                   {**parts["inputs"], **parts["outputs"]})


def sample_records(mid: str, key: str) -> list[str]:
    """Shipped sample data for a file, or a default record, or nothing."""
    n = spec(mid).reclen(key)
    if BATCH.get(mid) == "region" and (rows := _region_sample(mid, key)) is not None:
        return rows
    if key in DEFAULT_RECORDS:
        return [r.ljust(n)[:n] for r in DEFAULT_RECORDS[key]]
    if key in DERIVED:
        name, f = DERIVED[key]
        return [f(l.ljust(350)[:350]) for l in (DATA / name).read_text().splitlines() if l.strip()]
    name = SAMPLE_DATA.get(key)
    if not name or not (DATA / name).exists():
        return []
    if name.endswith(".dat"):
        raw = (DATA / name).read_bytes().decode("latin-1")
        return [raw[i:i + n] for i in range(0, len(raw), n)]
    return [l.ljust(n)[:n] for l in (DATA / name).read_text().splitlines() if l.strip()]


# CardDemo's own demo users (its DUSRSECJ job): the first five are administrators
USERS = [("ADMIN001", "MARGARET", "GOLD"), ("ADMIN002", "RUSSELL", "RUSSELL"), ("ADMIN003", "RAYMOND", "WHITMORE"),
         ("ADMIN004", "EMMANUEL", "CASGRAIN"), ("ADMIN005", "GRANVILLE", "LACHAPELLE"), ("USER0001", "LAWRENCE", "THOMAS"),
         ("USER0002", "AJITH", "KUMAR"), ("USER0003", "LAURITZ", "ALME"), ("USER0004", "AVERARDO", "MAZZI"),
         ("USER0005", "LEE", "TING")]


def _region_sample(mid: str, key: str) -> list[str] | None:
    """Sample data for what the stand-in holds and CardDemo ships no text file for. None: not one of those."""
    p = spec(mid)
    lay = p.layout(key)
    card = (DATA / "cardxref.txt").read_text().splitlines()[0]
    number, customer, account = card[:16], card[16:25], card[25:36]
    if key == "USRSEC":
        return [encode(lay, {"SEC-USR-ID": u, "SEC-USR-FNAME": f, "SEC-USR-LNAME": l, "SEC-USR-PWD": "PASSWORD",
                             "SEC-USR-TYPE": u[0]}) for u, f, l in USERS]
    if key == "COMMAREA":  # a signed-on user who has picked the first account
        row = {"CDEMO-USER-ID": "USER0001", "CDEMO-USER-TYPE": "U", "CDEMO-FROM-PROGRAM": "COMEN01C", "CDEMO-ACCT-ID": account,
               "CDEMO-FROM-TRANID": "CM00", "CDEMO-CUST-ID": customer, "CDEMO-CARD-NUM": number}
        return [encode(lay, {k: v for k, v in row.items() if any(f.name == k for f in lay)})]
    if key == "SCREEN":  # open the screen, then press Enter on it
        return [encode(lay, {"KEY": "ENTER"})] * 2
    if key in ("PAUTSUM0", "INFILE1"):
        return [encode(lay, {"PA-ACCT-ID": a, "PA-CUST-ID": c, "PA-CREDIT-LIMIT": "5000.00", "PA-CREDIT-BALANCE": "150.00",
                             "PA-APPROVED-AUTH-CNT": 1, "PA-DECLINED-AUTH-CNT": 1, "PA-APPROVED-AUTH-AMT": "100.00",
                             "PA-DECLINED-AUTH-AMT": "50.00"}) for c, a in [(customer, account), (customer, int(account) + 1)]]
    if key in ("PAUTDTL1", "INFILE2"):  # its key holds 99999 minus the date, so the latest comes first
        return [encode(lay, {"ROOT-SEG-KEY": account, "PA-AUTH-DATE-9C": 99999 - day, "PA-AUTH-TIME-9C": 999999999 - 101500000,
                             "PA-AUTH-ORIG-DATE": "220718", "PA-AUTH-ORIG-TIME": "101500", "PA-CARD-NUM": number,
                             "PA-AUTH-TYPE": "0100", "PA-CARD-EXPIRY-DATE": "1225", "PA-AUTH-RESP-CODE": code,
                             "PA-AUTH-RESP-REASON": why, "PA-TRANSACTION-AMT": amount,
                             "PA-APPROVED-AMT": amount if code == "00" else 0, "PA-MERCHANT-NAME": "CORNER SHOP",
                             "PA-TRANSACTION-ID": f"{day}", "PA-MATCH-STATUS": "P" if code == "00" else "D"})
                for day, code, why, amount in ((22198, "00", "0000", "100.00"), (22190, "05", "4100", "50.00"))]
    if key == "INPFILE":
        return [r.ljust(p.reclen(key)) for r in ("A08Refund", "U01Purchase in store", "D09")]
    if key == "SYSIN":
        return ["05,00005,00010,N".ljust(80)]
    if key == "MQIN" and len(lay) > 10:
        return [encode(lay, {"PA-RQ-AUTH-DATE": "220718", "PA-RQ-AUTH-TIME": "101500", "PA-RQ-CARD-NUM": number,
                             "PA-RQ-AUTH-TYPE": "0100", "PA-RQ-CARD-EXPIRY-DATE": "1225", "PA-RQ-TRANSACTION-AMT": amount,
                             "PA-RQ-MERCHANT-ID": "M1", "PA-RQ-MERCHANT-NAME": "CORNER SHOP", "PA-RQ-TRANSACTION-ID": t})
                for t, amount in (("T1", "25.00"), ("T2", "99999.00"))]
    if key == "MQIN":
        return [f"INQA{account}".ljust(p.reclen(key))]
    return [] if key == "AUTHFRDS" else None


if __name__ == "__main__":
    for c in catalog():
        print(f"{c['id']:9} {c['status']:11} {c['reason'][:80]}")
    for mid in BATCH:
        p = spec(mid)
        print(f"\n{mid} ({p.entry}) inputs={p.inputs} outputs={p.outputs}")
        for f in p.files:
            print(f"  {f.key:9} {f.org:16} {'/'.join(sorted(f.modes)) or '?':10} len={f.reclen:4} "
                  f"layout={f.copybook or ('inline' if len(f.layout) > 1 else 'raw')} key={f.key_span} alt={f.alt_keys}")
