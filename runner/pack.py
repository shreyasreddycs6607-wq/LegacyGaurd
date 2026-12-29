"""The accepted tests of one program as a zip that runs without the app: `python verify.py` in the unpacked folder.
It checks that no test was changed, runs the original on GnuCOBOL again and compares; or it runs a translation, in
Python or as a command in any language, against the stored outputs."""
import argparse
import hashlib
import importlib
import io
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from runner import programs
from runner.parity import NOTE, compare, crash, full_inputs, translations_for
from runner.paths import IO_FAULT, MISSING, ROOT
from runner.run import run_test

FOLDERS = ("runner", "samples", "translations")
SECRET = re.compile(r"(^|/)(\.env.*|__pycache__|.*\.pyc|.*\.db)(/|$)")

README = """# Test pack for {mid}

{n} tests of the COBOL program {mid}. Each one was accepted by a person in LegacyGuard. The expected outputs are what the
original program wrote on {cobc}. Nobody typed them in and no AI model wrote them.

{note}

    python verify.py                                    run the original again and compare (needs GnuCOBOL 3 and gcc)
    python verify.py --translation {tr}    check a Python translation (needs only Python 3.12)
    python verify.py --command "java -jar new.jar"      check a program in any language
    add --junit results.xml for a build server

It ends with 0 when every test matches, 1 when one differs, 2 when a test was changed since the pack was made.
`.github/workflows/legacyguard.yml` runs it on every push once this folder is the root of a repository.

## How a new program is called with --command

It is started once per test, in this folder. `LG_IN` names a folder with one text file per input file, one record per
line in the original fixed-width layout. A file that is not there was not there for the original either. Records that hold
a line break (packed numbers can) come as a `.json` list instead. It writes its output files the same way into the folder `LG_OUT`, with the
names found in `tests/<test>/expected`. What it prints and its return code are compared too where the test has them.

## What is in here

- `tests/<test>/in` and `tests/<test>/expected`: the records; `test.json`: the aim of the test and the return code
- `manifest.json`: SHA-256 of every test file and of the COBOL
- `runner/`, `samples/`, `translations/`: what `verify.py` needs. The CardDemo programs are Apache-2.0, see `samples/`.
"""

ZOS = """
## On a real mainframe

    python zos.py make --hlq IBMUSER.LG

writes the jobs (JCL) and the EBCDIC test data for z/OS into `zos/`, with the next steps in `zos/README.md`.
"""

WORKFLOW = """name: {mid} against the original
on: [push, pull_request]
jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: {{python-version: "3.12"}}
      - run: sudo apt-get update && sudo apt-get install -y --no-install-recommends gnucobol3 gcc libc6-dev
      - run: python verify.py --junit original.xml
{tr}"""


def _put(records: list[str]) -> tuple[str, str]:
    """File ending and text. Records holding a line break (packed numbers can) cannot be one per line."""
    if any(re.search(r"[\r\n\x0b\x0c\x1c-\x1e\x85]", r) for r in records):
        return ".json", json.dumps(records)
    return ".txt", "".join(r + "\n" for r in records)


def _get(folder: Path, key: str) -> list[str]:
    if (folder / f"{key}.json").exists():
        return json.loads((folder / f"{key}.json").read_text())
    f = folder / f"{key}.txt"
    return f.read_bytes().decode("latin-1").replace("\r\n", "\n").split("\n")[:-1] if f.exists() else []


def make(mid: str, cases: list[dict], aims: dict[str, str]) -> bytes:
    """The zip. cases as for parity.check; aims: test id -> what it was written for."""
    files: dict[str, bytes] = {}
    for c in cases:
        at = f"tests/{c['test_id']}"
        given = full_inputs(mid, c["files"])
        for key, recs in given.items():
            if isinstance(recs, list):
                end, text = _put(recs)
                files[f"{at}/in/{key}{end}"] = text.encode("latin-1", "replace")
        for key, recs in c["golden"].items():
            if isinstance(recs, list):
                end, text = _put(recs)
                files[f"{at}/expected/{key}{end}"] = text.encode("latin-1", "replace")
        info = {"aim": aims.get(c["test_id"], ""), "return_code": c["golden"].get("rc", 0),
                "missing_files": [k for k, v in given.items() if v == MISSING], "io_fault": given.get(IO_FAULT),
                "stdout": c["golden"].get("stdout")}
        files[f"{at}/test.json"] = json.dumps(info, indent=1).encode()
    source, uploaded = programs.source_path(mid), mid in programs.UPLOADED
    if uploaded:
        files[f"program/{mid}.cbl"] = source.read_bytes()
        files.update({f"program/cpy/{p.name}": p.read_bytes() for p in programs.UPLOADED[mid][1].glob("*") if p.is_file()})
    for folder in FOLDERS:
        for p in sorted((ROOT / folder).rglob("*")):
            name = p.relative_to(ROOT).as_posix()
            if name.startswith("translations/uploaded/") and name != f"translations/uploaded/{mid.lower()}.py":
                continue  # another upload's code stays on the server
            if p.is_file() and not SECRET.search(name):
                files[name] = p.read_bytes()
    guarded = {n: hashlib.sha256(b).hexdigest() for n, b in sorted(files.items()) if n.startswith(("tests/", "program/", "samples/"))}
    cobc = subprocess.run(["cobc", "--version"], capture_output=True, text=True).stdout.split("\n")[0]
    tr = translations_for(mid).get("correct")
    files["manifest.json"] = json.dumps({"program": mid, "uploaded": uploaded, "compiler": cobc, "note": NOTE, "sha256": guarded}, indent=1).encode()
    files["README.md"] = README.format(mid=mid, n=len(cases), cobc=cobc, note=NOTE, tr=tr or "translations.yours").encode()
    files[".gitattributes"] = b"* -text\n"  # git must not change the line ends: the hashes would no longer match
    files["verify.py"] = b"import sys\n\nfrom runner.pack import main\n\nsys.exit(main())\n"
    if mid == "CBACT04C":  # the one program with jobs for a real mainframe (runner/zos.py)
        files["zos.py"] = b"import sys\n\nfrom runner.zos import main\n\nsys.exit(main())\n"
        files["README.md"] += ZOS.encode()
    files[".github/workflows/legacyguard.yml"] = WORKFLOW.format(
        mid=mid, tr=f"      - run: python verify.py --translation {tr} --junit translation.xml\n" if tr else "").encode()
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name in sorted(files):  # a fixed date, so the same tests give the same bytes
            z.writestr(zipfile.ZipInfo(f"legacyguard-{mid}/{name}", (2022, 7, 18, 0, 0, 0)), files[name], zipfile.ZIP_DEFLATED)
    return out.getvalue()


def load(root: Path) -> list[dict]:
    """The tests of an unpacked pack, as cases for parity.check."""
    cases = []
    for d in sorted((root / "tests").iterdir()):
        info = json.loads((d / "test.json").read_text())
        files: dict = {p.stem: _get(d / "in", p.stem) for p in sorted((d / "in").glob("*"))} if (d / "in").exists() else {}
        files |= {k: MISSING for k in info["missing_files"]} | ({IO_FAULT: info["io_fault"]} if info["io_fault"] else {})
        golden = {p.stem: _get(d / "expected", p.stem) for p in sorted((d / "expected").glob("*"))} if (d / "expected").exists() else {}
        golden |= {"rc": info["return_code"]} | ({"stdout": info["stdout"]} if info["stdout"] is not None else {})
        cases.append({"test_id": d.name, "files": files, "golden": golden, "aim": info["aim"], "folder": d})
    return cases


def changed(root: Path, manifest: dict) -> list[str]:
    """Files that are not what they were when the pack was made, and test files that were added."""
    now = {p.relative_to(root).as_posix() for p in (root / "tests").rglob("*") if p.is_file()}
    bad = [n for n, h in manifest["sha256"].items()
           if not (root / n).is_file() or hashlib.sha256((root / n).read_bytes()).hexdigest() != h]
    return sorted({*bad, *(now - set(manifest["sha256"]))})


def by_command(command: str, case: dict, timeout: float = 60) -> dict:
    """One run of a program in any language on the files of a test."""
    with tempfile.TemporaryDirectory(prefix="lg-new-") as tmp:
        out = Path(tmp) / "out"
        out.mkdir()
        p = subprocess.run(shlex.split(command), cwd=ROOT, capture_output=True, encoding="latin-1", timeout=timeout,
                           env={**os.environ, "LG_IN": str(case["folder"] / "in"), "LG_OUT": str(out)})
        got: dict = {"rc": p.returncode, "stdout": p.stdout}
        for key, recs in case["golden"].items():
            if isinstance(recs, list):
                wide = max(map(len, recs), default=0)
                got[key] = [r.ljust(wide) for r in _get(out, key)]
        return got


def _one(mid: str, case: dict, run) -> list[dict]:
    try:
        got = run(case)
    except Exception as e:  # noqa: BLE001 - a crash is a difference like any other
        return [crash(case["test_id"], e)]
    diffs = compare(case["test_id"], case["golden"], got, module=mid)
    if got.get("rc", 0) != case["golden"]["rc"]:
        diffs.append({"test_id": case["test_id"], "file": "-", "record": None, "field": "return code",
                      "expected": str(case["golden"]["rc"]), "actual": str(got.get("rc", 0))})
    return diffs


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    a = argparse.ArgumentParser(description="Run the tests of this pack.")
    a.add_argument("--translation", metavar="MODULE", help="a Python module with run(files), e.g. translations.cbact04c")
    a.add_argument("--command", help="a program in any language, see README.md")
    a.add_argument("--junit", metavar="FILE", help="write the results as JUnit XML")
    args = a.parse_args(argv)
    manifest = json.loads((root / "manifest.json").read_text())
    mid = manifest["program"]
    if bad := changed(root, manifest):
        print(f"{len(bad)} files are not what they were when this pack was made:", *bad[:20], sep="\n  ")
        return 2
    if manifest["uploaded"]:
        programs.add_upload(mid, root / "program" / f"{mid}.cbl", root / "program" / "cpy")
    cases, original = load(root), not (args.translation or args.command)
    if original:
        what = f"{mid} on GnuCOBOL"

        def run(c):
            r = run_test(c["files"], module=mid)
            return {**r, "stdout": r.get("sysout", r.get("stdout", ""))}
    elif args.command:
        what, run = args.command, lambda c: by_command(args.command, c)
    else:
        sys.path.insert(0, str(root))
        what, module = args.translation, importlib.import_module(args.translation)

        def run(c):
            return module.run(c["files"])
    suite, failed, skipped = ET.Element("testsuite", name=what), 0, 0
    for c in cases:
        el = ET.SubElement(suite, "testcase", classname=mid, name=c["test_id"])
        if not original and c["files"].get(IO_FAULT):  # it makes a file operation of the original fail
            ET.SubElement(el, "skipped", message="only the original has this file operation")
            skipped += 1
            continue
        if diffs := _one(mid, c, run):
            failed += 1
            lines = [f"{d['file']} record {d['record']} {d['field']}: expected {d['expected']!r}, got {d['actual']!r}" for d in diffs]
            ET.SubElement(el, "failure", message=re.sub(r"[^\x20-\x7e]", "?", lines[0])).text = re.sub(r"[^\x20-\x7e\n]", "?", "\n".join(lines[:50]))
            print(f"DIFFERS {c['test_id']}  {c['aim']}", *lines[:5], *([f"and {len(lines) - 5} more"] if len(lines) > 5 else []), sep="\n    ")
    suite.set("tests", str(len(cases)))
    suite.set("failures", str(failed))
    suite.set("skipped", str(skipped))
    if args.junit:
        ET.ElementTree(suite).write(args.junit, encoding="utf-8", xml_declaration=True)
    ran = len(cases) - skipped
    print(f"{what}: {ran - failed} of {ran} tests match" + (f", {skipped} about file errors left out" if skipped else "") + f". {NOTE}")
    return 1 if failed else 0
