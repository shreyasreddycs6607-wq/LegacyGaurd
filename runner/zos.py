"""Run the tests of a CBACT04C test pack on a real z/OS and compare with what GnuCOBOL wrote.
`python zos.py make|send|run|fetch|compare` in the unpacked pack. See zos/README.md there. No AI here.

The VSAM definitions follow CardDemo's own JCL (INTCALC, TCATBALF, XREFFILE, DISCGRP, ACCTFILE; Apache-2.0)."""
import argparse
import ftplib
import getpass
import json
import re
from pathlib import Path

from runner.pack import changed, load
from runner.parity import NOTE, compare
from runner.paths import CPY, FILES, INPUT_KEYS, IO_FAULT, MISSING, ROOT, SOURCE
from runner.run import PARM_DATE

EBCDIC = "cp037"  # maps every latin-1 character to one byte, and the overpunched signs { } to X'C0' X'D0' as IBM does
KEYS = {"TCATBALF": (0, 17), "XREFFILE": (0, 16), "DISCGRP": (0, 16), "ACCTFILE": (0, 11)}  # offset, length
ALTERNATE = (25, 11)  # XREFFILE by account
OUTPUTS = ("TRANSACT", "ACCTFILE")
HLQ = re.compile(r"[A-Z#@$][A-Z0-9#@$]{0,7}(\.[A-Z#@$][A-Z0-9#@$]{0,7})*")

README = """# CBACT04C on a real mainframe

{n} of the {total} tests are prepared for z/OS. Data sets start with `{hlq}`.

This kit was checked without a mainframe: the data conversion and the comparison are tested, the JCL has not run on
z/OS yet. Expect to adjust it to your site.

You need: a z/OS user that may create data sets under `{hlq}`, IBM Enterprise COBOL, FTP access, Python 3.12 here.
CICS, DB2, IMS and MQ are not needed.

    python zos.py send --host HOST --user USER      upload the test data and submit the compile job
    python zos.py run --host HOST --user USER       submit one job per test, after the compile job ended with 0000 or 0004
    python zos.py fetch --host HOST --user USER     download the results, after the jobs ended
    python zos.py compare                           compare them with what GnuCOBOL wrote

The password is asked for and not stored. The connection is encrypted; `--plain` turns that off for a system without
TLS, and then the password travels readable. Submitting jobs over FTP can be switched off at a site: then submit the
files in `zos/jcl` your own way (as text), upload `zos/data` as binary, fixed-length records.

## If a job fails

- `IGYWCL` not found or an `IGY...` data set not found: ask for the COBOL procedure library of your system, or its prefix,
  and set it in `jcl/COMPILE.jcl` (`LNGPRFX=`).
- `VOLUMES` missing: run `python zos.py make --hlq {hlq} --volume VOLSER` with a disk name of your site.
- Job card refused: `make` takes `--account` and `--job-class`.
- User abend `U0999`: the program stopped itself. Its reason is in SYSOUT.

## What is compared

`TRANSACT` and `ACCTFILE`, field by field. Not compared: the two timestamps (they are the clock) and the FILLER bytes.
The program never fills the end of TRAN-DESC. GnuCOBOL leaves spaces there and z/OS may leave zero bytes: `compare` reads
those as spaces and says how often.

A difference is a finding, not automatically a mistake: the compiler, its options and the EBCDIC sort order can cause one.
{left_out}
{note}
"""


def records(key: str, recs: list[str]) -> list[bytes]:
    """The records as VSAM must get them: full length, EBCDIC, in EBCDIC key order. A record whose key is already there is
    dropped, as the loader on GnuCOBOL did (runner/harness/LOADIDX.cob)."""
    length, (at, size) = FILES[key][1], KEYS[key]
    seen, others, out = set(), set(), []
    for r in recs:
        b = r.ljust(length)[:length].encode(EBCDIC)
        other = b[ALTERNATE[0]:sum(ALTERNATE)] if key == "XREFFILE" else None
        if b[at:at + size] in seen or (other is not None and other in others):
            continue
        seen.add(b[at:at + size])
        others.add(other)
        out.append(b)
    return sorted(out, key=lambda b: b[at:at + size])


def left_out(case: dict) -> str | None:
    """Why a test cannot run there, or None."""
    f = case["files"]
    if f.get(IO_FAULT):
        return "makes a file operation fail, which needs LegacyGuard's harness"
    if any(f.get(k) == MISSING for k in INPUT_KEYS + ["TRANSACT"]):
        return "runs with a file missing, which stops a z/OS job before the program starts"
    if any(not f.get(k) for k in INPUT_KEYS):
        return "has an empty input file, which VSAM cannot open for reading before it was loaded once"
    if case["golden"].get("rc", 0):
        return "ends in an abend, which leaves no output files to compare"
    return None


def _card(name: str, opt: argparse.Namespace) -> list[str]:
    account = f"({opt.account})" if opt.account else ""  # the name is the second position: a comma stays
    return [f"//{name:<8} JOB {account},'LEGACYGUARD',CLASS={opt.job_class},MSGCLASS=H,", "//             NOTIFY=&SYSUID"]


def compile_jcl(opt: argparse.Namespace) -> str:
    """One job that brings the source and copybooks along, so nothing but this file has to reach the system."""
    q = opt.hlq
    out = [*_card("LGCOMP", opt), "//* COMPILES CBACT04C, UNCHANGED, INTO " + q + ".LOAD",
           "//CLEAN    EXEC PGM=IDCAMS", "//SYSPRINT DD SYSOUT=*", "//SYSIN    DD *",
           f"  DELETE {q}.CPY NONVSAM", f"  DELETE {q}.LOAD NONVSAM", "  SET MAXCC = 0", "/*",
           "//COPY     EXEC PGM=IEBUPDTE,PARM=NEW", "//SYSPRINT DD SYSOUT=*",
           f"//SYSUT2   DD DSN={q}.CPY,DISP=(NEW,CATLG,DELETE),", "//            UNIT=SYSDA,SPACE=(TRK,(5,5,5)),",
           "//            DCB=(RECFM=FB,LRECL=80,BLKSIZE=0)", "//SYSIN    DD DATA,DLM=@@"]
    for key in FILES:
        out += [f"./ ADD NAME={FILES[key][0]}", *_source(CPY / f"{FILES[key][0]}.cpy")]
    out += ["./ ENDUP", "@@", "//ALLOC    EXEC PGM=IEFBR14",
            f"//LOAD     DD DSN={q}.LOAD,DISP=(NEW,CATLG,DELETE),", "//            UNIT=SYSDA,SPACE=(TRK,(15,15)),DSNTYPE=LIBRARY,",
            "//            DCB=(RECFM=U,BLKSIZE=32760)",
            "//* IF THE PROCEDURE IS NOT FOUND, ASK FOR ITS LIBRARY AND ADD A JCLLIB",
            "//BUILD    EXEC IGYWCL,COND=(4,LT)", f"//COBOL.SYSLIB DD DSN={q}.CPY,DISP=SHR", "//COBOL.SYSIN DD DATA,DLM=@@",
            *_source(SOURCE), "@@", f"//LKED.SYSLMOD DD DSN={q}.LOAD(CBACT04C),DISP=SHR", "//"]
    return "\n".join(out) + "\n"


def _source(path: Path) -> list[str]:
    """COBOL source without columns 73-80, which hold no code."""
    return [line[:72].rstrip() for line in path.read_text(encoding="ascii").splitlines()]


def test_jcl(tid: str, opt: argparse.Namespace) -> str:
    """One test: load the four files, run the program, copy the changed accounts out."""
    q = f"{opt.hlq}.{tid}"
    vol = [f"         VOLUMES({opt.volume}) -"] if opt.volume else []
    out = [*_card("LG" + tid, opt), "//CLEAN    EXEC PGM=IDCAMS", "//SYSPRINT DD SYSOUT=*", "//SYSIN    DD *"]
    out += [f"  DELETE {q}.{k}.KSDS CLUSTER" for k in INPUT_KEYS]
    out += [f"  DELETE {q}.{k}.OUT NONVSAM" for k in OUTPUTS] + ["  SET MAXCC = 0", "/*"]
    out += ["//LOAD     EXEC PGM=IDCAMS", "//SYSPRINT DD SYSOUT=*"]
    out += [f"//{k:<8} DD DSN={q}.{k}.IN,DISP=SHR" for k in INPUT_KEYS] + ["//SYSIN    DD *"]
    for k in INPUT_KEYS:
        n, (at, size) = FILES[k][1], KEYS[k]
        out += [f"  DEFINE CLUSTER (NAME({q}.{k}.KSDS) -", "         TRACKS(5 5) -", *vol, f"         KEYS({size} {at}) -",
                f"         RECORDSIZE({n} {n}) -", "         SHAREOPTIONS(2 3) -", "         INDEXED)",
                f"  REPRO INFILE({k}) -", f"        OUTDATASET({q}.{k}.KSDS)"]
    x, (at, size) = f"{q}.XREFFILE", ALTERNATE
    out += [f"  DEFINE ALTERNATEINDEX (NAME({x}.AIX) -", f"         RELATE({x}.KSDS) -", f"         KEYS({size} {at}) -",
            "         NONUNIQUEKEY -", "         UPGRADE -", "         RECORDSIZE(50 50) -", *vol, "         TRACKS(5 5))",
            f"  DEFINE PATH (NAME({x}.PATH) -", f"         PATHENTRY({x}.AIX))",
            f"  BLDINDEX INDATASET({x}.KSDS) -", f"           OUTDATASET({x}.AIX)", "/*",
            f"//RUN      EXEC PGM=CBACT04C,PARM='{PARM_DATE}',COND=(4,LT)", f"//STEPLIB  DD DSN={opt.hlq}.LOAD,DISP=SHR",
            "//SYSPRINT DD SYSOUT=*", "//SYSOUT   DD SYSOUT=*"]
    out += [f"//{k:<8} DD DSN={q}.{k}.KSDS,DISP=SHR" for k in INPUT_KEYS]
    out += ["//* THE ALTERNATE KEY: SEVEN CHARACTERS OF THE DD NAME AND A 1", f"//XREFFIL1 DD DSN={x}.PATH,DISP=SHR"]
    for k, step in (("TRANSACT", ""), ("ACCTFILE", "//UNLOAD   EXEC PGM=IDCAMS,COND=(4,LT)")):
        out += [step, "//SYSPRINT DD SYSOUT=*"] if step else []
        out += [f"//{'TRANSACT' if not step else 'OUT':<8} DD DSN={q}.{k}.OUT,",
                "//            DISP=(NEW,CATLG,DELETE),UNIT=SYSDA,", f"//            SPACE=(TRK,(5,5),RLSE),DCB=(RECFM=FB,LRECL={FILES[k][1]},BLKSIZE=0)"]
    out += ["//SYSIN    DD *", f"  REPRO INDATASET({q}.ACCTFILE.KSDS) -", "        OUTFILE(OUT)", "/*", "//"]
    return "\n".join(out) + "\n"


def make(root: Path, opt: argparse.Namespace) -> dict:
    """Write zos/: EBCDIC data, one job per test, the compile job and a README."""
    if not HLQ.fullmatch(opt.hlq) or len(opt.hlq) > 21:
        raise SystemExit(f"{opt.hlq} is not a data set prefix of at most 21 characters, such as IBMUSER.LG")
    cases, skipped, tests = load(root), {}, []
    folder = root / "zos"
    for sub in ("data", "jcl", "results"):
        (folder / sub).mkdir(parents=True, exist_ok=True)
        for old in (folder / sub).glob("*"):  # from an earlier make: a stale result must never count
            old.unlink()
    for c in cases:
        if why := left_out(c):
            skipped[c["test_id"]] = why
            continue
        if not re.fullmatch(r"[A-Z][A-Z0-9]{0,5}", c["test_id"]):
            skipped[c["test_id"]] = "has a name that is no z/OS job name"
            continue
        for k in INPUT_KEYS:
            (folder / "data" / f"{c['test_id']}.{k}.bin").write_bytes(b"".join(records(k, c["files"][k])))
        (folder / "jcl" / f"{c['test_id']}.jcl").write_text(test_jcl(c["test_id"], opt), encoding="ascii", newline="\n")
        tests.append(c["test_id"])
    (folder / "jcl" / "COMPILE.jcl").write_text(compile_jcl(opt), encoding="ascii", newline="\n")
    info = {"hlq": opt.hlq, "tests": tests, "left_out": skipped}
    (folder / "kit.json").write_text(json.dumps(info, indent=1))
    lines = "".join(f"- {t} {why}\n" for t, why in skipped.items())
    (folder / "README.md").write_text(README.format(
        n=len(tests), total=len(cases), hlq=opt.hlq, note=NOTE,
        left_out=f"\n## Tests that do not run there\n\n{lines}" if lines else ""), encoding="utf-8")
    return info


def connect(opt: argparse.Namespace) -> ftplib.FTP:
    ftp = ftplib.FTP(opt.host, timeout=60) if opt.plain else ftplib.FTP_TLS(opt.host, timeout=60)
    ftp.login(opt.user, getpass.getpass(f"Password of {opt.user} on {opt.host}: "))
    if not opt.plain:
        ftp.prot_p()
    return ftp


def submit(ftp: ftplib.FTP, jcl: Path) -> str:
    ftp.sendcmd("SITE FILETYPE=JES")
    with jcl.open("rb") as f:
        answer = ftp.storlines(f"STOR {jcl.stem}", f)
    ftp.sendcmd("SITE FILETYPE=SEQ")
    job = re.search(r"\b(JOB\d+|J\d{7})\b", answer)
    return job[1] if job else answer


def send(ftp: ftplib.FTP, root: Path, info: dict) -> str:
    """Upload the data of every test as fixed-length records, then submit the compile job."""
    for t in info["tests"]:
        for k in INPUT_KEYS:
            ftp.sendcmd(f"SITE FILETYPE=SEQ RECFM=FB LRECL={FILES[k][1]} BLKSIZE=0 TRACKS PRIMARY=5 SECONDARY=5")
            with (root / "zos" / "data" / f"{t}.{k}.bin").open("rb") as f:
                ftp.storbinary(f"STOR '{info['hlq']}.{t}.{k}.IN'", f)
    return submit(ftp, root / "zos" / "jcl" / "COMPILE.jcl")


def fetch(ftp: ftplib.FTP, root: Path, info: dict) -> list[str]:
    """Download both outputs of every test. Returns those that are not there."""
    absent = []
    for t in info["tests"]:
        for k in OUTPUTS:
            data: list[bytes] = []
            at = root / "zos" / "results" / f"{t}.{k}.bin"
            at.unlink(missing_ok=True)
            try:
                ftp.retrbinary(f"RETR '{info['hlq']}.{t}.{k}.OUT'", data.append)
            except ftplib.error_perm:
                absent.append(f"{t} {k}")
                continue
            at.write_bytes(b"".join(data))
    return absent


def result(path: Path, key: str) -> tuple[list[str], int]:
    """The records of a downloaded output as text, and in how many the unused end of TRAN-DESC held zero bytes."""
    raw, n = path.read_bytes(), FILES[key][1]
    if len(raw) % n:
        raise ValueError(f"{path.name} is {len(raw)} bytes, not a multiple of {n}: download it as binary")
    recs = [raw[i:i + n].decode(EBCDIC) for i in range(0, len(raw), n)]
    if recs and not recs[0][:11].isdigit():
        raise ValueError(f"{path.name} is not EBCDIC: download it as binary")
    if key != "TRANSACT":
        return recs, 0
    fixed = [r[:32] + (d := r[32:132].rstrip("\0 ")) + " " * (100 - len(d)) + r[132:] for r in recs]
    return fixed, sum(a != b for a, b in zip(recs, fixed))


def report(root: Path, info: dict) -> int:
    """Print what matched. 0: every prepared test ran and matches, 1: a difference or no result, 2: a test was changed."""
    if bad := changed(root, json.loads((root / "manifest.json").read_text())):
        print(f"{len(bad)} files are not what they were when this pack was made:", *bad[:20], sep="\n  ")
        return 2
    golden = {c["test_id"]: c for c in load(root)}
    good = ran = zeros = 0
    for t in info["tests"]:
        paths = {k: root / "zos" / "results" / f"{t}.{k}.bin" for k in OUTPUTS}
        if absent := [k for k, p in paths.items() if not p.exists()]:
            print(f"NO RESULT {t}: {', '.join(absent)} not downloaded. Look at job LG{t}.")
            continue
        ran += 1
        try:
            got = {k: result(p, k) for k, p in paths.items()}
        except ValueError as e:
            print(f"UNREADABLE {t}: {e}")
            continue
        zeros += got["TRANSACT"][1]
        if diffs := compare(t, golden[t]["golden"], {k: v[0] for k, v in got.items()}):
            print(f"DIFFERS {t}  {golden[t]['aim']}")
            for d in diffs[:8]:
                print(f"    {d['file']} record {d['record']} {d['field']}: GnuCOBOL {d['expected']!r}, z/OS {d['actual']!r}")
            if len(diffs) > 8:
                print(f"    and {len(diffs) - 8} more")
        else:
            good += 1
    if zeros:
        print(f"In {zeros} transactions the unused end of TRAN-DESC held zero bytes; they were read as spaces.")
    print(f"z/OS and GnuCOBOL agree on {good} of {ran} tests that ran; {len(info['tests']) - ran} have no result, "
          f"{len(info['left_out'])} were not prepared for z/OS. {NOTE}")
    return 0 if info["tests"] and good == len(info["tests"]) else 1


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    a = argparse.ArgumentParser(description="Run the tests of this pack on a real z/OS.")
    do = a.add_subparsers(dest="do", required=True)
    m = do.add_parser("make", help="write the jobs and the EBCDIC data into zos/")
    m.add_argument("--hlq", required=True, type=str.upper, help="prefix of your data sets, e.g. IBMUSER.LG")
    m.add_argument("--volume", type=str.upper, help="disk for the VSAM files, if your site needs one named")
    m.add_argument("--account", help="accounting information for the job card")
    m.add_argument("--job-class", default="A", type=str.upper)
    for name, text in (("send", "upload the data, submit the compile job"), ("run", "submit one job per test"), ("fetch", "download the results")):
        p = do.add_parser(name, help=text)
        p.add_argument("--host", required=True)
        p.add_argument("--user", required=True)
        p.add_argument("--plain", action="store_true", help="no encryption: the password travels readable")
    do.add_parser("compare", help="compare the results with what GnuCOBOL wrote")
    opt = a.parse_args(argv)
    if not (root / "tests").is_dir() or not (root / "manifest.json").exists():
        raise SystemExit("Run this in an unpacked CBACT04C test pack.")
    if opt.do == "make":
        info = make(root, opt)
        print(f"{len(info['tests'])} tests prepared in zos/, {len(info['left_out'])} left out. Next: zos/README.md")
        return 0
    if not (root / "zos" / "kit.json").exists():
        raise SystemExit("First: python zos.py make --hlq YOUR.PREFIX")
    info = json.loads((root / "zos" / "kit.json").read_text())
    if opt.do == "compare":
        return report(root, info)
    with connect(opt) as ftp:
        if opt.do == "send":
            print(f"Data uploaded. Compile job: {send(ftp, root, info)}. When it ended with 0000 or 0004: python zos.py run")
        elif opt.do == "run":
            for t in info["tests"]:
                print(f"{t}: {submit(ftp, root / 'zos' / 'jcl' / f'{t}.jcl')}")
        else:
            absent = fetch(ftp, root, info)
            print("Results in zos/results." + (f" Not there: {', '.join(absent)}" if absent else ""), "Next: python zos.py compare")
    return 0
