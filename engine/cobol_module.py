"""Old COBOL that is uploaded to be converted: say which program it is, and run it as the original on GnuCOBOL.

A CardDemo program, changed or not, and any other batch program with files, runs as it does everywhere else in the app:
its files as records, loaded and read back by runner/genrun.py. The new program, in whatever language, gets the same
records as text files, one record per line, and leaves its own as text files. A program that only reads what is typed
and prints needs none of that; engine/translate.py runs it as it is.
"""
import difflib
import json
import random
import re
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from engine import modules
from engine.fresh import few_changes, random_files
from engine.generate import encode_inputs
from engine.layout_inputs import layout_tests, limit_tests
from engine.loop import raw_outputs
from runner import genrun, programs
from runner.anylang import LANGS, difference, is_free_cobol
from runner.build import CompileError, build as build_interest
from runner.cobol_mutate import workers
from runner.codec import decode, fmt
from runner.parity import MASKED, _layout, full_inputs
from runner.paths import INPUT_KEYS, MISSING
from runner.run import run_test

# The batch job that runs each program, from the JCL in the CardDemo repository (app/jcl).
JOBS = {"CBACT01C": "READACCT", "CBACT02C": "READCARD", "CBACT03C": "READXREF", "CBACT04C": "INTCALC", "CBCUS01C": "READCUST",
        "CBEXPORT": "CBEXPORT", "CBIMPORT": "CBIMPORT", "CBSTM03A": "CREASTMT", "CBTRN02C": "POSTTRAN", "CBTRN03C": "TRANREPT",
        "COBSWAIT": "WAITSTEP"}
SAMPLE_LINES = 25   # records of a transaction file in a test; one test has them all


def _norm(text: str) -> list[str]:
    """The lines that matter: no line numbers, no columns 73-80, no comments or empty lines."""
    return [re.sub(r"\s+", " ", l).strip().upper() for l in _plain_code(text).split("\n") if l.strip()]


def _plain_code(text: str) -> str:
    """The statements, line by line, of COBOL in fixed or free format."""
    lines = text.replace("\r", "").split("\n")
    if is_free_cobol(text):
        return "\n".join(l.split("*>")[0] for l in lines)
    return "\n".join(l[7:72] for l in lines if len(l) > 6 and l[6] not in "*/")


def _language(name: str, text: str) -> str | None:
    if re.search(r"\b(IDENTIFICATION|ID)\s+DIVISION\b", text, re.I) and re.search(r"\bPROGRAM-ID\b", text, re.I):
        return "cobol"
    end = Path(name).suffix.lower()
    return next((k for k, l in LANGS.items() if l.ext == end), "cobol" if end in (".cob", ".cobol") else None)


def _which(text: str) -> tuple[str | None, str | None, int]:
    """(bundled program, same | changed | renamed, lines that differ)."""
    lines, mid = _norm(text), modules.program_id(text)
    if mid not in modules.BUNDLED:  # the same program under another name?
        have = set(lines)
        near = {m: _norm(programs.source_path(m).read_text(encoding="latin-1")) for m in modules.BUNDLED}
        share = {m: len(have & set(l)) / max(len(have | set(l)), 1) for m, l in near.items()}
        mid = max(share, key=share.get)
        if share[mid] < .85:
            return None, None, 0
        how = "renamed"
    else:
        how = "changed"
    theirs = _norm(programs.source_path(mid).read_text(encoding="latin-1"))
    if lines == theirs:
        return mid, "same", 0
    m = difflib.SequenceMatcher(None, theirs, lines, autojunk=False)
    return mid, how, sum(max(b - a, d - c) for op, a, b, c, d in m.get_opcodes() if op != "equal")


def recognise(name: str, text: str, copybooks: dict[str, str] | None = None) -> dict:
    """What an uploaded file is, and how a conversion of it can be checked: "records" (its files, as lines of text),
    "console" (what it reads and prints) or None with the reason."""
    out = {"language": _language(name, text), "module": None, "match": None, "changed_lines": 0, "program_id": None, "kind": None, "job": None,
           "reads": [], "writes": [], "check": None, "reason": "", "contract": None}
    if out["language"] is None:
        return out | {"reason": "The language was not recognised. Choose it below."}
    if out["language"] != "cobol":
        return out | {"check": "console", "kind": "program"}
    out["program_id"] = modules.program_id(text) or None
    code = _plain_code(text)
    mid, how, changed = _which(text)
    out |= {"module": mid, "match": how, "changed_lines": changed, "job": JOBS.get(mid)}
    needs = programs._needs(text)
    if mid is None and not needs:
        out["kind"] = "batch program"
        assigned = {a.upper() for a in re.findall(r"\bASSIGN\s+(?:TO\s+)?['\"]?([\w.-]+)", code, re.I)}
        if not assigned - {"KEYBOARD", "DISPLAY"} and not re.search(r"\bCOPY\b|PROCEDURE\s+DIVISION\s+USING", code, re.I):
            return out | {"kind": "program", "check": "console"}
        m = modules.register_upload(name, text, copybooks or {})
        if m["status"] != "ready":
            return out | {"reason": m["reason"]}
        mid = out["module"] = m["id"]
    online = re.search(r"EXEC\s+CICS", text, re.I)
    if needs:
        out["kind"] = "online program (CICS)" if online else f"batch program ({programs.classify_needs(text)})"
        why = "it works with screens and CICS" if online else f"it works with {programs.classify_needs(text)}"
        return out | {"reason": f"Conversion covers programs that work on files. This one cannot be converted here yet: {why}."
                                + (f" You can test {mid} itself in LegacyGuard." if mid else "")}
    if mid in programs.SUBROUTINE_OF:
        return out | {"kind": "subroutine", "reason": f"{programs.SUBROUTINE_OF[mid]} calls this subroutine. Upload {programs.SUBROUTINE_OF[mid]}: both are converted together."}
    p = programs.spec(mid)
    return out | {"kind": "subroutine" if p.entry == "call" else "batch program", "reads": p.inputs, "writes": p.outputs, "check": "records", "contract": contract(mid)}


# --- records as text files -----------------------------------------------------------------------------------------

def _binary(mid: str, key: str) -> bool:
    return any("COMP" in f.kind for f in _layout(key, mid))


def _outputs(mid: str) -> list[str]:
    return programs.spec(mid).outputs


def _to_text(mid: str, key: str, recs: list[str]) -> str:
    return "".join((r.encode("latin-1").hex().upper() if _binary(mid, key) else r) + "\n" for r in recs)


def _to_records(mid: str, key: str, text: str) -> list[str]:
    lines = text.split("\n")[:-1] if text.endswith("\n") else text.split("\n") if text else []
    return [bytes.fromhex(l).decode("latin-1") for l in lines] if _binary(mid, key) else lines


def _is_plain(recs: list[str]) -> bool:
    return all(" " <= c <= "~" for r in recs for c in r)


def as_test(mid: str, files: dict, why: str) -> dict | None:
    """Records as a test for any language, or None when text files cannot hold them."""
    p, out = programs.spec(mid), {"why": why, "stdin": "", "files": {}}
    for key, recs in full_inputs(mid, files).items():
        if key not in p.inputs or recs == MISSING or recs is None:
            return None
        f = p.file(key)
        recs = [r.ljust(p.reclen(key))[:p.reclen(key)] for r in recs]
        if f and f.key_span:  # what an indexed file is: in order of its key, each key once
            at, n = f.key_span
            first: dict[str, str] = {}
            for r in recs:
                first.setdefault(r[at:at + n], r)
            recs = [first[k] for k in sorted(first)]
        if not _binary(mid, key) and not _is_plain(recs):
            return None
        if key == "SYSIN":
            out["stdin"] = "".join(r + "\n" for r in recs)
        else:
            out["files"][key] = _to_text(mid, key, recs)
    return out


def _numbers(f) -> str:
    size = f"{f.decimals} of its digits are decimals" if f.decimals else "whole number"
    return {"X": "text", "9": f"digits, {size}", "S9": f"digits, {size}, sign in the last character"}.get(
        f.kind, f"{'packed decimal (COMP-3)' if 'COMP3' in f.kind else 'big-endian binary (COMP)'}{', signed' if f.kind.startswith('S') else ''}, {size}")


def contract(mid: str) -> str:
    """How the new program gets its records and gives its own back: for the model, and for a person who brings the code."""
    p = programs.spec(mid)

    def table(key):
        f = p.file(key)
        head = f"{key}: {p.reclen(key)} characters a record" + (", each record as hexadecimal digits, two for a byte" if _binary(mid, key) else "")
        if f and f.key_span:
            head += f", in order of the key (column {f.key_span[0] + 1}, {f.key_span[1]} characters), each key once"
        if f and f.varying:
            head += "; its records differ in length"
        return head + "\n" + "\n".join(f"  {x.offset + 1}-{x.offset + x.length} {x.name}: {_numbers(x)}" for x in _layout(key, mid) if not x.name.startswith("FILLER"))
    keyed = [k for k in _outputs(mid) if (f := p.file(k)) and f.key_span]
    ins, outs = [k for k in p.inputs if k != "SYSIN"], _outputs(mid)
    return f"""The program starts in a folder that holds its files as text, one record per line, spaces at the end included.
It reads: {', '.join(ins) or 'no files'}{'; and SYSIN on standard input' if 'SYSIN' in p.inputs else ''}.
It writes: {', '.join('OUT.' + k for k in outs) or 'no files'}. Write every one of them, also when it holds no records.
{'A file that is changed in place is written whole, all its records. ' if set(ins) & set(outs) else ''}{'Sort these by their key before writing, whatever order the records were added in: ' + ', '.join('OUT.' + k for k in keyed) + '. ' if keyed else ''}{'' if mid == 'CBACT04C' else 'What the original DISPLAYs is printed on standard output, and compared. '}{'What it prints is not compared. ' if mid == 'CBACT04C' else ''}The exit code is compared.
DISPLAY of a signed numeric field prints its digits without a point, then + or -, for example 00000001940{{ as 000000019400+. DISPLAY of a whole record prints it as it is.
A number with its sign in the last character ends in {{ABCDEFGHI for +0 to +9 and in }}JKLMNOPQR for -0 to -9.
{'The date it is started with (PARM) is always 2022071800. ' if mid == 'CBACT04C' else ''}The run date is 2022-07-18; fields that hold the time of day are not compared.
A call of CEE3ABD prints "CEE3ABD: ABEND CODE " and the code as a sign, ten digits (for example +0000000999), then ends the program with exit code 16.

Record layouts, columns counted from 1:
""" + "\n".join(table(k) for k in dict.fromkeys([*p.inputs, *outs]))


def prompt_part(mid: str) -> str:
    """Everything beyond its own source that the model needs to translate the program."""
    texts = [programs.patched_source(mid)] + [programs.patched_source(c) for c in programs.CALLEES.get(mid, [])]
    names = dict.fromkeys(n.upper() for t in texts for n in re.findall(r"\bCOPY\s+['\"]?([\w-]+)", programs._code(t), re.I))
    books = [(n, p) for n in names if (p := programs._find_cpy(n, programs.cpy_dirs(mid)))]
    return "\n\n".join([*(f"It calls this program; make it part of the new one:\n{t}" for t in texts[1:]),
                        *(f"Copybook {n}:\n" + "\n".join(_code_lines(p.read_text(encoding='latin-1'))) for n, p in books),
                        "How it gets its data here:\n" + contract(mid)])


def _code_lines(text: str) -> list[str]:
    return [l[:72].rstrip() for l in text.replace("\r", "").split("\n") if l[6:7] not in ("*", "/") and l.strip()]


# --- the original --------------------------------------------------------------------------------------------------

class CobolModule:
    """The original, on GnuCOBOL. `with` it, as with runner.anylang.Program."""

    def __init__(self, mid: str, source: str | None = None):
        """source: the uploaded text, when it is not the program the app already has."""
        self.mid, self.own = mid, source is not None or mid in programs.UPLOADED
        (build_interest if mid == "CBACT04C" else lambda: genrun.build(mid))()  # the programs around it
        self.tmp = tempfile.TemporaryDirectory(prefix="lg-original-")
        Path(self.tmp.name).chmod(0o711)
        self.lib = Path(self.tmp.name) / "original"
        try:
            if source is not None and modules.outside_copy(source):
                raise CompileError("A COPY statement names a folder. Use only the copybook's name.")
            genrun.compile_copy(mid, programs.patched_source(mid) if source is None else self._as_known(source), self.lib)
        except CompileError as e:
            self.tmp.cleanup()
            raise CompileError(str(e)) from None

    def _as_known(self, source: str) -> str:
        """The upload under the program's usual name, with the same compatibility changes where its lines are unchanged."""
        lines, was = source.replace("\r", "").split("\n"), programs.source_path(self.mid).read_text(encoding="latin-1").split("\n")
        now = programs.patched_source(self.mid).split("\n")
        for i, (a, b) in enumerate(zip(was, now)):
            if a != b and i < len(lines) and lines[i].rstrip() == a.rstrip():
                lines[i] = b
        return re.sub(r"(PROGRAM-ID\s*\.\s*)[\w-]+", rf"\g<1>{self.mid}", "\n".join(lines), count=1, flags=re.I)

    def run(self, test: dict) -> dict:
        p = programs.spec(self.mid)
        files = {k: _to_records(self.mid, k, t) for k, t in test["files"].items()}
        if "SYSIN" in p.inputs:
            files["SYSIN"] = test["stdin"].split("\n")[:-1] or [""]
        try:
            got = run_test(files, timeout=20, module=self.mid, lib=self.lib, guest=self.own)
        except subprocess.TimeoutExpired:
            return {"stdout": "", "files": {}, "exit_code": None, "error": ""}
        raw = raw_outputs(got, self.mid)
        return {"stdout": raw.get("stdout", "") if self.mid != "CBACT04C" else "", "files": {f"OUT.{k}": _to_text(self.mid, k, raw.get(k) or []) for k in _outputs(self.mid)},
                "exit_code": None if got["rc"] == -1 else got["rc"], "error": ""}

    def run_all(self, tests: list[dict]) -> list[dict]:
        with ThreadPoolExecutor(workers()) as pool:
            return list(pool.map(self.run, tests))

    def close(self) -> None:
        self.tmp.cleanup()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    # what is compared

    def not_compared(self) -> dict[str, list[list[int]]]:
        """Columns that hold the time of day, or nothing: file -> [[first, length]], in characters of the text file."""
        out = {}
        for k in _outputs(self.mid):
            n = 2 if _binary(self.mid, k) else 1
            out[f"OUT.{k}"] = [[f.offset * n, f.length * n] for f in _layout(k, self.mid) if f.name in MASKED or f.name.startswith("FILLER")]
        return out

    def difference(self, expected: dict, actual: dict) -> dict | None:
        hide = self.not_compared()

        def seen(r):
            files = {}
            for name, text in r["files"].items():
                if name in hide or name in expected["files"]:
                    files[name] = _hide(text, hide.get(name, []))
            return {**r, "files": files, "stdout": r["stdout"] if self.mid != "CBACT04C" else ""}
        d = difference(seen(expected), seen(actual))
        key = d["where"][4:] if d else ""
        if not d or d["line"] is None or key not in _outputs(self.mid) or "(nothing)" in (d["expected"], d["actual"]):
            return d
        try:  # name the field, and show numbers as numbers
            width = programs.spec(self.mid).reclen(key)
            a, b = (_to_records(self.mid, key, r["files"][d["where"]])[d["line"] - 1].ljust(width) for r in (expected, actual))
            for f in _layout(key, self.mid):
                x, y = a[f.offset:f.offset + f.length], b[f.offset:f.offset + f.length]
                if x != y and f.name not in MASKED and not f.name.startswith("FILLER"):
                    try:
                        x, y = (fmt(f, decode([f], r)[f.name]) for r in (a, b))
                    except ValueError:
                        pass
                    return {**d, "field": f.name, "expected": x.rstrip(), "actual": y.rstrip()}
        except (ValueError, IndexError):
            pass
        return d

    # what it is tested on

    def tests(self, accepted: list[tuple[str, dict]], limit: int) -> list[dict]:
        """The accepted tests, then the sample data, then values on and around the limits in the code and the layouts. No model."""
        p, short = programs.spec(self.mid), {}
        for k in p.inputs:
            recs = programs.sample_records(self.mid, k)
            f = p.file(k)
            if len(recs) > 60 or not (f and f.key_span):
                recs = recs[:SAMPLE_LINES]
            short[k] = recs
        wanted = [*accepted[:limit // 2], ("The sample data", {}), ("The first records of the sample data", short)]
        for t in [*limit_tests(self.mid), *layout_tests(self.mid)]:
            try:
                wanted.append((re.sub(r"\s*\(written by LegacyGuard[^)]*\)", "", t["rationale"]), {**short, **encode_inputs(t["inputs"], self.mid)}))
            except (ValueError, KeyError):
                continue
        out, seen = [], set()
        for why, files in wanted:
            t = as_test(self.mid, files, why)
            key = t and json.dumps([t["stdin"], t["files"]], sort_keys=True)
            if t and key not in seen:
                seen.add(key)
                out.append(t)
        return out[:limit]

    def new_inputs(self, tests: list[dict], n: int, seed: int) -> list[dict]:
        r, out = random.Random(seed), []
        small = [t for t in tests if sum(map(len, t["files"].values())) < 60_000] or tests
        for _ in range(n * 3):
            base = r.choice(small)
            files = {k: _to_records(self.mid, k, t) for k, t in base["files"].items()}
            if base["stdin"]:
                files["SYSIN"] = base["stdin"].split("\n")[:-1]
            t = as_test(self.mid, r.choice([random_files, few_changes])(r, self.mid, files), "Made by LegacyGuard from another test")
            if t and all((t["stdin"], t["files"]) != (x["stdin"], x["files"]) for x in [*tests, *out]):
                out.append(t)
            if len(out) == n:
                break
        return out


def _hide(text: str, spans: list[list[int]]) -> str:
    if not spans:
        return text
    lines = text.split("\n")
    for i, l in enumerate(lines):
        for at, n in spans:
            if len(l) > at:
                l = l[:at] + " " * len(l[at:at + n]) + l[at + n:]
        lines[i] = l
    return "\n".join(lines)
