"""Build and run any batch program from runner/programs.py on GnuCOBOL, with coverage.

Indexed files are loaded and unloaded by small COBOL programs generated from each file's record length
and keys, so no program needs a hand-written loader. CBACT04C keeps its own runner (runner/run.py).
"""
import hashlib
import os
import re
import shutil
import subprocess
import tempfile
import time
from contextlib import nullcontext
from pathlib import Path

from runner import coverage, mainframe, region
from runner.build import CompileError, cobc, one_at_a_time, put
from runner.paths import BUILD, CPY, HARNESS, IO_FAULT, MISSING, as_guest, program_env
from runner.programs import BATCH, CALLEES, UPLOADED, cpy_dirs, patched_source, sample_records, spec

COB_FLAGS = ["-std=ibm", "-fsign=EBCDIC", "-fdefaultbyte=32", "-g", "-A", "--coverage -fno-lto -O0",
             "-Q", "--coverage -fno-lto", "-I", str(CPY)]
STUBS = [  # IBM services and CardDemo assembler routines the batch programs call
    (["-m", "-free", "-o", "CEE3ABD.so", str(HARNESS / "CEE3ABD.cob")], "CEE3ABD.so"),
    (["-m", "-free", "-o", "COBDATFT.so", str(HARNESS / "COBDATFT.cob")], "COBDATFT.so"),
    (["-m", "-o", "MVSWAIT.so", str(HARNESS / "MVSWAIT.c")], "MVSWAIT.so"),
    (["-m", "-o", "CEEDAYS.so", str(HARNESS / "CEEDAYS.c")], "CEEDAYS.so"),
    (["-x", "-free", "-o", "DRVDTC", str(HARNESS / "DRVDTC.cob")], "DRVDTC"),
    (["-m", "-o", "IOFAULT.so", str(HARNESS / "IOFAULT.c")], "IOFAULT.so"),  # preloaded, never called
    (["-m", "-o", "LGEXEC.so", str(HARNESS / "LGEXEC.c")], "LGEXEC.so"),  # the way into runner/region.py
    (["-x", "-I", str(HARNESS / "cpy"), "-o", "LGDRV", str(HARNESS / "LGDRV.cob")], "LGDRV"),
]
GEN = BUILD / "gen"
SAFE = "one at a time"  # in every stamp, so that a program built before builds took turns is built again


def _stale(target: Path, stamp: str) -> bool:
    s = target.with_name(target.name + ".stamp")
    if target.exists() and s.exists() and s.read_text() == stamp:
        return False
    return True


def _mark(target: Path, stamp: str) -> None:
    target.with_name(target.name + ".stamp").write_text(stamp)


@one_at_a_time  # tests of changed copies run at the same time and share the loaders
def _compile(args: list[str], target: Path, stamp: str, cwd: Path = BUILD) -> None:
    if not _stale(target, stamp):
        return
    p = cobc(args, cwd=cwd)
    if p.returncode != 0:
        raise CompileError(f"{target.name}: {(p.stderr or p.stdout).strip()[:2000]}")
    _mark(target, stamp)


def _build_stubs() -> None:
    BUILD.mkdir(exist_ok=True)
    for args, out in STUBS:
        src = Path(args[-1])
        _compile(args, BUILD / out, hashlib.sha256(src.read_bytes()).hexdigest())


IO_OPS = ("OPEN", "READ", "WRITE", "REWRITE", "START", "DELETE", "CLOSE")


def parse_fault(mid: str, fault: str) -> list[str]:
    """[SELECT name, operation, status, n?] from "<file key> <operation> <status>[ #n]". ValueError if it is not one.
    For what the stand-in holds, the status is the one the program tests: a RESP, an SQLCODE, an IMS or an MQ code."""
    if held := re.fullmatch(r"([A-Z0-9]+) ([A-Z]+) (\S+?)(?: #([1-9][0-9]?))?", fault) if isinstance(fault, str) else None:
        f = spec(mid).file(held[1])
        if f and f.org in region.ORGS and held[2] in IO_OPS and re.fullmatch(region.FAULT_STATUS[f.org], held[3]):
            return [f.key, held[2], held[3], *([held[4]] if held[4] else [])]
    m = re.fullmatch(r"([A-Z0-9-]+) ([A-Z]+) ([1-9][0-9])(?: #([1-9][0-9]?))?", fault) if isinstance(fault, str) else None
    f = spec(mid).file(m[1]) if m else None
    if not f or m[2] not in IO_OPS or f.org in region.ORGS:
        raise ValueError(f'{IO_FAULT} must be "<file> <{"|".join(IO_OPS)}> <status 10-99>[ #n]", with a file of {mid}')
    return [f.fd, m[2], m[3], *([m[4]] if m[4] else [])]


def fault_env(mid: str, files: dict) -> dict[str, str]:
    """Extra environment for the program under test when the test asks for an I/O failure."""
    if not files.get(IO_FAULT) or spec(mid).file(files[IO_FAULT].split()[0]).org in region.ORGS:
        return {}
    _build_stubs()
    # The loader splits LD_PRELOAD at spaces, and only warns, so a folder with a space in its name would switch
    # the failures off. Preload by name and give the folder in LD_LIBRARY_PATH, which is split at colons only.
    path = ":".join(filter(None, [str(BUILD), os.environ.get("LD_LIBRARY_PATH")]))
    return {"LG_IO_FAULT": ":".join(parse_fault(mid, files[IO_FAULT])), "LD_PRELOAD": "IOFAULT.so",
            "LD_LIBRARY_PATH": path}


@one_at_a_time
def build(mid: str) -> None:
    _build_stubs()
    GEN.mkdir(exist_ok=True)
    for m in [*CALLEES.get(mid, []), mid]:
        if BATCH.get(m) == "region":
            _build_region_program(m)
            continue
        text = patched_source(m)
        extra = [str(d) for d in cpy_dirs(m) if d != CPY]  # an upload's own copybooks come first
        cpys = "".join(sorted(f"{p.name}{p.stat().st_mtime_ns}" for d in cpy_dirs(m) for p in d.iterdir()))
        stamp = hashlib.sha256((text + cpys + " ".join(COB_FLAGS + extra) + SAFE).encode("latin-1")).hexdigest()
        put(BUILD / f"{m}.cbl", text)  # gcov maps lines to this copy
        inc = [a for d in extra for a in ("-I", d)]
        _compile(["-m", *inc, *COB_FLAGS, "-o", f"{m}.so", f"{m}.cbl"], BUILD / f"{m}.so", stamp)


def _build_region_program(mid: str) -> None:
    """Compile the program with its EXEC blocks turned into calls. Every line keeps its number (runner/mainframe.py)."""
    mainframe.write_copybooks()
    text = mainframe.translate(mid, patched_source(mid))[0]
    flags = [*COB_FLAGS[:-1], str(mainframe.SCREEN_CPY), f"-ftext-column={mainframe.WIDTH + 20}"]
    stamp = hashlib.sha256((text + "".join(mainframe.copybooks()[0].values()) + " ".join(flags) + SAFE).encode("latin-1")).hexdigest()
    put(BUILD / f"{mid}.cbl", text)
    if _stale(BUILD / f"{mid}.so", stamp):
        with tempfile.TemporaryDirectory() as tmp:  # cobc writes in tiny pieces: minutes on a WSL Windows drive, a second here
            shutil.copy(BUILD / f"{mid}.cbl", tmp)
            p = cobc(["-m", *flags, "-o", f"{mid}.so", f"{mid}.cbl"], cwd=Path(tmp))
            if p.returncode != 0:
                raise CompileError(f"{mid}.so: {(p.stderr or p.stdout).strip()[:2000]}")
            for out in [*Path(tmp).glob("*.gcno"), Path(tmp) / f"{mid}.so"]:
                shutil.copy(out, BUILD)
        _mark(BUILD / f"{mid}.so", stamp)


def compile_copy(mid: str, text: str, out: Path, edit=None, dialect: list[str] | None = None) -> None:
    """Compile a changed copy of the program into its own folder, for run(..., lib=out). No coverage; nothing in build/ changes.
    edit: a last change to the text cobc gets, whose lines may be longer than 72 columns. dialect: compiler settings in place of the usual ones (runner/drift.py)."""
    out.mkdir()
    flags = [*(dialect or COB_FLAGS[:COB_FLAGS.index("-g")]), "-A", "-O0 -fno-lto", "-Q", "-fno-lto"]
    if BATCH.get(mid) == "region":
        text = mainframe.translate(mid, text)[0]
        flags += ["-I", str(mainframe.SCREEN_CPY)]
    else:
        flags += [a for d in cpy_dirs(mid) for a in ("-I", str(d))]
        if edit:
            lines = [l[:72] for l in text.split("\n")]
            for n in range(len(lines) - 1, 0, -1):  # a quoted text that runs on would run to the wider margin: join it
                if lines[n][6:7] == "-":
                    lines[n - 1], lines[n] = lines[n - 1].ljust(72) + lines[n][7:].lstrip()[1:], ""
            text = "\n".join(lines)
    if edit:
        text = edit(text)
    if edit or BATCH.get(mid) == "region":
        flags.append(f"-ftext-column={mainframe.WIDTH + 20}")
    (out / f"{mid}.cbl").write_text(text, encoding="latin-1", newline="\n")
    p = cobc(["-m", *flags, "-o", f"{mid}.so", f"{mid}.cbl"], cwd=out)
    if p.returncode != 0:
        raise CompileError(f"{mid}.so: {(p.stderr or p.stdout).strip()[:2000]}", p.stderr or p.stdout)


# ── generated loader / unloader for one indexed-file shape ────────────────────

def _key_record(name: str, off: int, length: int, reclen: int) -> str:
    rest = reclen - off - length
    return (f"01 {name}-R.\n" + (f"   05 FILLER PIC X({off}).\n" if off else "")
            + f"   05 {name} PIC X({length}).\n" + (f"   05 FILLER PIC X({rest}).\n" if rest else ""))


def _ix_program(name: str, mode: str, reclen: int, key: tuple[int, int], alts: list) -> str:
    """mode 'load': fixed records LGSEQ -> indexed LGIDX. mode 'unload': the reverse, in key order."""
    alt_sel = "".join(f"\n        ALTERNATE RECORD KEY IS K{i + 1}" + (" WITH DUPLICATES" if d else "")
                      for i, (_, _, d) in enumerate(alts))
    alt_rec = "".join(_key_record(f"K{i + 1}", o, n, reclen) for i, (o, n, _) in enumerate(alts))
    if mode == "load":
        body = """    OPEN INPUT SEQ-F OUTPUT IX-F
    PERFORM UNTIL WS-S1 NOT = '00'
        READ SEQ-F
        IF WS-S1 = '00'
            WRITE IX-REC FROM SEQ-REC
            IF WS-S2 NOT = '00' AND WS-S2 NOT = '02'
                DISPLAY 'LOADER: RECORD NOT LOADED, STATUS ' WS-S2 ' KEY ' K0
            END-IF
        END-IF
    END-PERFORM"""
    else:
        body = """    OPEN INPUT IX-F OUTPUT SEQ-F
    IF WS-S2 NOT = '00'
        STOP RUN
    END-IF
    PERFORM UNTIL WS-S2 NOT = '00' AND WS-S2 NOT = '02'
        READ IX-F NEXT RECORD
        IF WS-S2 = '00' OR WS-S2 = '02'
            WRITE SEQ-REC FROM IX-REC
        END-IF
    END-PERFORM"""
    return f"""IDENTIFICATION DIVISION.
PROGRAM-ID. {name}.
ENVIRONMENT DIVISION.
INPUT-OUTPUT SECTION.
FILE-CONTROL.
    SELECT SEQ-F ASSIGN TO LGSEQ ORGANIZATION IS SEQUENTIAL FILE STATUS IS WS-S1.
    SELECT IX-F ASSIGN TO LGIDX ORGANIZATION IS INDEXED ACCESS MODE IS DYNAMIC
        RECORD KEY IS K0{alt_sel}
        FILE STATUS IS WS-S2.
DATA DIVISION.
FILE SECTION.
FD SEQ-F RECORD CONTAINS {reclen} CHARACTERS.
01 SEQ-REC PIC X({reclen}).
FD IX-F RECORD CONTAINS {reclen} CHARACTERS.
01 IX-REC PIC X({reclen}).
{_key_record("K0", key[0], key[1], reclen)}{alt_rec}WORKING-STORAGE SECTION.
01 WS-S1 PIC XX VALUE '00'.
01 WS-S2 PIC XX VALUE '00'.
PROCEDURE DIVISION.
{body}
    CLOSE SEQ-F IX-F
    STOP RUN.
"""


@one_at_a_time
def _ix_tool(mode: str, reclen: int, key: tuple[int, int], alts: list) -> Path:
    sig = f"{reclen}_{key[0]}_{key[1]}" + "".join(f"_{o}_{n}{'d' if d else ''}" for o, n, d in alts)
    name = f"{'LD' if mode == 'load' else 'UL'}{hashlib.sha1(sig.encode()).hexdigest()[:6].upper()}"
    exe = GEN / name
    src = _ix_program(name, mode, reclen, key, alts)
    put(GEN / f"{name}.cob", src)
    _compile(["-x", "-free", "-o", name, f"{name}.cob"], exe, hashlib.sha256(src.encode()).hexdigest(), cwd=GEN)
    return exe


# ── one run ────────────────────────────────────────────────────────────────────

def _records_bytes(recs: list[str], reclen: int, line: bool, varying: bool = False) -> bytes:
    if varying:  # 2-byte big-endian length, 2 zero bytes, then the record itself
        return b"".join(len(r[:reclen]).to_bytes(2, "big") + b"\0\0" + r[:reclen].encode("latin-1") for r in recs)
    return "".join(r.ljust(reclen)[:reclen] + ("\n" if line else "") for r in recs).encode("latin-1")


def _read_records(path: Path, reclen: int, line: bool, varying: bool = False) -> list[str]:
    if not path.exists():
        return []
    raw = path.read_bytes().decode("latin-1")
    if line:
        return [l.ljust(reclen) for l in raw.split("\n") if l]
    if varying:
        out, i = [], 0
        while i + 4 <= len(raw):
            n = (ord(raw[i]) << 8) | ord(raw[i + 1])
            out.append(raw[i + 4:i + 4 + n])
            i += 4 + n
        return out
    return [raw[i:i + reclen] for i in range(0, len(raw), reclen)]


def run(mid: str, files: dict | None = None, timeout: float = 30, lib: Path | None = None, guest: bool = False) -> dict:
    """One run. lib: a folder from compile_copy whose program runs in place of the one in build/ (no coverage then)."""
    from runner.run import _lock  # one COBOL run at a time, shared with CBACT04C's runner
    files = files or {}
    p = spec(mid)
    if not lib:
        build(mid)
    with nullcontext() if lib else _lock, tempfile.TemporaryDirectory(prefix=f"lg-{mid.lower()}-") as tmp:
        work = Path(tmp)
        env = dict(program_env(), COB_LIBRARY_PATH=f"{lib}:{BUILD}" if lib else str(BUILD), COB_CURRENT_DATE="2022/07/18 00:00:00",
                   GCOV_PREFIX=str(work), GCOV_PREFIX_STRIP="99")
        log, unload = [], []
        given_to = lambda k: files.get(k) if files.get(k) is not None else sample_records(mid, k)
        held = [f for f in p.files if f.org in region.ORGS]  # in the stand-in, not on disk
        for f in p.files:
            if f in held:
                continue
            line = f.org == "LINE SEQUENTIAL"
            path = work / (f"{f.key}.idx" if f.org == "INDEXED" else f"{f.key}.dat")
            env[f"DD_{f.key}"] = str(path)
            given = files.get(f.key)
            if given == MISSING:  # not there at run time: its OPEN fails
                env[f"DD_{f.key}"] = str(work / "no-such-folder" / path.name)
                continue
            if f.is_input:
                recs = given if given is not None else sample_records(mid, f.key)
                if f.org == "INDEXED" and f.key_span:
                    seq = work / f"{f.key}.load"
                    seq.write_bytes(_records_bytes(recs, f.reclen, False))
                    r = subprocess.run([str(_ix_tool("load", f.reclen, f.key_span, f.alt_keys))], cwd=work,
                                       env={**env, "DD_LGSEQ": str(seq), "DD_LGIDX": str(path)},
                                       capture_output=True, encoding="latin-1", timeout=timeout)
                    log.append(r.stdout)
                else:
                    path.write_bytes(_records_bytes(recs, f.reclen, line, f.varying))
            if f.is_output and f.org == "INDEXED" and f.key_span:
                unload.append(f)
        for x in p.extras:  # SYSIN / CALLS
            if x in ("SCREEN", "COMMAREA"):
                continue
            if files.get(x) == MISSING:  # no file at all (SYSIN: nothing on standard input)
                env[f"DD_{x}"] = str(work / "no-such-folder" / f"{x}.dat")
                continue
            recs = files.get(x) if files.get(x) is not None else sample_records(mid, x)
            (work / f"{x}.dat").write_bytes(_records_bytes(recs, p.reclen(x), x == "SYSIN"))
            env[f"DD_{x}"] = str(work / f"{x}.dat")
        if p.entry == "call":
            env["DD_RESULTS"] = str(work / "RESULTS.dat")
        for g in work.glob("*.gcda"):  # loader coverage is not ours
            g.unlink()
        cmd = [str(BUILD / "DRVDTC")] if p.entry == "call" else ["cobcrun", mid]
        sysin = work / "SYSIN.dat"
        stdin = sysin.read_text(encoding="latin-1") if sysin.exists() else ""
        t0 = time.perf_counter()
        reg = None
        try:
            if p.entry == "region":
                fault = parse_fault(mid, files[IO_FAULT]) if files.get(IO_FAULT) else []
                nth = int(fault[3]) if len(fault) > 3 else None
                reg = region.Region(p, {k: given_to(k) for k in [*(f.key for f in held if f.is_input or files.get(f.key) == MISSING),
                                                                  *(x for x in p.extras if x != "SYSIN")]},
                                    (*fault[:3], nth) if fault else None)
                rc, sysout, err = region.play(reg, [str(BUILD / "LGDRV")], work,
                                              {**env, "COB_PRE_LOAD": "LGEXEC", **fault_env(mid, files)}, stdin, timeout)
                r = subprocess.CompletedProcess(cmd, rc, sysout, err)
            else:
                r = subprocess.run(cmd, cwd=work, env={**env, **fault_env(mid, files)}, input=stdin, capture_output=True,
                                   text=True, timeout=timeout, encoding="latin-1", **(as_guest(work, lib) if guest or mid in UPLOADED else {}))
            rc, out, sysout = r.returncode, r.stdout + r.stderr, r.stdout
        except subprocess.TimeoutExpired as e:
            rc, out, sysout = -1, f"{(e.stdout or b'')!s}\nTimed out after {timeout} s", ""
        duration_ms = int((time.perf_counter() - t0) * 1000)

        outputs = {}
        for f in p.files:
            if not f.is_output or files.get(f.key) == MISSING or f in held:
                continue
            path = work / (f"{f.key}.idx" if f.org == "INDEXED" else f"{f.key}.dat")
            if f in unload and (path.exists() or any(work.glob(f"{f.key}.idx*"))):
                seq = work / f"{f.key}.unload"
                subprocess.run([str(_ix_tool("unload", f.reclen, f.key_span, f.alt_keys))], cwd=work,
                               env={**env, "DD_LGSEQ": str(seq), "DD_LGIDX": str(path)},
                               capture_output=True, encoding="latin-1", timeout=timeout)
                outputs[f.key] = _read_records(seq, f.reclen, False)
            else:
                outputs[f.key] = _read_records(path, f.reclen, f.org == "LINE SEQUENTIAL", f.varying)
        if reg:
            outputs |= reg.outputs()
        if p.entry == "call":
            outputs["RESULTS"] = _read_records(work / "RESULTS.dat", 80, False)

        gcda = next((g for g in work.glob("*.gcda") if g.name.startswith(f"{mid}.so")), None)
        counts = coverage.lines_from_gcda(gcda, mid) if gcda else {}
        hit = {n for n, c in counts.items() if c > 0}
        arms = coverage.module_arms(mid)
        return {
            "rc": rc,
            "stdout": ("".join(log) + out)[-20000:],
            "sysout": sysout[-300000:],  # the program's own DISPLAY output, without runtime warnings
            **outputs,
            "output_keys": list(outputs),
            "duration_ms": duration_ms,
            "lines_hit": sorted(hit),
            "executable": sorted(counts),
            "fault_fired": (work / "io_fault_fired").exists() or bool(reg and reg.fault_fired),
            "arms_hit": coverage.arms_hit(hit, set(counts), arms=arms, counts=counts) if counts else [],
        }
