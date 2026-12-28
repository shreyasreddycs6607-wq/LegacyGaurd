"""Translate a program from any supported language to any other, and check the result by running both.

The same rule as for the COBOL programs: the model proposes test INPUTS and the new code; the original program, run
here, gives every expected output. The model never says what the right output is.
"""
import io
import json
import logging
import random
import re
import threading
import time
import uuid
import zipfile

from engine import code_checks, config, db
from engine.cobol_module import CobolModule, contract, prompt_part
from engine.gemini_client import GeminiUnavailable, ReplayMiss, call_json
from engine.guard import policy
from engine.generate import encode_inputs
from runner.anylang import FILE_NAME, LANGS, MAX_FILES, BuildError, Program, difference
from runner.build import CompileError
from runner.coverage import module_arms
from runner.paths import IO_FAULT, ROOT, SAMPLES

NOTE = "Evidence within the tested inputs. Inputs outside them were not checked."
MAX_SOURCE = 60_000   # characters
MAX_TESTS = 40
ASK_TESTS = 14
REPAIRS = 3
NEW_INPUTS = 24

EXAMPLES = {
    "loan": ("Loan payments", "cobol", "loan.cbl", "Cuts off cents and drops leading digits, as COBOL does."),
    "power": ("Electricity bills", "python", "power_bill.py", "Python's round() sends exact halves to the even number."),
    "parking": ("Parking charges", "java", "Parking.java", "Stays past midnight, whole hours and a daily maximum."),
    "stock": ("Stock levels", "c", "stock.c", "Names kept to eight characters, and an exit code that carries meaning."),
}


class BadRequest(ValueError):
    pass


def examples() -> list[dict]:
    return [{"id": k, "name": n, "language": lang, "about": about, "source": example_source(k)} for k, (n, lang, _, about) in EXAMPLES.items()]


def example_source(key: str) -> str:
    return (SAMPLES / "any" / EXAMPLES[key][2]).read_text(encoding="utf8")


# --- what the model is asked ---------------------------------------------------------------------------------------

_FILES = {"type": "array", "items": {"type": "object", "properties": {"name": {"type": "string"}, "content": {"type": "string"}},
                                    "required": ["name", "content"]}}
TESTS_SCHEMA = {"type": "object", "required": ["tests"], "properties": {"tests": {"type": "array", "items": {
    "type": "object", "required": ["why", "stdin", "files"],
    "properties": {"why": {"type": "string"}, "stdin": {"type": "string"}, "files": _FILES}}}}}
CODE_SCHEMA = {"type": "object", "required": ["code", "notes"], "properties": {
    "code": {"type": "string"}, "notes": {"type": "array", "items": {"type": "string"}}}}


def inputs_prompt(lang: str, source: str) -> str:
    return f"""Here is a {LANGS[lang].name} program. Propose {ASK_TESTS} test inputs for it. Give inputs only: the program itself will be
run to find out what the right output is, so do not predict any output.

{source}

It reads standard input, and any files it opens in its working folder. Between them the inputs should reach every branch,
and show the places where another language would easily behave differently: rounding halves, dividing negative numbers,
numbers too long for their field, empty input, missing values, text that is too long, sorting and equal keys, limits hit
exactly and missed by one.

Return JSON with tests: a list of
- why: what this input is for, in one short plain sentence.
- stdin: the exact text on standard input, with real line breaks.
- files: files that must exist before it starts, each with name (no folders) and content. Usually an empty list."""


def _numbered(lang: str, source: str) -> str:
    """COBOL with its line numbers, for the TRACE comments. Other languages as they are."""
    return source if lang != "cobol" else "\n".join(f"{n:4d} {l}" for n, l in enumerate(source.replace("\r", "").split("\n"), 1))


def _cobol_rules(old: str, new: str) -> str:
    """What is easy to get wrong when COBOL is rewritten, and how to say where each part comes from."""
    if old != "cobol" or new == "cobol":
        return ""
    how = {"python": "decimal.Decimal, with quantize(..., rounding=ROUND_DOWN); ROUND_HALF_UP only where the COBOL says ROUNDED",
           "java": "BigDecimal, with RoundingMode.DOWN; HALF_UP only where the COBOL says ROUNDED",
           "csharp": "decimal, with decimal.Truncate; MidpointRounding.AwayFromZero only where the COBOL says ROUNDED"}.get(
        new, "whole numbers of the smallest unit (cents), with integer division; round halves up only where the COBOL says ROUNDED")
    mark = "#" if new == "python" else "//"
    return f"""
The numbers in front of the COBOL lines are line numbers, not part of the program.
How COBOL differs, and what the new program must do:
- Amounts are exact decimals (S9(7)V99, COMP-3 or not). Never use binary floating point for them. Use {how}.
- Every store cuts the value to the field's PIC: extra decimals are cut off, towards zero, and without ON SIZE ERROR the leading
  digits that do not fit are dropped. This holds for each intermediate field too, not only for the result.
- Text is cut off or filled with spaces to the length of its PIC. A numeric field shows its leading zeros.
- At end of file: do exactly what the loop does, in the same order. If the original leaves the last group or record out, leave it out too.
  Think of an empty file and a file of one record.
- Above every function, and above every block that stands for a paragraph, put a comment that names the COBOL lines it comes from, written
  exactly like this: {mark} TRACE: COBOL L<start>-L<end> (<PARAGRAPH>)
  For the statements before the first paragraph the name is PROCEDURE DIVISION.
"""


def translate_prompt(old: str, new: str, source: str, more: str = "") -> str:
    return f"""Translate this {LANGS[old].name} program to {LANGS[new].name}. For every input the new program must print the same text, write
the same files and end with the same exit code. Keep what the original really does, even where it looks like a mistake:
how it rounds or cuts off numbers, what happens when a number does not fit, spaces in the output, the order of results.
{_cobol_rules(old, new)}
{_numbered(old, source)}

{more}

Write one complete source file that a programmer in {LANGS[new].name} would find natural to read and change. {LANGS[new].advice}
It may read standard input and files in its working folder, and nothing else. No network, no other programs, no command
line arguments.

Return JSON with:
- code: the whole source file.
- notes: up to 5 short plain sentences on behaviour that was easy to get wrong in this translation."""


def repair_prompt(old: str, new: str, source: str, code: str, problem: str, more: str = "") -> str:
    return f"""This {LANGS[new].name} program is a translation of a {LANGS[old].name} program, but it does not do the same thing. The original is always
right. Correct the translation.

{_cobol_rules(old, new)}
Original in {LANGS[old].name}:
{_numbered(old, source)}

{more}

Translation in {LANGS[new].name}:
{code}

{problem}

{LANGS[new].advice}
Find the cause; do not write special cases for the inputs shown. Return JSON with:
- code: the whole corrected source file.
- notes: up to 5 short plain sentences on what was wrong."""


# --- inputs --------------------------------------------------------------------------------------------------------

def clean_test(t: dict) -> dict | None:
    """A usable test from a model or a user, or None."""
    if not isinstance(t, dict) or not isinstance(t.get("stdin", ""), str):
        return None
    files = t.get("files") or {}
    if isinstance(files, list):
        files = {f.get("name"): f.get("content") for f in files if isinstance(f, dict)}
    if not isinstance(files, dict) or len(files) > MAX_FILES or len(t.get("stdin", "")) > 100_000:
        return None
    if not all(isinstance(n, str) and FILE_NAME.match(n) and isinstance(c, str) and len(c) <= 100_000 for n, c in files.items()):
        return None
    return {"why": str(t.get("why") or "Your input")[:300], "stdin": t.get("stdin", ""), "files": files}


def _vary_text(r: random.Random, text: str) -> str:
    lines = text.split("\n")
    full = [i for i, l in enumerate(lines) if l.strip()]
    if not full:
        return text
    i, act = r.choice(full), r.random()
    if act < 0.12:
        lines.insert(i, lines[i])
    elif act < 0.24 and len(full) > 1:
        del lines[i]
    elif act < 0.34 and len(full) > 1:
        j = r.choice(full)
        lines[i], lines[j] = lines[j], lines[i]
    else:
        numbers = list(re.finditer(r"\d+", lines[i]))
        if numbers:
            m = r.choice(numbers)
            n, width = int(m[0]), len(m[0])
            new = str(r.choice([0, 1, max(n - 1, 0), n + 1, n * 2, n // 2, 10 ** width - 1, r.randrange(10 ** width), r.randrange(10 ** width)]))
            lines[i] = lines[i][:m.start()] + (new.zfill(width) if m[0][0] == "0" or r.random() < 0.7 else new) + lines[i][m.end():]
    return "\n".join(lines)


def new_inputs(tests: list[dict], n: int, seed: int) -> list[dict]:
    """Inputs no test holds, made from the tests by changing numbers and lines. No model."""
    r, seen, out = random.Random(seed), {json.dumps([t["stdin"], t["files"]], sort_keys=True) for t in tests}, []
    for _ in range(n * 6):
        t = r.choice(tests)
        stdin, files = t["stdin"], dict(t["files"])
        for _ in range(r.randint(1, 3)):
            place = r.choice([None, *files])
            if place is None:
                stdin = _vary_text(r, stdin)
            else:
                files[place] = _vary_text(r, files[place])
        key = json.dumps([stdin, files], sort_keys=True)
        if key not in seen:
            seen.add(key)
            out.append({"why": "Made by LegacyGuard from another test", "stdin": stdin, "files": files})
        if len(out) == n:
            break
    return out


class Console(Program):
    """An original that reads what is typed, and text files, and prints."""

    difference = staticmethod(difference)

    def not_compared(self) -> dict:
        return {}

    def new_inputs(self, tests: list[dict], n: int, seed: int) -> list[dict]:
        return new_inputs(tests, n, seed)


def _answers(old, tests: list[dict]) -> list[dict]:
    """The tests with what the original does on each. Left out: those it never finishes, or answers differently twice."""
    first, second = old.run_all(tests), old.run_all(tests)
    return [{**t, "expected": a} for t, a, b in zip(tests, first, second) if a["exit_code"] is not None and not old.difference(a, b)]


# --- the job -------------------------------------------------------------------------------------------------------

JOBS: dict[str, dict] = {}
_BUSY = threading.Lock()


def _code_text(code: str) -> str:
    """Without the ``` fence some replies carry."""
    m = re.fullmatch(r"\s*```[\w+#-]*\n(.*?)\n?```\s*", code, re.S)
    return (m[1] if m else code).strip("\n") + "\n"


def _line(t: dict, d: dict) -> str:
    """The whole line that differs, when it is in a file."""
    if d["line"] is None or d["where"] not in t["expected"]["files"]:
        return ""
    a, b = ((r["files"].get(d["where"], "").split("\n")[d["line"] - 1:d["line"]] or ["(nothing)"])[0][:600] for r in (t["expected"], t["actual"]))
    return f"That line in the original: {a}\nThat line in the translation: {b}\n"


def _shown(tests: list[dict]) -> str:
    out = []
    for t in sorted(tests, key=lambda t: len(t["stdin"]) + sum(map(len, t["files"].values())))[:4]:
        d = t["difference"]
        files = "".join(f"\nFile {n}:\n{c[:1500]}" for n, c in t["files"].items())
        out.append(f"Input:\n{t['stdin'][:1500]}{files}\n"
                   f"First difference, in {d['where']}{'' if d['line'] is None else ', line ' + str(d['line'])}{', field ' + d['field'] if d.get('field') else ''}: original {d['expected']!r}, translation {d['actual']!r}\n"
                   f"{_line(t, d)}Original output:\n{t['expected']['stdout'][:2000]}\nTranslation output:\n{t['actual']['stdout'][:2000]}\n{t['actual']['error'][:600]}")
    return "\n---\n".join(out)


def _compare(old, new: Program, tests: list[dict]) -> list[dict]:
    return [{**t, "actual": got, "difference": old.difference(t["expected"], got)} for t, got in zip(tests, new.run_all(tests))]


def _attempt(job: dict, old, code: str, tests: list[dict], seed: int) -> dict:
    """Compile this version and run every test, then new inputs once the tests match."""
    try:
        new = Program(job["target_language"], code)
    except BuildError as e:
        return {"code": code, "build_error": str(e), "tests": [{**t, "actual": None, "difference": None} for t in tests], "passed": 0, "new_inputs": None, "found": []}
    with new:
        done = _compare(old, new, tests)
        passed, fresh, found = sum(not t["difference"] for t in done), None, []
        if passed == len(done):
            # Only inputs the original finishes normally on: how a crash looks says little about a translation.
            extra = [t for t in _answers(old, old.new_inputs(tests, NEW_INPUTS, seed)) if t["expected"]["exit_code"] in {x["expected"]["exit_code"] for x in tests} and not t["expected"]["error"]]
            ran = _compare(old, new, extra)
            found = [t for t in ran if t["difference"]]
            fresh = {"run": len(ran), "passed": len(ran) - len(found)}
    return {"code": code, "build_error": None, "tests": done, "passed": passed, "new_inputs": fresh, "found": found}


def _ask_code(task: str, prompt: str, log) -> dict:
    """The new program from the stronger model, or from the lighter one when that gives no answer (its free quota is small)."""
    try:
        return call_json(task, prompt, CODE_SCHEMA, config.CONVERT_MODEL, on_event=log)
    except GeminiUnavailable:
        if config.GENERATION_MODEL == config.CONVERT_MODEL:
            raise
        log(f"{config.CONVERT_MODEL} gives no answer now. Asking {config.GENERATION_MODEL} instead.")
        return call_json(task, prompt, CODE_SCHEMA, config.GENERATION_MODEL, on_event=log)


def _accepted(mid: str) -> list[tuple[str, dict]]:
    """The tests an engineer accepted for this program, as (what each is for, records)."""
    out = []
    for t in db.query("SELECT inputs, rationale FROM tests WHERE module=? AND decision='accepted' ORDER BY id", (mid,)):
        files = encode_inputs(json.loads(t["inputs"]), mid)
        if not files.get(IO_FAULT):
            out.append((f"Accepted test: {t['rationale'] or ''}"[:300], files))
    return out


def _work(job: dict, source: str, target_source: str | None, given: list[dict]) -> None:
    log = lambda text: job["log"].append(text)
    old_lang, new_lang = job["source_language"], job["target_language"]
    names = LANGS[old_lang].name, LANGS[new_lang].name
    mid, own_source, more = job["module"], job["_own_source"], ""
    log(f"Compiling the original {names[0]} program.")
    try:
        old = CobolModule(mid, own_source) if mid else Console(old_lang, source)
    except (BuildError, CompileError) as e:
        raise BadRequest(f"The {names[0]} program does not compile, so there is nothing to compare with:\n{e}") from None
    with old:
        tests = given
        if mid:
            never = code_checks.dead_notes(module_arms(mid)) if own_source is None else []
            more = prompt_part(mid) + ("\n\nWhat the original never does, so the new program must not do it either:\n" + "\n".join(never) if never else "")
            tests = old.tests(_accepted(mid) if own_source is None else [], MAX_TESTS)
        elif not tests:
            log("Asking the model for test inputs.")
            reply = call_json("any_inputs", inputs_prompt(old_lang, source), TESTS_SCHEMA, config.GENERATION_MODEL, on_event=log, timeout=60)
            tests = [t for t in map(clean_test, reply.get("tests", [])) if t][:MAX_TESTS]
        proposed = len(tests)
        tests = _answers(old, tests)
        log(f"The original ran on {len(tests)} of {proposed} inputs and gave the expected outputs.")
        if not tests:
            raise BadRequest("The original finished on none of the inputs with the same result twice, so there is nothing to compare with.")
        if target_source is None:
            log(f"Asking the model for the {names[1]} program.")
            reply = _ask_code("translate", translate_prompt(old_lang, new_lang, source, more), log)
            code, job["notes"] = _code_text(reply["code"]), [str(n)[:300] for n in reply.get("notes", [])][:5]
        else:
            code = target_source
        best = None
        for n in range(1, (REPAIRS if target_source is None else 0) + 2):
            log(f"Compiling the {names[1]} program and running it on {len(tests)} tests.")
            got = _attempt(job, old, code, tests, seed=n)
            fresh, found = got["new_inputs"], got.pop("found")
            step = {"round": n, "compiled": not got["build_error"], "passed": got["passed"], "run": len(tests), "new_inputs": fresh}
            job["rounds"].append(step)
            log("It does not compile." if got["build_error"] else f"{got['passed']} of {len(tests)} tests match"
                + (f", and {fresh['passed']} of {fresh['run']} new inputs." if fresh else "."))
            if found:  # what new inputs showed is tested from now on
                kept = [{**t, "why": "New input on which a version of the translation differed"} for t in found[:4]]
                got["tests"] += kept
                tests = tests + [{k: t[k] for k in ("why", "stdin", "files", "expected")} for t in kept]
            got["remarks"] = code_checks.check(new_lang, code, source, mid if own_source is None else None) if old_lang == "cobol" and new_lang != "cobol" else []
            got["match"] = not got["build_error"] and got["passed"] == len(got["tests"]) and not found
            score = (got["match"], not got["build_error"], got["passed"] / max(len(got["tests"]), 1), fresh is not None)
            if best is None or score > best[0]:  # a repair can make things worse
                best = (score, got)
                job["result"] = {**got, "round": n}
            if got["match"] or n > REPAIRS or target_source is not None:
                break
            wrong = [t for t in got["tests"] if t["difference"]]
            log("Asking the model to correct it.")
            problem = f"It does not compile. The compiler says:\n{got['build_error']}" if got["build_error"] else _shown(wrong)
            if hints := [r for r in got["remarks"] if r["rule"] != "trace"]:
                problem += "\n\nReading the code also showed (it may or may not be the cause):\n" + "\n".join(f"- {'line ' + str(r['line']) + ': ' if r['line'] else ''}{r['text']}" for r in hints)
            try:
                reply = _ask_code("translate_repair", repair_prompt(old_lang, new_lang, source, code, problem, more), log)
            except Exception as e:  # keep what was checked so far
                log(f"No correction this time: {e} Start it again to go on from here: the answers so far are kept.")
                break
            code = _code_text(reply["code"])
        job["not_compared"] = old.not_compared()
        r = job["result"]
        if not r["build_error"] and len(r["tests"]) < len(tests):  # the kept version has not seen every test yet
            with Program(new_lang, r["code"]) as new:
                r["tests"] = _compare(old, new, tests)
            r["passed"] = sum(not t["difference"] for t in r["tests"])
            r["match"] = r["match"] and r["passed"] == len(tests)


def start(source_language: str, target_language: str, source: str, target_source: str | None = None, tests: list | None = None,
          module: str | None = None, own_source: str | None = None) -> str:
    """module: a program the app knows, which runs on its records. own_source: the uploaded text of it, when it was changed."""
    for lang in (source_language, target_language):
        if lang not in LANGS:
            raise BadRequest(f"Unknown language {str(lang)[:20]!r}. Choose from: {', '.join(LANGS)}.")
    for text in (source, "x" if target_source is None else target_source):
        if not isinstance(text, str) or not text.strip():
            raise BadRequest("The program is empty.")
        if len(text) > (MAX_SOURCE if not module else 10 * MAX_SOURCE):
            raise BadRequest(f"The program is longer than {MAX_SOURCE:,} characters.")
        if "\0" in text:
            raise BadRequest("The program is not a text file.")
    given = [clean_test(t) for t in tests or []]
    if None in given or len(given) > MAX_TESTS:
        raise BadRequest(f"Give at most {MAX_TESTS} tests, each with stdin (text) and files (name to text, without folders).")
    if not _BUSY.acquire(blocking=False):
        raise BadRequest("Another translation is running on this server. Try again when it has finished.")
    jid = uuid.uuid4().hex[:12]
    job = JOBS[jid] = {"job_id": jid, "status": "running", "source_language": source_language, "target_language": target_language, "source": source,
                       "own_translation": target_source is not None, "module": module, "_own_source": own_source, "_workspace": (policy.SCOPE.get().get("user") or {}).get("workspace_id"), "not_compared": {}, "log": [], "rounds": [], "notes": [], "result": None, "error": None, "seconds": 0, "note": NOTE}
    # ponytail: kept in memory, the last 20; a table if results must outlive a restart
    for k in list(JOBS)[:-20]:
        del JOBS[k]

    def run():
        t0 = time.monotonic()
        try:
            _work(job, source, target_source, given)
            status = "done"
        except Exception as e:
            if not isinstance(e, (BadRequest, GeminiUnavailable, ReplayMiss)):
                logging.exception("translation %s failed", jid)
            job["error"], status = str(e)[:3500], "failed"
        finally:
            _BUSY.release()
        job["seconds"] = round(time.monotonic() - t0, 1)
        job["status"] = status  # last: whoever sees it finished sees all of it

    threading.Thread(target=policy.carry(run), daemon=True).start()
    return jid


# --- the download --------------------------------------------------------------------------------------------------

def file_name(lang: str, code: str, stem: str) -> str:
    if lang == "java" and (m := re.search(r"^\s*public\s+(?:final\s+)?class\s+(\w+)", code, re.M)):
        return m[1] + ".java"
    return stem + LANGS[lang].ext


def pack(job: dict) -> bytes:
    """Both programs, the tests with the original's outputs, and a script that runs them on any program."""
    r, old, new = job["result"], job["source_language"], job["target_language"]
    tests = [{k: t[k] for k in ("why", "stdin", "files")} | {"expected": {k: t["expected"][k] for k in ("stdout", "files", "exit_code")}} for t in r["tests"]]
    fresh = r["new_inputs"]
    state = ("It does not compile yet." if r["build_error"] else f"{r['passed']} of {len(tests)} tests match the original."
             + (f" {fresh['passed']} of {fresh['run']} further new inputs match." if fresh else ""))
    readme = f"""{LANGS[old].name} to {LANGS[new].name}, translated and checked by LegacyGuard

original/     the program as it was given
translation/  the program in {LANGS[new].name}
tests.json    {len(tests)} inputs, each with what the original program did with it
run_tests.py  runs the tests on any program: python run_tests.py COMMAND

{state}
{NOTE} Read the code before you use it.
"""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("README.txt", readme)
        z.writestr("original/" + file_name(old, job["source"], "program"), job["source"])
        z.writestr("translation/" + file_name(new, r["code"], "program"), r["code"])
        z.writestr("tests.json", json.dumps({"not_compared": job["not_compared"], "print_compared": job["module"] != "CBACT04C", "tests": tests}, indent=1, ensure_ascii=False))
        if job["module"]:
            z.writestr("FILES.txt", contract(job["module"]) + "\n")
        z.writestr("run_tests.py", (ROOT / "runner" / "any_pack_run.py").read_text(encoding="utf8"))
    return out.getvalue()
