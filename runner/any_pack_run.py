"""Run the saved tests on a program. Needs Python 3.9 or later and nothing else.

    python run_tests.py COMMAND ...        for example: python run_tests.py java -cp out Main

Each test starts the command in an empty folder with its input files, gives it its standard input, and compares what
it prints, the files it writes and its exit code with what the original program did.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path


def lines(text):
    return [l.rstrip() for l in text.replace("\r\n", "\n").rstrip().split("\n")]


def hide(line, spans):
    for at, n in spans:
        line = line[:at] + " " * len(line[at:at + n]) + line[at + n:]
    return line


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    # A path in the command is meant from here, but each test runs in a folder of its own.
    command = [str(Path(a).resolve()) if Path(a).exists() else a for a in sys.argv[1:]]
    saved = json.loads((Path(__file__).parent / "tests.json").read_text(encoding="utf8"))
    tests, hidden = saved["tests"], saved["not_compared"]
    failed = 0
    for n, t in enumerate(tests, 1):
        with tempfile.TemporaryDirectory() as d:
            for name, text in t["files"].items():
                (Path(d) / name).write_bytes(text.encode("utf8"))
            try:
                p = subprocess.run(command, cwd=d, input=t["stdin"].encode("utf8"), capture_output=True, timeout=30)
                got = {"output": p.stdout.decode("utf8", "replace"), "exit code": str(p.returncode)}
            except subprocess.TimeoutExpired:
                got = {"output": "(did not finish)", "exit code": "none"}
            want = {"output": t["expected"]["stdout"], "exit code": str(t["expected"]["exit_code"])}
            for name, text in t["expected"]["files"].items():
                want[name] = text
                f = Path(d) / name
                got[name] = f.read_bytes().decode("utf8", "replace") if f.is_file() else "(not written)"
        if not saved["print_compared"]:
            del want["output"]
        for name, spans in hidden.items():  # columns with the time of day, or with nothing
            for side in (want, got):
                if name in side:
                    side[name] = "\n".join(hide(l, spans) for l in side[name].split("\n"))
        wrong = [k for k in want if lines(want[k]) != lines(got[k])]
        failed += bool(wrong)
        print(f"{'FAIL' if wrong else 'ok  '} {n}: {t['why']}")
        for k in wrong:
            a, b = lines(want[k]), lines(got[k])
            i = next(i for i in range(max(len(a), len(b))) if a[i:i + 1] != b[i:i + 1])
            print(f"       {k}, line {i + 1}: expected {(a[i:i + 1] or ['(nothing)'])[0]!r}, got {(b[i:i + 1] or ['(nothing)'])[0]!r}")
    print(f"{len(tests) - failed} of {len(tests)} match. Evidence within the tested inputs.")
    sys.exit(1 if failed else 0)


main()
