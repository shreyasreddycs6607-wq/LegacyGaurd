"""LegacyGuard's stand-in for CICS, DB2, IMS and MQ: carries out the commands runner/mainframe.py turned into calls.

It follows IBM's published behaviour for the commands the CardDemo programs use, and nothing more: it is not a
mainframe. DB2 is SQLite, files and segments are held in memory, the clock stands at 2022-07-18 00:00:00.
No AI here.
"""
import os
import re
import select
import sqlite3
import struct
import subprocess
import time
from datetime import date
from pathlib import Path

from runner.mainframe import AUTHFRDS, FILES, RESP, copybooks, map_fields, screen_copybook, translate
from runner.paths import MISSING, SAMPLES

ORGS = {"CICS FILE", "DB2 TABLE", "IMS SEGMENT", "GSAM FILE", "MQ QUEUE", "TD QUEUE"}  # what the region holds
AID = {"ENTER": "'", "CLEAR": "_", "PA1": "%", "PA2": ">", "PA3": ",",
       **{f"PF{i}": c for i, c in enumerate("123456789:#@ABCDEFGHI[.<", 1)}}
AID |= {k.replace("PF", "PF0"): v for k, v in AID.items() if len(k) == 3 and k.startswith("PF")}
NAME = {v: k for k, v in RESP.items()} | {19: "NOTOPEN"}
SQLSTATE = {0: "00000", 100: "02000", -803: "23505", -532: "23504", -811: "21000", -904: "57011", -911: "40001", -204: "42704",
            -501: "24501", -502: "24502", -180: "22007"}
ABSENT = {"CICS FILE": 19, "DB2 TABLE": -204, "IMS SEGMENT": "AI", "GSAM FILE": "AI", "MQ QUEUE": 2085, "TD QUEUE": 44}
# What a test may write as the status of an injected failure, by the kind of thing that fails
FAULT_STATUS = {"CICS FILE": r"[1-9][0-9]", "TD QUEUE": r"[1-9][0-9]", "DB2 TABLE": r"-[1-9][0-9]{2}",
                "IMS SEGMENT": r"[A-Z]{2}", "GSAM FILE": r"[A-Z]{2}", "MQ QUEUE": r"2[0-9]{3}"}
TODAY = date(2022, 7, 18)
ABSTIME = (TODAY - date(1900, 1, 1)).days * 86_400_000
SEGMENTS = ("PAUTSUM0", "PAUTDTL1")
MAX_COMMANDS = 20_000  # a screen program that never returns is stopped here


def packed(raw: bytes) -> int | None:
    """COMP-3 bytes as a whole number, or None when they are not packed decimal."""
    digits, sign = raw.hex()[:-1], raw.hex()[-1]
    return (-1 if sign == "d" else 1) * int(digits) if digits.isdigit() and sign in "cdf" else None


class Param:
    """One parameter of a CALL: its bytes, and its number when it is numeric."""

    def __init__(self, kind: int, scale: int, value: int, raw: bytes):
        self.numeric, self.raw = bool(kind & 0x10), raw
        self.value = (packed(raw) or 0) if kind == 0x12 else value
        if kind == 0x12 and scale > 0:
            self.value = f"{'-' if self.value < 0 else ''}{abs(self.value) // 10 ** scale}.{abs(self.value) % 10 ** scale:0{scale}}"

    @property
    def text(self) -> str:
        return self.raw.decode("latin-1").rstrip(" \0")


class Region:
    def __init__(self, program, data: dict[str, list[str]], fault: tuple | None = None):
        """program: runner.programs.Program. data: records per input. fault: (key, operation, status, nth or None)."""
        from runner.programs import CALLEES, _code, patched_source
        self.p, self.mid, self.data, self.fault = program, program.id, data, fault
        self.fault_fired, self.fault_seen = False, 0
        self.commands = dict(copybooks()[1])
        for m in [self.mid, *CALLEES.get(self.mid, [])]:
            self.commands |= translate(m, patched_source(m))[1]
        code = _code(patched_source(self.mid))
        self.cics = bool(re.search(r"EXEC\s+CICS", code, re.I))
        self.fields = map_fields(screen_copybook(code)) if "SCREEN" in program.extras else []
        tran = re.search(r"(?:WS-TRANID|LIT-THISTRANID|WS-CICS-TRANID)\s+PIC\s+X\(0?4\)\s+VALUE\s+'(\w{4})'", code, re.I)
        self.tranid = tran.group(1) if tran else "TEST"
        self.absent = {k for k, v in data.items() if v == MISSING}
        self.files = {f.key: self._keyed(f) for f in program.files if f.org == "CICS FILE"}
        self.ims = {f.key: self._segments(f) for f in program.files if f.org == "IMS SEGMENT"}
        self.queues: dict[str, list[str]] = {f.key: [] for f in program.files if f.org in ("GSAM FILE", "TD QUEUE", "MQ QUEUE")}
        self.db = self._tables()
        self.messages = [r for r in self._given("MQIN")]
        self.sent, self.clock = len(self.messages), 0  # milliseconds: each message arrives one after the last
        self.handles: dict[int, str] = {}
        self.events: list[str] = []
        self.screens: list[str] = []
        self.commareas: list[str] = []
        self.shown: dict[str, str] = {}
        self.steps = [self._step(r) for r in self._given("SCREEN")] or [{"KEY": ""}]
        self.step = 0
        self.commarea = "".join(self._given("COMMAREA")[:1]).encode("latin-1")
        self.typed: dict[str, str] = self.steps[0]
        self.held, self.browses, self.cursors = {}, {}, {}
        self.links = 0
        self.scheduled = self.over = self.abended = self.trapped = False
        self.at: dict = {"root": None, "child": None}
        self.commit()

    # ── test data in and out ──────────────────────────────────────────────────

    def _given(self, key: str) -> list[str]:
        v = self.data.get(key)
        return v if isinstance(v, list) else []

    def _step(self, record: str) -> dict[str, str]:
        return {f.name: record[f.offset:f.offset + f.length].rstrip() for f in self.p.layout("SCREEN")}

    def _keyed(self, f) -> dict[bytes, bytes]:
        out, (at, n) = {}, f.key_span
        for r in self._given(f.key):
            raw = r.ljust(f.reclen)[:f.reclen].encode("latin-1")
            out.setdefault(raw[at:at + n], raw)
        return out

    def _segments(self, f) -> dict:
        """Roots by account number; children by (account number, 8-byte key)."""
        out = {}
        for r in self._given(f.key):
            raw = r.encode("latin-1").ljust(f.reclen, b"\0")[:f.reclen]
            root = packed(raw[:6])
            if f.key == "PAUTSUM0":
                out.setdefault(root, raw)
            else:
                out.setdefault((root, raw[6:14]), raw[6:])
        return out

    def _tables(self) -> sqlite3.Connection:
        db = sqlite3.connect(":memory:", isolation_level=None)
        cols = ", ".join(f"{f.name.replace('-', '_')} TEXT" for f in AUTHFRDS)
        db.executescript(f"""PRAGMA case_sensitive_like = ON; PRAGMA foreign_keys = ON;
            CREATE TABLE SYSDUMMY1 (X INTEGER); INSERT INTO SYSDUMMY1 VALUES (1);
            CREATE TABLE TRANSACTION_TYPE (TR_TYPE TEXT PRIMARY KEY, TR_DESCRIPTION TEXT);
            CREATE TABLE TRANSACTION_TYPE_CATEGORY (TRC_TYPE_CODE TEXT REFERENCES TRANSACTION_TYPE ON DELETE RESTRICT, REST TEXT);
            CREATE TABLE AUTHFRDS ({cols}, PRIMARY KEY (CARD_NUM, AUTH_TS));""")
        db.create_function("TIMESTAMP_FORMAT", 2, self._timestamp, deterministic=True)
        for r in self._given("TRANTYPE"):
            db.execute("INSERT OR IGNORE INTO TRANSACTION_TYPE VALUES (?, ?)", (r[:2], r[2:52].rstrip()))
        for r in self._given("TRANCATG"):  # a category whose type is not there could not exist in DB2
            db.execute("INSERT INTO TRANSACTION_TYPE_CATEGORY SELECT ?, ? WHERE EXISTS "
                       "(SELECT 1 FROM TRANSACTION_TYPE WHERE TR_TYPE = ?)", (r[:2], r[2:], r[:2]))
        for r in self._given("AUTHFRDS"):
            db.execute(f"INSERT OR IGNORE INTO AUTHFRDS VALUES ({', '.join('?' * len(AUTHFRDS))})",
                       [r[f.offset:f.offset + f.length].rstrip() for f in AUTHFRDS])
        db.execute("BEGIN")
        return db

    @staticmethod
    def _timestamp(text: str, _format: str) -> str:
        """The one format the programs use: YY-MM-DD HH24.MI.SSNNNNNN."""
        m = re.fullmatch(r"(\d\d)-(\d\d)-(\d\d) (\d\d)\.(\d\d)\.(\d\d)(\d{6})", text.strip())
        if not m or not ("01" <= m[2] <= "12" and "01" <= m[3] <= "31" and m[4] <= "24" and m[5] < "60" and m[6] < "60"):
            raise ValueError("not a timestamp")
        return f"20{m[1]}-{m[2]}-{m[3]}-{m[4]}.{m[5]}.{m[6]}.{m[7]}"

    def outputs(self) -> dict[str, list[str]]:
        out = {}
        for f in self.p.files:
            if not f.is_output or f.org not in ORGS or f.key in self.absent:
                continue
            if f.org == "CICS FILE":
                rows = [r.decode("latin-1") for _, r in sorted(self.files[f.key].items())]
            elif f.key == "PAUTSUM0":
                rows = [r.decode("latin-1") for _, r in sorted(self.ims[f.key].items())]
            elif f.key == "PAUTDTL1":
                rows = [(self.ims["PAUTSUM0"].get(k[0]) or b"\0" * 6)[:6].decode("latin-1") + r.decode("latin-1")
                        for k, r in sorted(self.ims[f.key].items())]
            elif f.key == "TRANTYPE":
                rows = [t.ljust(2) + d.ljust(50)[:50] + "0" * 8 for t, d in
                        self.db.execute("SELECT * FROM TRANSACTION_TYPE ORDER BY TR_TYPE")]
            elif f.key == "AUTHFRDS":
                rows = ["".join(str("" if v is None else v).ljust(c.length)[:c.length] for c, v in zip(AUTHFRDS, r))
                        for r in self.db.execute("SELECT * FROM AUTHFRDS ORDER BY CARD_NUM, AUTH_TS")]
            else:
                rows = self.queues[f.key]
            out[f.key] = rows
        given = {"SCREENOUT": self.screens, "COMMAREAOUT": self.commareas, "EVENTS": [e.ljust(160)[:160] for e in self.events]}
        return out | {k: given[k] for k in self.p.out_extras}

    # ── units of work ─────────────────────────────────────────────────────────

    def commit(self):
        if self.db.in_transaction:
            self.db.execute("COMMIT")
        self.db.execute("BEGIN")
        self.saved = ({k: dict(v) for k, v in self.files.items()}, {k: dict(v) for k, v in self.ims.items()})
        self.held, self.cursors, self.scheduled = {}, {}, False

    def rollback(self):
        self.db.execute("ROLLBACK")
        self.files, self.ims = self.saved
        self.commit()

    def failing(self, key: str, op: str):
        """The status an injected failure gives this operation, or None when it goes ahead."""
        if key in self.absent:
            return ABSENT[self.p.file(key).org]
        if self.fault and self.fault[:2] == (key, op):
            self.fault_seen += 1
            if self.fault[3] is None or self.fault_seen == self.fault[3]:
                self.fault_fired = True
                return self.fault[2]
        return None

    # ── the driver: one call per screen, then the end ─────────────────────────

    def driver(self, a: list[Param]) -> tuple[int, dict]:
        if a[0].text == "START":
            put = {2: self.mid.ljust(8)}
            if not self.cics:  # an IMS or DB2 batch program: PCBs in the order its PSB lists them
                pcb = lambda name: name.ljust(8).encode() + b"  " + b"  " + b"\0" * 300
                using = re.search(r"PROCEDURE DIVISION\s+USING\s+([\w-]+)", self._source(), re.I)
                pcbs = ["PAUTB"] if using and using.group(1) != "IO-PCB-MASK" else ["IOPCB", "PAUTB"]
                put |= {10 + i: pcb(n) for i, n in enumerate([*pcbs, "PASFLDBD", "PADFLDBD"][:3])}
                return 5, put
            return 1, put | self._begin()
        self._end(a)
        put = {9: 16 if self.abended else a[8].value}
        if self.over or self.step >= len(self.steps):
            return 9, put
        return 1, put | {2: self.mid.ljust(8)} | self._begin()

    def _source(self) -> str:
        from runner.programs import _code, patched_source
        return _code(patched_source(self.mid))

    def _begin(self) -> dict:
        self.typed = self.steps[self.step]
        key = self.typed["KEY"].upper()
        size = 0 if self.step == 0 and key == "START" else len(self.commarea)
        self.browses = {}
        return {3: self.commarea.ljust(32767, b"\0"), 4: size, 5: AID.get(key, AID["ENTER"]), 6: self.tranid,
                7: 122199, 8: 0}

    def _end(self, a: list[Param]) -> None:
        """A program gave control back: its task is finished."""
        if not self.cics:
            self.over = True
            return
        if self.abended:
            self.rollback()
        else:
            self.commit()
        if "COMMAREAOUT" in self.p.out_extras:
            n = self.p.reclen("COMMAREAOUT")
            area = self.commarea if "SCREEN" in self.p.extras else a[2].raw
            self.commareas.append(area[:n].ljust(n, b"\0").decode("latin-1"))
        self.step += 1

    # ── CICS ──────────────────────────────────────────────────────────────────

    def cics_command(self, c, a: list[Param]) -> tuple[int, dict]:
        arg = {k: a[n - 1] for k, n in c.args.items()}
        f = self._abend_command if c.verb == "ABEND" else getattr(self, "_" + c.verb.lower())
        resp, put, act = f(c, arg)
        if resp:
            what = arg.get("DATASET") or arg.get("PROGRAM") or arg.get("MAP") or arg.get("QUEUE")
            self.events.append(f"{c.verb} {what.text if what else ''}: {NAME.get(resp, f'RESP {resp}')}")
            if not c.flags & {"NOHANDLE", "RESP"}:
                if c.verb == "XCTL" and "ON-PGMIDERR" in c.flags:
                    act = 4
                elif "ON-ABEND" in c.flags and not self.trapped:
                    self.trapped, act = True, 3
                else:
                    act = self._abend(f"no handler for {NAME.get(resp, resp)}")
        put |= {2: resp, 3: 0}
        for name in ("RESP", "RESP2"):
            if name in c.args:
                put[c.args[name]] = resp if name == "RESP" else 0
        return act, put

    def _abend(self, code: str) -> int:
        self.events.append(f"ABEND {code}")
        self.abended = self.over = True
        return 1

    def _file(self, arg) -> tuple[str, tuple[int, int]]:
        name = arg["DATASET"].text.upper()
        base, _, span, _ = FILES.get(name, (None, 0, (0, 0), None))
        return (base if base in self.files else None), span

    def _find(self, base: str, span) -> list[tuple[bytes, bytes]]:
        """(key on this path, record) in key order. An alternate index has its own key order."""
        at, n = span
        return sorted((r[at:at + n], r) for r in self.files[base].values())

    def _read(self, c, arg):
        base, span = self._file(arg)
        if not base:
            return 12, {}, 0
        if bad := self.failing(base, "READ"):
            return int(bad), {}, 0
        key = arg["RIDFLD"].raw[:span[1]]
        found = [r for k, r in self._find(base, span) if k == key]
        if not found:
            return 13, {}, 0
        if "UPDATE" in c.flags:
            self.held[base] = found[0]
        return (15 if len(found) > 1 else 0), {c.args["INTO"]: found[0]}, 0

    def _startbr(self, c, arg):
        base, span = self._file(arg)
        if not base:
            return 12, {}, 0
        if bad := self.failing(base, "START"):
            return int(bad), {}, 0
        key = arg["RIDFLD"].raw[:span[1]]
        if base in self.browses:
            return 16, {}, 0
        if key != b"\xff" * len(key) and not any(k >= key for k, _ in self._find(base, span)):
            return 13, {}, 0  # all X'FF' means: start at the end, to read backwards
        self.browses[base] = (key, "START")
        return 0, {}, 0

    def _browse(self, c, arg, forward: bool):
        base, span = self._file(arg)
        if not base or base not in self.browses:
            return 16, {}, 0
        if bad := self.failing(base, "READ"):
            return int(bad), {}, 0
        last, how = self.browses[base]
        key = arg["RIDFLD"].raw[:span[1]]
        if key != last:  # the program moved the browse
            last, how = key, "START"
        rows = self._find(base, span)
        if forward:
            row = next((r for r in rows if r[0] > last or (r[0] == last and how != "NEXT")), None)
        elif how == "START" and last != b"\xff" * len(last):
            row = next((r for r in rows if r[0] == last), None)
            if not row:
                return 13, {}, 0
        else:
            row = next((r for r in reversed(rows) if r[0] < last or (r[0] == last and how == "NEXT")), None)
        if not row:
            return 20, {}, 0
        self.browses[base] = (row[0], "NEXT" if forward else "PREV")
        return 0, {c.args["INTO"]: row[1], c.args["RIDFLD"]: row[0]}, 0

    def _readnext(self, c, arg):
        return self._browse(c, arg, True)

    def _readprev(self, c, arg):
        return self._browse(c, arg, False)

    def _endbr(self, c, arg):
        return (0 if self.browses.pop(self._file(arg)[0], None) else 16), {}, 0

    def _write(self, c, arg):
        base, (at, n) = self._file(arg)
        if not base:
            return 12, {}, 0
        if bad := self.failing(base, "WRITE"):
            return int(bad), {}, 0
        size = self.p.file(base).reclen
        rec = arg["FROM"].raw.ljust(size)[:size]
        key = arg["RIDFLD"].raw[:n]
        if key != rec[at:at + n]:
            return 16, {}, 0
        if key in self.files[base]:
            return 14, {}, 0
        self.files[base][key] = rec
        self.events.append(f"WRITE {base} {key.decode('latin-1')}")
        return 0, {}, 0

    def _rewrite(self, c, arg):
        base, _ = self._file(arg)
        if not base:
            return 12, {}, 0
        if bad := self.failing(base, "REWRITE"):
            return int(bad), {}, 0
        f = self.p.file(base)
        at, n = f.key_span
        rec, old = arg["FROM"].raw.ljust(f.reclen)[:f.reclen], self.held.pop(base, None)
        if not old or old[at:at + n] != rec[at:at + n]:  # nothing read for update, or another key
            return 16, {}, 0
        self.files[base][rec[at:at + n]] = rec
        self.events.append(f"REWRITE {base} {rec[at:at + n].decode('latin-1')}")
        return 0, {}, 0

    def _delete(self, c, arg):
        base, (at, n) = self._file(arg)
        if not base:
            return 12, {}, 0
        if bad := self.failing(base, "DELETE"):
            return int(bad), {}, 0
        old = self.held.pop(base, None)
        if not old:
            return 16, {}, 0
        del self.files[base][old[at:at + n]]
        self.events.append(f"DELETE {base} {old[at:at + n].decode('latin-1')}")
        return 0, {}, 0

    def _receive(self, c, arg):
        if AID.get(self.typed["KEY"].upper(), "'") in "_%>,":  # CLEAR and the PA keys send no fields
            return 36, {}, 0
        area = bytearray(arg["INTO"].raw)
        for f in self.fields:
            value = self.typed.get(f.name) or self.shown.get(f.name)  # what is on the screen comes back with it
            area[f.offset:f.offset + 7] = struct.pack(">h", len(value or "")) + b"\0" * 5
            at = f.offset + 7
            area[at:at + f.length] = value.ljust(f.length)[:f.length].encode("latin-1") if value else b"\0" * f.length
        return 0, {c.args["INTO"]: bytes(area[:len(arg["INTO"].raw)])}, 0

    def _send(self, c, arg):
        if "MAP" not in arg:
            self.events.append(f"SEND TEXT {_clean(arg['FROM'].raw).strip()}")
            return 0, {}, 0
        area = arg["FROM"].raw
        if "ERASE" in c.flags:
            self.shown = {}
        cursor, row = "", {}
        for f in self.fields:
            at, data = f.offset, area[f.offset + 7:f.offset + 7 + f.length]
            if not cursor and area[at:at + 2] == b"\xff\xff":
                cursor = f.name
            if data.strip(b"\0"):
                self.shown[f.name] = _clean(data).rstrip()
            row |= {f.name: self.shown.get(f.name, ""), f.name + "A": _clean(area[at + 2:at + 3]), f.name + "C": _clean(area[at + 3:at + 4])}
        row |= {"STEP": f"{self.step + 1:02}", "CURSOR": cursor}
        self.screens.append("".join(row[x.name].ljust(x.length)[:x.length] for x in self.p.layout("SCREENOUT")))
        return 0, {}, 0

    def _known(self, arg) -> bool:
        name = arg["PROGRAM"].text.upper()
        return bool(re.fullmatch(r"[A-Z0-9]{1,8}", name)) and (SAMPLES / f"{name}.cbl").exists()

    def _xctl(self, c, arg):
        if not self._known(arg):
            return 27, {}, 0
        self.events.append(f"XCTL {arg['PROGRAM'].text}")
        if "COMMAREA" in arg:
            self.commarea = arg["COMMAREA"].raw
        self.over = True
        return 0, {}, 1

    def _link(self, c, arg):
        if not self._known(arg):
            return 27, {}, 0
        self.events.append(f"LINK {arg['PROGRAM'].text}")
        self.links += 1
        return 0, {}, 2

    def _return(self, c, arg):
        if self.links:
            self.links -= 1
            return 0, {}, 1
        if "TRANSID" in arg:
            self.tranid = arg["TRANSID"].text
            self.commarea = arg["COMMAREA"].raw if "COMMAREA" in arg else b""
            self.events.append(f"RETURN {self.tranid}")
        else:
            self.over = True
            self.events.append("RETURN")
        return 0, {}, 1

    def _abend_command(self, c, arg):
        return 0, {}, self._abend(arg["ABCODE"].text if "ABCODE" in arg else "")

    def _syncpoint(self, c, arg):
        self.events.append("SYNCPOINT ROLLBACK" if "ROLLBACK" in c.flags else "SYNCPOINT")
        self.rollback() if "ROLLBACK" in c.flags else self.commit()
        return 0, {}, 0

    def _asktime(self, c, arg):
        return 0, {c.args["ABSTIME"]: ABSTIME + self.clock}, 0

    def _formattime(self, c, arg):
        sep = lambda name, default: (arg[name].text or default) if name in arg else default if name in c.flags else ""
        d, t = sep("DATESEP", "/"), sep("TIMESEP", ":")
        # ponytail: always now, whatever ABSTIME was passed. The clock starts at midnight and moves only with the messages read.
        s, ms = divmod(self.clock, 1000)
        values = {"YYYYMMDD": f"{TODAY:%Y}{d}{TODAY:%m}{d}{TODAY:%d}", "MMDDYYYY": f"{TODAY:%m}{d}{TODAY:%d}{d}{TODAY:%Y}",
                  "MMDDYY": f"{TODAY:%m}{d}{TODAY:%d}{d}{TODAY:%y}", "YYMMDD": f"{TODAY:%y}{d}{TODAY:%m}{d}{TODAY:%d}",
                  "YYDDD": f"{TODAY:%y%j}", "TIME": f"{s // 3600:02}{t}{s // 60 % 60:02}{t}{s % 60:02}", "MILLISECONDS": str(ms)}
        return 0, {c.args[k]: int(v) if arg[k].numeric else v.ljust(len(arg[k].raw)) for k, v in values.items() if k in arg}, 0

    def _assign(self, c, arg):
        return 0, {c.args[k]: v.ljust(len(arg[k].raw)) for k, v in {"APPLID": "CARDDEMO", "SYSID": "CICS"}.items() if k in arg}, 0

    def _inquire(self, c, arg):
        return (0 if self._known(arg) else 27), {}, 0

    def _retrieve(self, c, arg):
        """The trigger message MQ starts a transaction with."""
        return 0, {c.args["INTO"]: (b"TM  " + b"\0" * 4 + b"CARD.DEMO.REQUEST".ljust(48) + b" " * 112)[:len(arg["INTO"].raw)]}, 0

    def _writeq(self, c, arg):
        if bad := self.failing("TDQUEUE", "WRITE"):
            return int(bad), {}, 0
        self.queues["TDQUEUE"].append(arg["QUEUE"].text.ljust(4)[:4] + _clean(arg["FROM"].raw).ljust(122)[:122])
        return 0, {}, 0

    # ── DB2 ───────────────────────────────────────────────────────────────────

    def sql_command(self, c, a: list[Param]) -> tuple[int, dict]:
        code, put = self._sql(c, a)
        text = "" if code >= 0 else f"SQLCODE {code}"
        return 0, put | {2: code, 3: SQLSTATE.get(code, "58004"), 4: struct.pack(">h", len(text)) + text.ljust(70).encode()}

    def _sql(self, c, a: list[Param]) -> tuple[int, dict]:
        op = {"SELECT": "READ", "FETCH": "READ", "INSERT": "WRITE", "UPDATE": "REWRITE", "DELETE": "DELETE",
              "OPEN": "OPEN", "CLOSE": "CLOSE"}[c.verb]
        table = "AUTHFRDS" if "AUTHFRDS" in c.sql else "TRANTYPE"
        if self.p.file(table) and (bad := self.failing(table, op)):
            return int(bad), {}

        def value(nums):
            if len(nums) == 2:  # VARCHAR: a length and a text
                return a[nums[1] - 1].raw.decode("latin-1")[:max(0, a[nums[0] - 1].value)]
            p = a[nums[0] - 1]
            return p.value if p.numeric else p.raw.decode("latin-1")

        def give(row):
            put = {}
            for nums, v in zip(c.into, row):
                if len(nums) == 2:
                    put |= {nums[0]: len(v), nums[1]: v.ljust(len(a[nums[1] - 1].raw))}
                else:
                    put[nums[0]] = v if a[nums[0] - 1].numeric else str(v).ljust(len(a[nums[0] - 1].raw))
            return put

        sql = re.sub(r"\b(CARDDEMO|SYSIBM)\.", "", c.sql, flags=re.I)
        sql = re.sub(r"\bCURRENT\s+DATE\b", f"'{TODAY}'", sql, flags=re.I)
        sql = re.sub(r"\bFETCH\s+FIRST\s+(\d+)\s+ROWS?\s+ONLY\b", r"LIMIT \1", sql, flags=re.I)
        try:
            if c.verb == "FETCH":
                if c.cursor not in self.cursors:
                    return -501, {}
                row = self.cursors[c.cursor].fetchone()
                return (0, give(row)) if row else (100, {})
            if c.verb == "CLOSE":
                return (0 if self.cursors.pop(c.cursor, None) else -501), {}
            if c.verb == "OPEN" and c.cursor in self.cursors:
                return -502, {}
            cur = self.db.execute(sql, [value(b) for b in c.binds])
            if c.verb == "OPEN":
                self.cursors[c.cursor] = cur
                return 0, {}
            if c.verb == "SELECT":
                rows = cur.fetchmany(2)
                return (100, {}) if not rows else (-811, {}) if len(rows) > 1 else (0, give(rows[0]))
            return (0 if cur.rowcount else 100), {}
        except sqlite3.IntegrityError as e:
            return (-532 if "FOREIGN" in str(e) else -803), {}
        except sqlite3.OperationalError as e:
            if "user-defined function" in str(e):
                return -180, {}  # TIMESTAMP_FORMAT could not read the value
            raise

    # ── IMS ───────────────────────────────────────────────────────────────────

    def dli_command(self, c, a: list[Param]) -> tuple[int, dict]:
        seg = c.sql or "PAUTSUM0"
        where = {k.split()[1]: a[n - 1].raw for k, n in c.args.items() if k.startswith("WHERE")}
        given = a[c.args["FROM"] - 1].raw if "FROM" in c.args else b""
        status, rec = self._dli(c.verb, seg, where, given)
        return 0, {2: status} | ({c.args["INTO"]: rec} if rec is not None else {})

    def _dli(self, verb: str, seg: str, where: dict[str, bytes], given: bytes) -> tuple[str, bytes | None]:
        op = {"SCHD": "OPEN", "TERM": "CLOSE", "CHKP": "CLOSE", "ISRT": "WRITE", "REPL": "REWRITE", "DLET": "DELETE"}.get(verb, "READ")
        if bad := self.failing(seg, op):
            return str(bad), None
        roots, kids, at = self.ims["PAUTSUM0"], self.ims["PAUTDTL1"], self.at
        if verb == "SCHD":
            if self.scheduled:
                return "TC", None
            self.scheduled = True
        elif verb == "TERM":
            self.commit()
        elif verb == "CHKP":
            self.commit()
        elif verb in ("GU", "GN") and seg == "PAUTSUM0":
            key = packed(where[seg][:6]) if seg in where else None
            if seg in where:
                found = key if key in roots else None
            else:
                found = min((k for k in roots if verb == "GU" or at["root"] is None or k > at["root"]), default=None)
            if found is None:
                return ("GE" if verb == "GU" else "GB"), None
            at.update(root=found, child=None, held=seg)
            return "  ", roots[found]
        elif verb == "GNP":
            if at["root"] is None:
                return "GP", None
            later = sorted(k for k in kids if k[0] == at["root"] and (at["child"] is None or k[1] > at["child"])
                           and (seg not in where or k[1] == where[seg][:8]))
            if not later:
                return "GE", None
            at.update(child=later[0][1], held=seg)
            return "  ", kids[later[0]]
        elif verb == "ISRT" and seg == "PAUTSUM0":
            key = packed(given[:6])
            if key in roots:
                return "II", None
            roots[key] = given.ljust(100, b"\0")[:100]
            at.update(root=key, child=None, held=None)
        elif verb == "ISRT":
            root = packed(where["PAUTSUM0"][:6]) if "PAUTSUM0" in where else at["root"]
            if root not in roots:
                return "GE", None
            if (root, given[:8]) in kids:
                return "II", None
            kids[root, given[:8]] = given.ljust(200, b"\0")[:200]
            at.update(root=root, child=given[:8], held=None)
        elif verb in ("REPL", "DLET"):
            if at.get("held") != seg:
                return "DJ", None  # no get before it
            key = at["root"] if seg == "PAUTSUM0" else (at["root"], at["child"])
            store = self.ims[seg]
            if verb == "REPL":
                if (packed(given[:6]) != key) if seg == "PAUTSUM0" else (given[:8] != key[1]):
                    return "DA", None  # the key field may not change
                store[key] = given.ljust(len(store[key]), b"\0")[:len(store[key])]
            else:
                del store[key]
                if seg == "PAUTSUM0":
                    for k in [k for k in kids if k[0] == key]:
                        del kids[k]
            at["held"] = None
        return "  ", None

    def cbltdli(self, a: list[Param]) -> tuple[int, dict]:
        """CALL 'CBLTDLI' USING function, PCB, I/O area, SSAs."""
        verb, pcb, db = a[0].text.replace("GH", "G"), a[1].raw, a[1].raw[:8].decode("latin-1").strip()
        if db in ("PASFLDBD", "PADFLDBD"):
            status = self.failing(db, "WRITE") or "  "
            if status == "  ":
                self.queues[db].append(a[2].raw.decode("latin-1"))
            return 0, {2: pcb[:10] + status.encode() + pcb[12:]}
        ssas = [x.raw for x in a[3:]]
        seg = ssas[-1][:8].decode("latin-1").strip() if ssas else SEGMENTS[0]
        where = {s[:8].decode("latin-1").strip(): s[19:] for s in ssas if s[8:9] == b"("}  # SEGMENT(FIELD   EQvalue)
        status, rec = self._dli(verb, seg, where, a[2].raw)
        return 0, {2: pcb[:10] + status.encode() + pcb[12:]} | ({3: rec} if rec is not None else {})

    # ── MQ ────────────────────────────────────────────────────────────────────

    def mq(self, call: str, a: list[Param]) -> tuple[int, dict]:
        n, put, reason = len(a), {}, 0
        writes = call in ("MQPUT", "MQPUT1")
        if call == "MQOPEN":
            name = a[1].raw[12:60].decode("latin-1").strip(" \0")
            key = "MQIN" if not a[2].value & 16 else "MQOUT"
            reason = self.failing(key, "OPEN") or (0 if name else 2152)
            if not reason:
                self.handles[len(self.handles) + 1] = name
                put[4] = len(self.handles)
        elif call == "MQGET":
            reason = self.failing("MQIN", "READ") or (0 if self.messages else 2033)
            if not reason:
                self.clock = self.sent - len(self.messages)
                msg = self._message(self.messages.pop(0))[:max(0, a[4].value)]
                md = a[2].raw
                put |= {3: md[:48] + b"MSG".ljust(24) + b"CORREL".ljust(24) + md[96:100] + b"CARD.DEMO.REPLY".ljust(48) + md[148:],
                        6: msg.encode("latin-1"), 7: len(msg)}
        elif writes:
            reason = self.failing("MQOUT", "WRITE") or 0
            if not reason:
                name = a[1].raw[12:60].decode("latin-1").strip(" \0") if call == "MQPUT1" else self.handles.get(a[1].value, "")
                self.queues["MQOUT"].append(name.ljust(48)[:48] + _clean(a[5].raw[:max(0, a[4].value)]).ljust(200)[:200])
        else:
            reason = self.failing("MQOUT" if "REPLY" in self.handles.get(a[1].value, "") else "MQIN", "CLOSE") or 0
        return 0, put | {n - 1: 2 if reason else 0, n: int(reason)}

    def _message(self, record: str) -> str:
        """Authorisation requests travel as comma-separated values; the others as the record itself."""
        lay = self.p.layout("MQIN")
        if len(lay) < 10:
            return record
        return ",".join(record[f.offset:f.offset + f.length].strip() for f in lay)

    # ── the pipe ──────────────────────────────────────────────────────────────

    def answer(self, entry: str, a: list[Param]) -> tuple[int, dict]:
        if entry == "LGEXEC":
            key = a[0].text
            if key in ("START", "NEXT"):
                return self.driver(a)
            c = self.commands[key]
            if c.kind == "CICS":
                return self.cics_command(c, a)
            return self.sql_command(c, a) if c.kind == "SQL" else self.dli_command(c, a)
        if entry == "CBLTDLI":
            return self.cbltdli(a)
        if entry == "DSNTIAC":  # DB2's own message text for an SQLCODE
            code = struct.unpack(">i", a[2].raw[12:16])[0]
            return 0, {4: a[3].raw[:2] + f" DSNT408I SQLCODE = {code}".ljust(len(a[3].raw) - 2).encode()}
        return self.mq(entry, a)


def _clean(raw: bytes) -> str:
    """Screen text: anything that is not a printable character shows as a space."""
    return "".join(chr(b) if 32 <= b < 127 else " " for b in raw)


def play(region: Region, cmd: list[str], cwd: Path, env: dict, stdin: str, timeout: int) -> tuple[int, str, str]:
    """Run the COBOL side and answer its calls until it ends: (return code, stdout, stderr)."""
    to_us, from_cobol = os.pipe(), os.pipe()  # (read, write): our answers, their calls
    with open(cwd / "stdout.txt", "wb") as so, open(cwd / "stderr.txt", "wb") as se, open(cwd / "stdin.txt", "w+b") as si:
        si.write(stdin.encode("latin-1"))
        si.seek(0)
        p = subprocess.Popen(cmd, cwd=cwd, env={**env, "LG_FD_IN": str(to_us[0]), "LG_FD_OUT": str(from_cobol[1])},
                             stdin=si, stdout=so, stderr=se, pass_fds=(to_us[0], from_cobol[1]))
    os.close(to_us[0])
    os.close(from_cobol[1])
    note, count, until = "", 0, time.monotonic() + timeout
    buf = b""

    def take(n: int) -> bytes:
        nonlocal buf
        while len(buf) < n:
            if not select.select([from_cobol[0]], [], [], max(0.0, until - time.monotonic()))[0]:
                raise TimeoutError
            got = os.read(from_cobol[0], 1 << 16)
            if not got:
                raise EOFError
            buf += got
        out, buf = buf[:n], buf[n:]
        return out

    try:
        while True:
            entry = take(8).rstrip(b"\0").decode()
            params = []
            for _ in range(struct.unpack("i", take(4))[0]):
                kind, scale, size, value = struct.unpack("=iiiq", take(20))
                params.append(Param(kind, scale, value, take(size)))
            count += 1
            if count > MAX_COMMANDS:
                raise TimeoutError
            act, put = region.answer(entry, params)
            msg = struct.pack("=ii", act, len(put))
            for n, v in put.items():
                if isinstance(v, int):
                    msg += struct.pack("=iiiq", n, 1, 8, v)
                else:
                    b = v if isinstance(v, bytes) else v.encode("latin-1")
                    msg += struct.pack("=iii", n, 0, len(b)) + b
            sent = 0
            while sent < len(msg):
                sent += os.write(to_us[1], msg[sent:])
    except (EOFError, BrokenPipeError):
        pass
    except TimeoutError:
        note = f"\nStopped: still running after {timeout} s or {MAX_COMMANDS} commands"
        p.kill()
    except BaseException:
        p.kill()
        raise
    finally:
        os.close(to_us[1])
        os.close(from_cobol[0])
        p.wait()
    read = lambda name: (cwd / name).read_bytes().decode("latin-1")
    return (-1 if note else p.returncode), read("stdout.txt"), read("stderr.txt") + note
