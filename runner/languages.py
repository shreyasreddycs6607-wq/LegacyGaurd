"""Translations in languages other than Python, run on the same tests (runner/parity.py).

CBACT04C's are written by hand (LANGS, Program): ordinary programs that read the input files from a folder and write their
output files there. Those of the other programs are written by rule (runner/polyglot.py, SERVED, Served). They work out
everything themselves, and ask LegacyGuard over a pipe only for what files, CICS, DB2, IMS and MQ answer. The version with a
planted bug is the same source with one line changed. `python -m runner.languages` builds them all.
"""
import hashlib
import json
import os
import select
import shutil
import struct
import subprocess
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from decimal import localcontext
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace
from typing import NamedTuple

from runner import region
from runner.paths import BUILD, INPUT_KEYS, MISSING, ROOT

MODULE = "CBACT04C"
TIMEOUT = 60


class Lang(NamedTuple):
    name: str
    source: str              # under translations/
    build: list[str] | None  # {src} and {out}; None: the source runs as it is
    run: list[str]
    bug: tuple[str, str]     # the interest line, and the same line rounding instead of cutting off


LANGS = {
    "java": Lang("Java", "java/Cbact04c.java", ["javac", "-d", "{out}", "{src}"],
                 ["java", "-Xmx96m", "-XX:+UseSerialGC", "-XX:TieredStopAtLevel=1", "-cp", "{out}", "Cbact04c"],
                 ("return balance * rate / 120_000;", "return Math.round(balance * rate / 120_000.0);")),
    "typescript": Lang("TypeScript", "typescript/cbact04c.ts", None, ["node", "--disable-warning=ExperimentalWarning", "{src}"],
                       ("return balance * rate / 120_000n", "return BigInt(Math.round(Number(balance * rate) / 120_000))")),
    "go": Lang("Go", "go/cbact04c.go", ["go", "build", "-o", "{out}/prog", "{src}"], ["{out}/prog"],
               ("return balance * rate / 120_000", "return int64(float64(balance*rate)/120_000 + 0.5)")),
    "rust": Lang("Rust", "rust/cbact04c.rs", ["rustc", "-O", "-C", "strip=symbols", "-C", "target-feature=+crt-static", "-o", "{out}/prog", "{src}"], ["{out}/prog"],
                 ("balance * rate / 120_000", "((balance * rate) as f64 / 120_000.0).round() as i64")),
    "c": Lang("C", "c/cbact04c.c", ["gcc", "-std=c11", "-O2", "-static", "-o", "{out}/prog", "{src}", "-lm"], ["{out}/prog"],
              ("return balance * rate / 120000;", "return llround(balance * rate / 120000.0);")),
    "cpp": Lang("C++", "cpp/cbact04c.cpp", ["g++", "-std=c++17", "-O2", "-static", "-o", "{out}/prog", "{src}"], ["{out}/prog"],
                ("return balance * rate / 120000;", "return std::llround(balance * rate / 120000.0);")),
    "csharp": Lang("C#", "csharp/Cbact04c.cs", ["dotnet", "build", "-c", "Release", "-o", "{out}/app", "-nologo", "-v", "q"],
                   ["dotnet", "{out}/app/Cbact04c.dll"],
                   ("return balance * rate / 120_000;", "return (long)Math.Round(balance * rate / 120_000.0, MidpointRounding.AwayFromZero);")),
}
_LOCK = threading.Lock()
_READY: set[tuple] = set()  # builds already found to be up to date


def _by_rule(module: str) -> bool:
    from runner import polyglot
    return module in polyglot.modules()


def _name(module: str, which: str) -> str:
    return module.lower() + ("_bug" if which == "bug" else "")


def translation(module: str, lang: str, which: str):
    """What runs this program's translation, or None when there is none."""
    if lang not in LANGS or which not in ("correct", "bug"):
        return None
    return Program(lang, which) if module == MODULE else Served(lang, module, which) if _by_rule(module) else None


def file_of(lang: str, module: str = MODULE) -> str:
    """Where its source is. What is written by rule is not kept in the project, so it is there once it was built."""
    from runner import polyglot
    return f"translations/{LANGS[lang].source}" if module == MODULE else f"build/lang/{lang}/programs/src/{polyglot.path(lang, module.lower())}"


def source_of(lang: str, which: str = "correct", module: str = MODULE) -> str:
    if module != MODULE:
        from runner import polyglot
        name = _name(module, which)
        out = _built(lang, polyglot.names())  # writing out a long program takes seconds, reading it does not
        return (out / "src" / polyglot.path(lang, name)).read_text(encoding="utf8") if out else polyglot.source(lang, name)
    text = (ROOT / "translations" / LANGS[lang].source).read_text(encoding="utf8")
    good, bad = LANGS[lang].bug
    if text.count(good) != 1:
        raise ValueError(f"{LANGS[lang].source}: the line to change must appear exactly once")
    return text.replace(good, bad) if which == "bug" else text


def _env(home: str | Path) -> dict:
    """Only what a compiler or runtime needs: these programs never see the server's keys."""
    keep = {k: os.environ[k] for k in ("PATH", "JAVA_HOME", "DOTNET_ROOT", "LANG") if k in os.environ}
    rustup = os.environ.get("RUSTUP_HOME") or os.path.expanduser("~/.rustup")  # rustup's rustc finds its toolchain there
    if os.path.isdir(rustup):
        keep["RUSTUP_HOME"] = rustup
    return {**keep, "HOME": str(home), "GOCACHE": f"{home}/go", "GOFLAGS": "-mod=mod", "CGO_ENABLED": "0", "DOTNET_CLI_HOME": str(home),
            "DOTNET_CLI_TELEMETRY_OPTOUT": "1", "DOTNET_NOLOGO": "1", "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT": "1", "DOTNET_gcServer": "0"}


def missing_tool(lang: str, module: str = MODULE) -> str | None:
    """The program this machine lacks to run the language, or None. A ready build needs no compiler."""
    folders = ("correct", "bug") if module == MODULE else ("programs",)
    spec = LANGS[lang]
    if not spec.run[0].startswith("{") and not shutil.which(spec.run[0]):
        return spec.run[0]
    if spec.build and not shutil.which(spec.build[0]) and not all((BUILD / "lang" / lang / w / "source").exists() for w in folders):
        return spec.build[0]
    return None


def build(lang: str, which: str) -> Path:
    """The folder with the program, compiled again only when its source or its command changed."""
    spec, out = LANGS[lang], BUILD / "lang" / lang / which
    text = source_of(lang, which)
    made_from = out / "source"  # written last, so that a failed build is never taken for a finished one
    others = [f for f in (ROOT / "translations" / spec.source).parent.iterdir() if f.is_file() and f.name != Path(spec.source).name]
    stamp = "\n".join([" ".join(spec.build or []), text, *(f.read_text(encoding="utf8") for f in sorted(others))])
    with _LOCK:
        if made_from.exists() and made_from.read_text(encoding="utf8") == stamp:
            return out
        shutil.rmtree(out, ignore_errors=True)
        (out / "src").mkdir(parents=True)
        src = out / "src" / Path(spec.source).name
        src.write_text(text, encoding="utf8", newline="\n")
        for f in others:  # C#'s project file
            shutil.copy(f, src.parent)
        if spec.build:
            home = BUILD / "lang" / "home"
            home.mkdir(parents=True, exist_ok=True)
            p = subprocess.run([a.format(src=src, out=out) for a in spec.build], cwd=out / "src", env=_env(home),
                               capture_output=True, text=True, errors="replace", timeout=300)
            if p.returncode:
                raise RuntimeError(f"{spec.name} did not compile: {(p.stderr + p.stdout).strip()[-600:]}")
        made_from.write_text(stamp, encoding="utf8", newline="\n")
    return out


class Program:
    """A translation with the same run() as a Python one, and run_all() to start it only once for many inputs."""

    def __init__(self, lang: str, which: str):
        self.lang, self.which = lang, which

    def run(self, files: dict) -> dict:
        got = self.run_all([files])[0]
        if isinstance(got, Exception):
            raise got
        return got

    def run_all(self, inputs: list[dict]) -> list:
        """What it wrote for each input, or the exception for one on which it stopped."""
        out = build(self.lang, self.which)
        spec = LANGS[self.lang]
        cmd = [a.format(src=out / "src" / Path(spec.source).name, out=out) for a in spec.run]
        with tempfile.TemporaryDirectory(prefix="lg-lang-") as tmp:
            dirs = [Path(tmp) / str(i) for i in range(len(inputs))]
            for d, files in zip(dirs, inputs):
                _write(d, files)
            why = _start(cmd, dirs, tmp)
            left = [d for d in dirs if not (d / "RC").exists()]
            whys = {left[0]: why} if left else {}
            for d in left[1:]:  # one input stopped it before the others had their turn
                whys[d] = _start(cmd, [d], tmp)
            return [_read(d) if (d / "RC").exists() else RuntimeError(whys[d]) for d in dirs]


class Served:
    """A translation written by runner/polyglot.py. It runs one test after another and asks LegacyGuard, over a pipe, for what
    CICS, DB2, IMS, MQ and the files answer: the same stand-in (runner/region.py) the original runs on."""

    def __init__(self, lang: str, module: str, which: str):
        from runner import programs
        self.lang, self.name = lang, _name(module, which)
        self.calls = [m.lower() for m in programs.CALLEES.get(module, []) if m != "CSUTLDTC"]  # that one is answered over the pipe

    def run(self, files: dict) -> dict:
        got = self.run_all([files])[0]
        if isinstance(got, Exception):
            raise got
        return got

    def run_all(self, inputs: list[dict]) -> list:
        """What it wrote for each input, or the exception for one on which it stopped."""
        out = build_programs(self.lang)
        cmd = [*(a.format(out=out) for a in SERVED[self.lang]), self.name, *self.calls]
        results: list = []
        with tempfile.TemporaryDirectory(prefix="lg-lang-") as home, localcontext() as ctx:
            ctx.prec = 60
            while len(results) < len(inputs):  # started again after an input that stopped it
                with open(f"{home}/stderr", "w+b") as err:
                    p = subprocess.Popen(cmd, cwd=home, env=_env(home), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err)
                    try:
                        while len(results) < len(inputs):
                            results.append(_serve(p, self.name, inputs[len(results)]))
                    except (EOFError, BrokenPipeError):
                        p.wait()
                        err.seek(0)
                        said = err.read().decode("utf8", "replace").splitlines()
                        results.append(RuntimeError(next((l.strip() for l in said if l.strip()), f"stopped with exit code {p.returncode}")))
                    except Exception as e:  # too long, or a command the stand-in does not take: this input only
                        results.append(e)
                    finally:
                        p.kill()
                        p.stdin.close()
                        p.stdout.close()
                        p.wait()
        return results


FILE_WORK = ("FREAD", "FFIND", "FWRITE", "FREWRITE")


def _serve(p: subprocess.Popen, name: str, files: dict) -> dict:
    """One test: answers the program's calls until it is done."""
    from translations._machine import SERVICES, Session, current_date, today
    session = Session(SimpleNamespace(name=name.removesuffix("_bug").upper()), files)
    until, count, buf = time.monotonic() + TIMEOUT, 0, bytearray()
    fd = p.stdout.fileno()

    def take(n: int) -> bytes:
        while len(buf) < n:
            if not select.select([fd], [], [], max(0.0, until - time.monotonic()))[0]:
                raise TimeoutError(f"no result after {TIMEOUT} seconds")
            got = os.read(fd, 1 << 16)
            if not got:
                raise EOFError
            buf.extend(got)
        out = bytes(buf[:n])
        del buf[:n]
        return out

    def reply(act: int, put: dict | None = None) -> None:
        msg = struct.pack("=ii", act, len(put or {}))
        for n, v in (put or {}).items():
            if isinstance(v, int):
                msg += struct.pack("=iiiq", n, 1, 8, v)
            else:
                b = v if isinstance(v, bytes) else v.encode("latin-1")
                msg += struct.pack("=iii", n, 0, len(b)) + b
        p.stdin.write(msg)
        p.stdin.flush()

    started, called = False, 0
    while True:
        entry = take(8).rstrip(b"\0").decode()
        a = []
        for _ in range(struct.unpack("=i", take(4))[0]):
            kind, scale, size, value = struct.unpack("=iiiq", take(20))
            a.append(region.Param(kind, scale, value, take(size)))
        count += 1
        if count > region.MAX_COMMANDS and entry not in ("DISPLAY", *FILE_WORK):
            raise TimeoutError(f"more than {region.MAX_COMMANDS} commands")
        if entry == "TEST":
            if started:
                raise ValueError("the program asked for a second test before it ended the first")
            started = True
            reply({"region": 1, "call": 3}.get(session.p.entry, 2))
        elif entry == "DONE":
            reply(0)
            return session.result(a[0].value)
        elif entry == "CALLED":
            more = session.calls != session.MISSING and called < len(session.calls)
            reply(int(more), {2: session.calls[called].ljust(20)[:20]} if more else {})
            called += 1
        elif entry == "RESULT":
            session.called(a[0].value, a[1].raw.decode("latin-1"))
            reply(0)
        elif entry == "DISPLAY":
            session.lines.append(a[0].raw.decode("latin-1"))
            reply(0)
        elif entry == "ACCEPT":
            source = a[0].raw.decode()
            text = (session.sysin.pop(0) if session.sysin else "") if source == "SYSIN" else today(source)
            reply(min(len(text), 80), {2: text[:80]})
        elif entry == "CURDATE":
            reply(0, {1: current_date()})
        elif entry == "CSUTLDTC":
            from translations import csutldtc
            line = csutldtc.run({"CALLS": ["".join(x.raw.decode("latin-1")[:10].ljust(10) for x in a[:2])]})["RESULTS"][0]
            reply(int(line[:4]), {3: line})
        elif entry in SERVICES:
            reply(0, SERVICES[entry](*[x.raw for x in a]))
        elif entry == "FOPEN":
            reply(int(session.open(a[0].raw.decode(), a[1].raw.decode())))
        elif entry in ("FREAD", "FFIND"):
            dd = a[0].raw.decode()
            status, row = session.read(dd) if entry == "FREAD" else session.find(dd, a[2].raw)
            reply(int(status), {} if row is None else {2: row})
        elif entry in ("FWRITE", "FREWRITE"):
            put = session.write if entry == "FWRITE" else session.rewrite
            reply(int(put(a[0].raw.decode(), a[1].raw)))
        elif entry == "FCLOSE":
            reply(int(session.close(a[0].raw.decode())))
        else:
            reply(*session.region.answer(entry, a))


SERVED = {"java": ["java", "-Xmx160m", "-XX:+UseSerialGC", "-XX:TieredStopAtLevel=1", "-cp", "{out}", "legacy.Rules"],
          "typescript": ["node", "--disable-warning=ExperimentalWarning", "{out}/src/main.ts"], "csharp": ["dotnet", "{out}/app/Legacy.dll"],
          **{k: ["{out}/prog"] for k in ("go", "rust", "c", "cpp")}}


def build_programs(lang: str, names: tuple[str, ...] | None = None) -> Path:
    """The folder with every program of runner/polyglot.py in this language, right and with its planted bug, in one program file.
    Compiled again only when a source changed."""
    from runner import polyglot
    names = names or polyglot.names()
    out, command = BUILD / "lang" / lang / "programs", polyglot.WRITERS[lang].build
    with _LOCK:
        if not _built(lang, names):
            files = polyglot.files(lang, list(names))
            shutil.rmtree(out, ignore_errors=True)
            for f, text in files.items():
                (out / "src" / f).parent.mkdir(parents=True, exist_ok=True)
                (out / "src" / f).write_text(text, encoding="utf8", newline="\n")
            if command:
                home = BUILD / "lang" / "home"
                home.mkdir(parents=True, exist_ok=True)
                _compile(lang, command, out, sorted(files), _env(home))
            # last: a failed build is never taken for a finished one
            (out / "source").write_text(_stamp(lang, names), encoding="utf8", newline="\n")
    return out


def _stamp(lang: str, names: tuple[str, ...]) -> str:
    """Changes when anything the programs of a language are made from does."""
    from runner import polyglot
    made_from = [ROOT / "runner" / "polyglot.py", ROOT / "runner" / "rules.py", ROOT / "translations" / "_machine.py", *map(polyglot.python_of, names)]
    return hashlib.sha256(json.dumps([polyglot.WRITERS[lang].build, names, [f.read_text(encoding="utf8") for f in made_from]]).encode()).hexdigest()


def _built(lang: str, names: tuple[str, ...]) -> Path | None:
    """The folder with these programs, when it is there and up to date."""
    out = BUILD / "lang" / lang / "programs"
    if (out, names) not in _READY:
        made = out / "source"
        if not made.exists() or made.read_text(encoding="utf8") != _stamp(lang, names):
            return None
        _READY.add((out, names))
    return out


def _compile(lang: str, command: list[str], out: Path, files: list[str], env: dict) -> None:
    def run(cmd: list[str]) -> None:
        p = subprocess.run(cmd, cwd=out / "src", env=env, capture_output=True, text=True, errors="replace", timeout=900)
        if p.returncode:
            raise RuntimeError(f"{LANGS[lang].name} did not compile: {(p.stderr + p.stdout).strip()[:600]}")

    cmd = [a.format(out=out) for a in command]
    if lang == "java":
        run([*cmd, *files])
    elif lang in ("c", "cpp"):  # one file at a time, several at once
        sources = [f for f in files if f.endswith("." + lang)]
        flags = [a for a in cmd[1:] if a not in ("-static", "-o", f"{out}/prog")]
        with ThreadPoolExecutor(min(6, os.cpu_count() or 1)) as pool:
            list(pool.map(lambda f: run([cmd[0], *flags, "-c", f, "-o", f + ".o"]), sources))
        run([cmd[0], "-static", "-s", "-o", f"{out}/prog", *(f + ".o" for f in sources)])
        for f in sources:
            (out / "src" / (f + ".o")).unlink()
    else:
        run(cmd)
    if lang == "csharp":
        shutil.rmtree(out / "src" / "obj", ignore_errors=True)


def _start(cmd: list[str], dirs: list[Path], home: str) -> str:
    """Run it on these folders. Returns why it stopped early, for folders it did not finish."""
    try:
        p = subprocess.run([*cmd, *map(str, dirs)], cwd=home, env=_env(home), capture_output=True, text=True,
                           errors="replace", timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        return f"no result after {TIMEOUT} seconds"
    return next((l.strip() for l in p.stderr.splitlines() if l.strip()), f"stopped with exit code {p.returncode}")


def _write(d: Path, files: dict) -> None:
    d.mkdir()
    for key in INPUT_KEYS:
        if files[key] != MISSING:
            (d / key).write_bytes("".join(r + "\n" for r in files[key]).encode("latin-1"))
    if files.get("TRANSACT") == MISSING:
        (d / "OUT.TRANSACT").mkdir()  # a folder in its place: the program cannot open its output file


def _read(d: Path) -> dict:
    def records(name: str) -> list[str]:
        f = d / f"OUT.{name}"
        return [r for r in f.read_bytes().decode("latin-1").split("\n") if r] if f.is_file() else []
    return {"rc": int((d / "RC").read_text()), "TRANSACT": records("TRANSACT"), "ACCTFILE": records("ACCTFILE")}


def reasons(module: str) -> dict[str, str]:
    """The languages a program has been translated to, each with why it cannot run here, or "" when it can."""
    if module != MODULE and not _by_rule(module):
        return {}
    return {key: f"{tool} is not installed on this server." if (tool := missing_tool(key, module)) else "" for key in LANGS}


def listing(module: str) -> list[dict]:
    """The languages a program has been translated to, for the app."""
    return [{"id": key, "name": LANGS[key].name, "file": file_of(key, module), "ready": not reason, "source": source_of(key, module=module),
             "reason": reason, "bug": planted_bug(key, module)} for key, reason in reasons(module).items()]


@lru_cache(maxsize=512)
def planted_bug(lang: str, module: str) -> dict:
    """The line its version with a planted bug changes."""
    if module == MODULE:
        good, bad = LANGS[lang].bug
        return {"line": source_of(lang).split(good)[0].count("\n") + 1, "original": good, "changed": bad}
    good, bad = (source_of(lang, w, module).split("\n") for w in ("correct", "bug"))
    at = next(i for i, l in enumerate(good) if "TRACE:" in l)  # the lists of fields before it can shift with the change
    end = lambda lines: next(i for i, l in enumerate(lines) if "storage: records" in l)
    shift = next(i for i, l in enumerate(bad) if "TRACE:" in l) - at
    code = good[at:end(good)], bad[at + shift:end(bad)]
    good, bad = code if code[0] != code[1] else (good[at:], bad[at + shift:])  # a changed VALUE is in the storage at the end
    alike = lambda a, b: next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    first = alike(good, bad)
    same = alike(good[first:][::-1], bad[first:][::-1])
    text = lambda lines: "\n".join(l.strip() for l in lines[first:len(lines) - same])
    return {"line": at + first + 1, "original": text(good), "changed": text(bad)}


if __name__ == "__main__":
    for key in LANGS:
        if tool := missing_tool(key):
            raise SystemExit(f"{LANGS[key].name}: {tool} is not installed")
        for version in ("correct", "bug"):
            build(key, version)
        build_programs(key)
        print(f"{LANGS[key].name}: built")
