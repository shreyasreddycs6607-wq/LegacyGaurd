"""The mainframe kit (runner/zos.py). No z/OS here: a dictionary answers as its FTP server."""
import ftplib
import io
import json
import re
import shutil
import subprocess
import sys
import zipfile

import pytest

from runner import zos
from runner.pack import make as make_pack
from runner.paths import FILES, INPUT_KEYS, IO_FAULT, MISSING, sample_records
from runner.zos import EBCDIC, left_out, main, records, result
from tests.helpers import starter_tcat
from tests.test_pack import _cases, _unpack

needs_cobol = pytest.mark.skipif(shutil.which("cobc") is None, reason="needs GnuCOBOL")


@pytest.fixture
def pack(tmp_path):
    cases = _cases("CBACT04C", [{"TCATBALF": starter_tcat()}, {}, {"ACCTFILE": MISSING}, {IO_FAULT: "ACCTFILE REWRITE 30"}])
    return _unpack(make_pack("CBACT04C", cases, {"T001": "Interest is cut off"}), tmp_path)


def _as_zos(root, change=lambda key, text: text):
    """What a z/OS that agrees with GnuCOBOL would send back."""
    for t in ("T001", "T002"):
        for k in ("TRANSACT", "ACCTFILE"):
            f = root / "tests" / t / "expected" / f"{k}.txt"
            recs = f.read_text(encoding="latin-1").split("\n")[:-1] if f.exists() else []
            data = b"".join(change(k, r.ljust(FILES[k][1])).encode(EBCDIC) for r in recs)
            (root / "zos" / "results" / f"{t}.{k}.bin").write_bytes(data)


def test_signs_and_digits_become_the_bytes_ibm_uses():
    rec = records("TCATBALF", ["00000000001010001" + "0000010004}" + "0" * 22])[0]
    assert rec[:3] == b"\xf0\xf0\xf0" and rec[27] == 0xD0 and len(rec) == 50
    assert "{A}J".encode(EBCDIC) == b"\xc0\xc1\xd0\xd1"


def test_records_are_in_ebcdic_key_order_and_a_second_key_is_dropped():
    # in EBCDIC letters come before digits, in ASCII after them
    got = records("DISCGRP", ["1000000000010001", "ZEROAPR   010001", "1000000000010001 again"])
    assert [r.decode(EBCDIC)[:10] for r in got] == ["ZEROAPR   ", "1000000000"]
    assert "again" not in got[1].decode(EBCDIC)
    a, b = sample_records("XREFFILE")[:2]
    assert len(records("XREFFILE", [a, b[:25] + a[25:]])) == 1  # another card of the same account


def test_tests_that_cannot_run_there_say_why():
    ok = {"files": {k: ["x"] for k in INPUT_KEYS}, "golden": {"rc": 0}}
    assert left_out(ok) is None
    assert "file missing" in left_out(ok | {"files": ok["files"] | {"DISCGRP": MISSING}})
    assert "operation fail" in left_out(ok | {"files": ok["files"] | {IO_FAULT: "ACCTFILE REWRITE 30"}})
    assert "empty" in left_out(ok | {"files": ok["files"] | {"TCATBALF": []}})
    assert "abend" in left_out(ok | {"golden": {"rc": 16}})


@needs_cobol
def test_make_writes_jobs_that_fit_the_card_and_name_every_file(pack):
    assert main(["make", "--hlq", "ibmuser.guard12.legac", "--volume", "vol001", "--account", "ACCT,1"], root=pack) == 0
    info = json.loads((pack / "zos" / "kit.json").read_text())
    assert info["tests"] == ["T001", "T002"] and set(info["left_out"]) == {"T003", "T004"}
    for f in (pack / "zos" / "jcl").glob("*.jcl"):
        lines = f.read_text().split("\n")
        assert max(map(len, lines)) <= 72, f.name
        assert all(len(n) <= 44 for n in re.findall(r"IBMUSER[A-Z0-9.]+", f.read_text()))
        assert all(len(x) <= 71 for x in lines if x.startswith("//"))
    job = (pack / "zos" / "jcl" / "T001.jcl").read_text()
    assert job.startswith("//LGT001   JOB (ACCT,1),'LEGACYGUARD',")
    for name in (*FILES, "XREFFIL1", "STEPLIB"):
        assert re.search(rf"^//{name:<8} DD ", job, re.M), name
    assert "KEYS(11 25)" in job and "PARM='2022071800'" in job and job.count("VOLUMES(VOL001)") == 5
    # every IDCAMS line that goes on ends in " -", and the last one of a command does not
    assert not re.search(r"-\n(/\*|  [A-Z])", job)
    text = (pack / "zos" / "jcl" / "COMPILE.jcl").read_text()
    source = (pack / "samples" / "CBACT04C.cbl").read_text().splitlines()
    assert "\n".join(x[:72].rstrip() for x in source) in text and text.count("./ ADD NAME=") == 5
    assert (pack / "zos" / "data" / "T001.ACCTFILE.bin").stat().st_size == 50 * 300


@needs_cobol
def test_compare_agrees_notices_a_cent_and_a_missing_result(pack, capsys):
    main(["make", "--hlq", "IBMUSER"], root=pack)
    assert main(["compare"], root=pack) == 1 and "NO RESULT T001" in capsys.readouterr().out
    _as_zos(pack)
    assert main(["compare"], root=pack) == 0
    out = capsys.readouterr().out
    assert "agree on 2 of 2 tests that ran; 0 have no result, 2 were not prepared" in out and "Evidence within the tested inputs" in out
    # z/OS may leave zero bytes behind TRAN-DESC: read as spaces, and said
    _as_zos(pack, lambda k, r: r[:56] + "\0" * 76 + r[132:] if k == "TRANSACT" else r)
    assert main(["compare"], root=pack) == 0 and "held zero bytes" in capsys.readouterr().out
    _as_zos(pack, lambda k, r: r.replace("0000000125{", "0000000125A") if k == "TRANSACT" else r)
    assert main(["compare"], root=pack) == 1
    assert "TRAN-AMT: GnuCOBOL '12.50', z/OS '12.51'" in capsys.readouterr().out
    main(["make", "--hlq", "IBMUSER"], root=pack)  # results of before are gone
    assert main(["compare"], root=pack) == 1 and "NO RESULT T001" in capsys.readouterr().out
    amount = pack / "tests" / "T001" / "expected" / "TRANSACT.txt"
    amount.write_text(amount.read_text().replace("125{", "125A"))
    assert main(["compare"], root=pack) == 2


def test_a_text_download_is_refused(tmp_path):
    f = tmp_path / "T001.ACCTFILE.bin"
    f.write_bytes(b"0" * 300)  # ASCII
    with pytest.raises(ValueError, match="not EBCDIC"):
        result(f, "ACCTFILE")
    f.write_bytes(b"\xf0" * 299)
    with pytest.raises(ValueError, match="multiple of 300"):
        result(f, "ACCTFILE")


class FakeFTP:
    """Keeps what is stored; the JES reply is the one z/OS gives."""

    def __init__(self):
        self.sets, self.jobs, self.site, self.jes = {}, [], [], False

    __enter__ = lambda self: self  # noqa: E731
    __exit__ = lambda self, *a: None  # noqa: E731

    def sendcmd(self, cmd):
        self.site.append(cmd)
        self.jes = "FILETYPE=JES" in cmd

    def storbinary(self, cmd, f):
        assert not self.jes
        self.sets[cmd.split("'")[1]] = (self.site[-1], f.read())

    def storlines(self, cmd, f):
        assert self.jes
        self.jobs.append(f.read().decode())
        return f"250-It is known to JES as JOB{len(self.jobs):05}\n250 Transfer completed successfully."

    def retrbinary(self, cmd, take):
        name = cmd.split("'")[1]
        if name not in self.sets:
            raise ftplib.error_perm("550 Data set not found")
        take(self.sets[name][1])


@needs_cobol
def test_send_run_and_fetch(pack, monkeypatch, capsys):
    main(["make", "--hlq", "IBMUSER"], root=pack)
    ftp = FakeFTP()
    monkeypatch.setattr(zos, "connect", lambda opt: ftp)
    to = ["--host", "h", "--user", "u"]
    assert main(["send", *to], root=pack) == 0
    assert len(ftp.sets) == 8 and "LRECL=300" in ftp.sets["IBMUSER.T001.ACCTFILE.IN"][0] and "JOB00001" in capsys.readouterr().out
    main(["run", *to], root=pack)
    assert [j[2:9].strip() for j in ftp.jobs] == ["LGCOMP", "LGT001", "LGT002"]
    ftp.sets["IBMUSER.T001.TRANSACT.OUT"] = ("", b"\xf0" * 350)
    main(["fetch", *to], root=pack)
    assert "Not there: T001 ACCTFILE, T002 TRANSACT" in capsys.readouterr().out
    assert (pack / "zos" / "results" / "T001.TRANSACT.bin").stat().st_size == 350


def test_the_connection_is_encrypted_unless_told_otherwise(monkeypatch):
    calls = []

    class Conn:
        def __init__(self, host, timeout):
            calls.append(type(self).__name__)

        def login(self, *a):
            calls.append("login")

        def prot_p(self):
            calls.append("private data")
    monkeypatch.setattr(zos.ftplib, "FTP_TLS", type("TLS", (Conn,), {}))
    monkeypatch.setattr(zos.ftplib, "FTP", type("Plain", (Conn,), {}))
    monkeypatch.setattr(zos.getpass, "getpass", lambda *_: "secret")
    opt = zos.argparse.Namespace(host="h", user="u", plain=False)
    zos.connect(opt)
    opt.plain = True
    zos.connect(opt)
    assert calls == ["TLS", "login", "private data", "Plain", "login"]


@needs_cobol
def test_only_the_cbact04c_pack_has_the_kit_and_it_starts_there(pack, tmp_path):
    p = subprocess.run([sys.executable, "zos.py", "make", "--hlq", "IBMUSER.LG"], cwd=pack, capture_output=True, text=True, timeout=60)
    assert p.returncode == 0 and "2 tests prepared" in p.stdout, p.stderr
    other = make_pack("CBACT03C", _cases("CBACT03C", [{}]), {})
    assert not [n for n in zipfile.ZipFile(io.BytesIO(other)).namelist() if n.endswith("/zos.py") and "runner" not in n]


def test_a_prefix_that_cannot_be_a_data_set_is_refused(tmp_path):
    for bad in ("1ABC", "TOOLONGNAME", "A..B", "ABCDEFGH.ABCDEFGH.ABCDEFGH"):
        with pytest.raises(SystemExit, match="data set prefix"):
            zos.make(tmp_path, zos.argparse.Namespace(hlq=bad))
