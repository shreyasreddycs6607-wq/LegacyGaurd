"""Runs the translation of an uploaded program, in a process of its own (runner/isolated.py starts it).

The folder it starts in holds a copy of what the translation needs and nothing else of the project. One JSON line is
printed per test, as it finishes, so that a test that hangs does not take the ones before it with it.
"""
import json
import sys
import types
from pathlib import Path

MARK = "LG-RESULT "


def main() -> None:
    here = Path.cwd()
    sys.path.insert(0, str(here))
    job = json.load(sys.stdin)
    from runner import programs
    programs.add_upload(job["mid"], here / "upload" / f"{job['mid']}.cbl", here / "upload" / "cpy")
    out, sys.stdout = sys.stdout, sys.stderr  # nothing the program prints may pass for a result
    module = types.ModuleType("uploaded")
    exec(compile("import decimal\n" + job["code"], "uploaded", "exec"), module.__dict__)
    for files in job["inputs"]:
        try:
            line = json.dumps({"output": module.run(files)})
        except Exception as e:  # a crash is this test's result
            line = json.dumps({"error": type(e).__name__, "message": str(e)[:300]})
        print(MARK + line, file=out, flush=True)


if __name__ == "__main__":
    main()
