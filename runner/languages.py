"""Translations of CBACT04C in languages other than Python, run on the same tests (runner/parity.py).

Each one is an ordinary program that reads the input files from a folder and writes its output files there. The
version with a planted bug is the same source with one line changed. Python is not involved in what they compute.
`python -m runner.languages` builds them all.
"""
import os
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path
from typing import NamedTuple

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


def source_of(lang: str, which: str = "correct") -> str:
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


def missing_tool(lang: str) -> str | None:
    """The program this machine lacks to run the language, or None. A ready build needs no compiler."""
    spec = LANGS[lang]
    if not spec.run[0].startswith("{") and not shutil.which(spec.run[0]):
        return spec.run[0]
    if spec.build and not shutil.which(spec.build[0]) and not all((BUILD / "lang" / lang / w / "source").exists() for w in ("correct", "bug")):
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


def listing(module: str) -> list[dict]:
    """The languages a program has been translated to, for the app."""
    if module != MODULE:
        return []
    out = []
    for key, spec in LANGS.items():
        tool = missing_tool(key)
        line = source_of(key).split(spec.bug[0])[0].count("\n") + 1
        out.append({"id": key, "name": spec.name, "file": f"translations/{spec.source}", "ready": tool is None,
                    "source": source_of(key),
                    "reason": f"{tool} is not installed on this server." if tool else "",
                    "bug": {"line": line, "original": spec.bug[0], "changed": spec.bug[1]}})
    return out


if __name__ == "__main__":
    for key in LANGS:
        if tool := missing_tool(key):
            raise SystemExit(f"{LANGS[key].name}: {tool} is not installed")
        for version in ("correct", "bug"):
            build(key, version)
        print(f"{LANGS[key].name}: built")
