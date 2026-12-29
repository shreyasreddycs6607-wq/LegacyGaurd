"""The translation of an uploaded program is made from someone else's source, so the server never imports it.

Here it looks like a translation module (run, run_all), and each call is a separate process with what compiled user
code gets (runner/anylang.py): none of the server's settings or keys, limits on time, memory, processes and file size,
on a server that runs as root a user of its own, and where the system allows it no network and no project folder.
"""
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from runner import anylang, programs
from runner.paths import CPY, ROOT
from runner.translation_worker import MARK

SECONDS = 15   # for one batch: the start of Python and BATCH tests
BATCH = 20
PYTHON = os.path.realpath(sys.executable)  # not the venv's link: /home is hidden from the program
NEEDED = ("__init__.py", "_machine.py", "_cobol.py", "csutldtc.py")  # of translations/


def _bundle(to: Path, mid: str) -> None:
    """A copy of what the translation imports and reads, so that the project folder itself can stay hidden."""
    for folder, names in (("runner", [p.name for p in (ROOT / "runner").glob("*.py")]), ("translations", NEEDED)):
        (to / folder).mkdir()
        for name in names:
            if (ROOT / folder / name).is_file():
                shutil.copy(ROOT / folder / name, to / folder / name)
    shutil.copytree(CPY, to / "samples" / "cpy")
    (to / "upload" / "cpy").mkdir(parents=True)
    shutil.copy(programs.source_path(mid), to / "upload" / f"{mid}.cbl")
    for p in programs.cpy_dirs(mid)[0].iterdir():
        shutil.copy(p, to / "upload" / "cpy" / p.name)


class Translation:
    def __init__(self, mid: str, code: str):
        self.mid, self.code = mid, code

    def run(self, files: dict) -> dict:
        result = self.run_all([files])[0]
        if isinstance(result, Exception):
            raise result
        return result

    def run_all(self, inputs: list[dict]) -> list:
        """One result per input: the outputs, or the exception that stopped it."""
        return [r for i in range(0, len(inputs), BATCH) for r in self._batch(inputs[i:i + BATCH])]

    def _batch(self, inputs: list[dict]) -> list:
        with tempfile.TemporaryDirectory(prefix="lg-tr-") as tmp:
            Path(tmp).chmod(0o711)
            work, home = Path(tmp) / "work", Path(tmp) / "home"
            work.mkdir(), home.mkdir()
            _bundle(work, self.mid)
            anylang._give(Path(tmp))
            job = json.dumps({"mid": self.mid, "code": self.code, "inputs": inputs}).encode()
            code, out, err = anylang._execute([PYTHON, "-I", "-B", str(work / "runner" / "translation_worker.py")],
                                              work, home, job, SECONDS, True)
        done = []
        for line in out.decode("utf8", "replace").split("\n"):
            if line.startswith(MARK):
                try:
                    r = json.loads(line[len(MARK):])
                except ValueError:
                    break  # cut off by the size limit on output
                done.append(r["output"] if "output" in r else type(r["error"], (Exception,), {})(r["message"]))
        said = err.decode("utf8", "replace").strip()[-300:]
        lost = TimeoutError("The translation did not finish in time.") if code is None else \
            RuntimeError(said or "The translation stopped without an answer.")
        return done + [lost] * (len(inputs) - len(done))
