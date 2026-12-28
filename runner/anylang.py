"""Compile and run one program in any supported language, and compare two of them on the same input.

The contract is the one every language shares: a program is one source file. It may read standard input and text files
in the folder it starts in; its result is what it prints, the text files it leaves there and its exit code.

The code can come from a user or a model, so it never runs as the server does: it sees none of the server's settings,
has limits on time, memory, processes and file size, and on a server that runs as root it runs as a user of its own,
which cannot read the server's memory or keys. Where the system also allows it (WSL, a Linux machine), it has no
network and the project, home and Windows folders are not there. A container without extra rights cannot do that last
part, so own_code() is off unless the operator turns it on.
"""
import os
import re
import shutil
import signal
import subprocess
import stat
import tempfile
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

from runner.languages import _env
from runner.paths import GUEST_UID as SANDBOX_UID, ROOT

RUN_SECONDS = 10
BUILD_SECONDS = 180
MAX_OUTPUT = 200_000     # characters kept of one output
MAX_FILES = 20
PATH = "/opt/java/bin:/usr/share/dotnet:/usr/local/go/bin:/usr/local/bin:/usr/bin:/bin"
FILE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,60}$")


class Lang(NamedTuple):
    name: str
    ext: str
    build: list[str] | None
    run: list[str]
    memory: bool = True      # False: the runtime reserves far more address space than it uses, so it has a limit of its own
    advice: str = ""         # for a model that writes this language


LANGS = {
    "cobol": Lang("COBOL", ".cbl", ["cobc", "-x", "-std=default", "{free}", "-o", "{out}/prog", "{src}"], ["{out}/prog"],
                  advice="GnuCOBOL 3.1, free format (cobc -x -free). Read standard input with a LINE SEQUENTIAL file assigned to KEYBOARD, "
                         "or ACCEPT ... with ON EXCEPTION for end of input. PROGRAM-ID MAIN."),
    "python": Lang("Python", ".py", None, ["python3", "-I", "-S", "{src}"], advice="Python 3.12, standard library only."),
    "java": Lang("Java", ".java", ["javac", "-d", "{out}", "{src}"],
                 ["java", "-Xmx128m", "-XX:+UseSerialGC", "-XX:TieredStopAtLevel=1", "-cp", "{out}", "{main}"], memory=False,
                 advice="Java 21, standard library only, one file with one public class Main."),
    "javascript": Lang("JavaScript", ".js", None, ["node", "--max-old-space-size=128", "{src}"], memory=False,
                       advice="Node 22, built-in modules only, one file."),
    "typescript": Lang("TypeScript", ".ts", None, ["node", "--max-old-space-size=128", "--disable-warning=ExperimentalWarning", "{src}"], memory=False,
                       advice="Node 22 running the file directly with its types removed: no enum, namespace or parameter properties. Built-in modules only."),
    "go": Lang("Go", ".go", ["go", "build", "-o", "{out}/prog", "{src}"], ["{out}/prog"], memory=False, advice="Go 1.22, standard library only, package main."),
    "rust": Lang("Rust", ".rs", ["rustc", "-O", "-C", "strip=symbols", "--edition", "2021", "-o", "{out}/prog", "{src}"], ["{out}/prog"],
                 advice="Rust 1.75, edition 2021, standard library only, no crates."),
    "c": Lang("C", ".c", ["gcc", "-std=c11", "-D_POSIX_C_SOURCE=200809L", "-O1", "-o", "{out}/prog", "{src}", "-lm"], ["{out}/prog"], advice="C11, standard library only."),
    "cpp": Lang("C++", ".cpp", ["g++", "-std=c++17", "-O1", "-o", "{out}/prog", "{src}"], ["{out}/prog"], advice="C++17, standard library only."),
    "csharp": Lang("C#", ".cs", ["dotnet", "build", "-c", "Release", "-o", "{out}/app", "-nologo", "-v", "q"],
                   ["dotnet", "{out}/app/prog.dll"], memory=False, advice=".NET 8 or later, standard library only, one file. Write numbers with the invariant culture."),
}


class BuildError(Exception):
    """The compiler refused the source; the message is the compiler's."""


def _path() -> str:
    return f"{PATH}:{os.environ['JAVA_HOME']}/bin" if os.environ.get("JAVA_HOME") else PATH


@lru_cache(maxsize=1)
def _dotnet_sdk() -> bool:
    """A server can have the .NET runtime, which runs programs, without the SDK, which compiles them."""
    return bool(subprocess.run(["dotnet", "--list-sdks"], env={"PATH": _path(), "HOME": tempfile.gettempdir()}, capture_output=True).stdout.strip())


def missing_tool(lang: str) -> str | None:
    spec = LANGS[lang]
    tool = next((c[0] for c in (spec.build, spec.run) if c and not c[0].startswith("{") and not shutil.which(c[0], path=_path())), None)
    return "the .NET SDK" if not tool and lang == "csharp" and not _dotnet_sdk() else tool


def own_code() -> bool:
    """Whether people may run code of their own here (LG_OWN_CODE=1). The built-in examples always work."""
    return os.getenv("LG_OWN_CODE", "0") == "1"


def hosted() -> bool:
    """Whether strangers can reach this server. Render sets RENDER; elsewhere the operator says so with LG_HOSTED=1."""
    return os.getenv("LG_HOSTED", "") == "1" or os.getenv("RENDER", "").lower() == "true"


def listing() -> list[dict]:
    return [{"id": k, "name": s.name, "ext": s.ext, "ready": (tool := missing_tool(k)) is None,
             "reason": f"{tool} is not installed on this server." if tool else ""} for k, s in LANGS.items()]


def _root() -> bool:
    return hasattr(os, "geteuid") and os.geteuid() == 0


HIDDEN = (str(ROOT), "/mnt", "/home", "/root", "/srv")
_HIDE = 'for d in $LG_HIDE; do mount -t tmpfs -o ro none "$d" || exit 97; done; unset LG_HIDE; exec "$@"'


@lru_cache(maxsize=1)
def _namespaces() -> bool:
    """Whether this system lets us give a program its own view of files, network and processes."""
    if not _root() or not all(shutil.which(t) for t in ("unshare", "setpriv", "mount")):
        return False
    return subprocess.run([*_unshare(), "sh", "-c", _HIDE, "sh", "true"], env={"PATH": PATH, "LG_HIDE": _hidden()}, capture_output=True).returncode == 0


def _unshare() -> list[str]:
    return ["unshare", "--mount", "--net", "--ipc", "--pid", "--fork", "--kill-child", "--mount-proc", "--"]


def _hidden() -> str:
    temp = os.path.realpath(tempfile.gettempdir())
    # ponytail: folders with a space in their name are left visible; the shell loop splits on spaces
    return " ".join(d for d in HIDDEN if os.path.isdir(d) and " " not in d and not (temp + "/").startswith(d + "/"))


def _limits(seconds: int, memory: bool, building: bool) -> list[str]:
    if not shutil.which("prlimit"):
        return []
    size = 300_000_000 if building else 5_000_000
    return ["prlimit", f"--cpu={seconds * (8 if building else 1) + 2}", f"--fsize={size}", "--core=0", *(["--nproc=512"] if _root() else []),
            *(["--as=1073741824"] if memory and not building else []), "--"]


def _execute(cmd: list[str], cwd: Path, home: Path, stdin: bytes, seconds: int, memory: bool, building: bool = False) -> tuple[int | None, bytes, bytes]:
    """(exit code or None when it ran out of time, output, error output). The whole process group ends with it."""
    env = {**_env(home), "PATH": _path(), "DOTNET_GCHeapHardLimit": "0x10000000", "TMPDIR": str(home)}
    env.pop("GOFLAGS", None)
    who, cmd = {}, [*_limits(seconds, memory, building), *cmd]
    if _namespaces():
        cmd = [*_unshare(), "sh", "-c", _HIDE, "sh", "setpriv", f"--reuid={SANDBOX_UID}", f"--regid={SANDBOX_UID}", "--clear-groups",
               "--no-new-privs", "--inh-caps=-all", "--bounding-set=-all", *cmd]
        env["LG_HIDE"] = _hidden()
    elif _root():
        who = {"user": SANDBOX_UID, "group": SANDBOX_UID, "extra_groups": []}
    # Output goes to files: a program that prints without end then meets the file size limit instead of filling memory.
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        p = subprocess.Popen(cmd, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=out, stderr=err,
                             start_new_session=True, **who)
        try:
            p.communicate(stdin, timeout=seconds)
            code = p.returncode
        except subprocess.TimeoutExpired:
            code = None
        finally:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
            p.wait()
        out.seek(0), err.seek(0)
        return code, out.read(MAX_OUTPUT * 4), err.read(20_000)


def _read_plain(p: Path) -> str | None:
    """An ordinary file's text. A link could point at something only the server may read, so none is followed."""
    try:
        with open(os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
            return f.read(MAX_OUTPUT).decode("utf8", "replace") if stat.S_ISREG(os.fstat(f.fileno()).st_mode) else None
    except OSError:
        return None


def _give(path: Path) -> None:
    if _root():
        for p in (path, *path.rglob("*")):
            os.chown(p, SANDBOX_UID, SANDBOX_UID)


def _java_main(source: str) -> tuple[str, str]:
    """The file name javac asks for and the class to start."""
    text = re.sub(r"//[^\n]*|/\*.*?\*/", "", source, flags=re.S)
    at = re.search(r"\bstatic\s+(?:final\s+)?void\s+main\s*\(", text)
    before = re.findall(r"^\s*(?:public\s+|final\s+|abstract\s+|sealed\s+)*(?:class|record|enum|interface)\s+(\w+)", text[:at.start()] if at else text, re.M)
    public = re.search(r"^\s*public\s+(?:final\s+|abstract\s+|sealed\s+)*(?:class|record|enum|interface)\s+(\w+)", text, re.M)
    if not at or not before:
        raise BuildError("No class with a static void main method was found.")
    main = public[1] if public and public[1] in before else before[-1]
    package = re.search(r"^\s*package\s+([\w.]+)\s*;", text, re.M)
    return (public[1] if public else main), f"{package[1]}.{main}" if package else main


def is_free_cobol(source: str) -> bool:
    """Fixed format keeps columns 1-7 for numbers and marks, so a division header that starts there means free format."""
    m = re.search(r"^(.*?)\b(?:IDENTIFICATION|ID)\s+DIVISION", source, re.I | re.M)
    return bool(m) and (len(m[1]) < 7 and not m[1].strip().isdigit())


class Program:
    """A compiled program. Use it with `with`: its folder goes away afterwards."""

    def __init__(self, lang: str, source: str, include: dict[str, str] | None = None):
        """include: files the source needs beside it to compile, such as copybooks."""
        self.lang, self.source, self.spec, self.include = lang, source, LANGS[lang], include or {}
        if tool := missing_tool(lang):
            raise BuildError(f"{self.spec.name} cannot be used here: {tool} is not installed.")
        self.dir = Path(tempfile.mkdtemp(prefix="lg-any-"))
        try:
            self._build()
        except BaseException:
            self.close()
            raise

    def _build(self) -> None:
        self.dir.chmod(0o711)
        src, out, home = (self.dir / n for n in ("src", "out", "home"))
        for d in (src, out, home):
            d.mkdir()
        name, main = _java_main(self.source) if self.lang == "java" else ("prog", "")
        file = src / (name + self.spec.ext)
        file.write_text(self.source, encoding="utf8", newline="\n")
        for n, text in self.include.items():
            if Path(n).name != n or n == file.name:
                raise BuildError(f"{n[:80]} is not a file name that can be used here.")
            (src / n).write_text(text, encoding="utf8", newline="\n")
        if self.lang == "csharp":
            shutil.copy(ROOT / "translations" / "csharp" / "Cbact04c.csproj", src / "prog.csproj")
        free = "-free" if self.lang == "cobol" and is_free_cobol(self.source) else "-fixed"
        fill = {"src": file, "out": out, "main": main, "free": free}
        self.cmd = [a.format(**fill) for a in self.spec.run]
        if self.spec.build:
            _give(self.dir)
            code, o, e = _execute([a.format(**fill) for a in self.spec.build], src, home, b"", BUILD_SECONDS, False, building=True)
            if code != 0:
                said = (e + b"\n" + o).decode("utf8", "replace").replace(str(src) + "/", "").strip()
                raise BuildError(said[:3000] or ("the compiler took too long" if code is None else f"the compiler stopped with code {code}"))
        else:
            for p in (file, src):
                p.chmod(0o755)

    def run(self, stdin: str = "", files: dict[str, str] | None = None) -> dict:
        """{stdout, files, exit_code, error}. exit_code is None when it was stopped for taking too long."""
        with tempfile.TemporaryDirectory(prefix="lg-any-run-") as tmp:
            Path(tmp).chmod(0o711)
            work, home = Path(tmp) / "work", Path(tmp) / "home"
            work.mkdir(), home.mkdir()
            for name, text in (files or {}).items():
                (work / name).write_text(text, encoding="utf8", newline="")
            _give(Path(tmp))
            code, out, err = _execute(self.cmd, work, home, stdin.encode("utf8"), RUN_SECONDS, self.spec.memory)
            left = {}
            for p in sorted(work.iterdir())[:MAX_FILES * 2]:
                text = _read_plain(p)
                if text is not None and text != (files or {}).get(p.name):
                    left[p.name] = text
            return {"stdout": out.decode("utf8", "replace")[:MAX_OUTPUT], "files": left, "exit_code": code,
                    "error": err.decode("utf8", "replace").strip()[:1500]}

    def run_all(self, tests: list[dict]) -> list[dict]:
        # ponytail: four at a time; more would make a small server miss its own time limit
        with ThreadPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
            return list(pool.map(lambda t: self.run(t.get("stdin", ""), t.get("files")), tests))

    def close(self) -> None:
        if _root() and not _namespaces():  # processes that left their group; in a namespace they are gone already
            for d in Path("/proc").glob("[0-9]*"):
                try:
                    if d.stat().st_uid == SANDBOX_UID:
                        os.kill(int(d.name), signal.SIGKILL)
                except OSError:
                    pass
        shutil.rmtree(self.dir, ignore_errors=True)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


def _lines(text: str) -> list[str]:
    return [l.rstrip() for l in text.replace("\r\n", "\n").rstrip().split("\n")]


def difference(expected: dict, actual: dict) -> dict | None:
    """The first thing that differs, or None. Spaces at the end of a line and empty lines at the end do not count."""
    if actual["exit_code"] is None:
        return {"where": "time", "line": None, "expected": "finishes", "actual": f"still running after {RUN_SECONDS} seconds"}
    names = sorted(expected["files"].keys() | actual["files"].keys())
    for where, a, b in [("output", expected["stdout"], actual["stdout"])] + [(n, expected["files"].get(n), actual["files"].get(n)) for n in names]:
        if a is None or b is None:
            return {"where": where, "line": None, "expected": "not written" if a is None else "written", "actual": "not written" if b is None else "written"}
        x, y = _lines(a), _lines(b)
        for i in range(max(len(x), len(y))):
            l, r = x[i] if i < len(x) else None, y[i] if i < len(y) else None
            if l != r:
                return {"where": where, "line": i + 1, "expected": "(nothing)" if l is None else l[:500], "actual": "(nothing)" if r is None else r[:500]}
    if expected["exit_code"] != actual["exit_code"]:
        return {"where": "exit code", "line": None, "expected": str(expected["exit_code"]), "actual": str(actual["exit_code"])}
    return None
