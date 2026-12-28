"""The smallest input on which a translation still differs from the original: drop records, then empty fields, for as
long as the same field still comes out wrong (delta debugging). GnuCOBOL is run again on every smaller input, so the
expected side is always the original's own output. No AI here."""
import tempfile
import time
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from runner import genrun, programs
from runner.codec import decode, encode
from runner.parity import _layout, _output_keys_for, check, comparable
from runner.paths import MISSING
from runner.programs import sample_records
from runner.run import run_test


def fewer(items: list, holds) -> list:
    """The items without those that holds() can do without. At least one stays: an empty input means the sample data."""
    size = len(items) // 2
    while size:
        at = 0
        while at < len(items):
            rest = items[:at] + items[at + size:]
            if rest and holds(rest):
                items = rest
            else:
                at += size
        size //= 2
    return items


def smallest(mid: str, translation: str, cases: list[dict], budget: float = 45, evaluator=None) -> dict | None:
    """The first case that differs, made as small as the time allows. None when every case matches."""
    with tempfile.TemporaryDirectory(prefix="lg-small-") as tmp:
        lib = Path(tmp) / "same"
        genrun.compile_copy(mid, programs.patched_source(mid), lib)  # without coverage, so that each run is quicker
        return _smallest(mid, translation, comparable(cases), budget, lib, evaluator)


def _smallest(mid: str, translation: str, cases: list[dict], budget: float, lib: Path, evaluator=None) -> dict | None:
    evaluate = evaluator or (lambda rows: check(translation, rows, mod=mid))
    first = evaluate(cases)["diffs"]
    if not first:
        return None
    case = next(c for c in cases if c["test_id"] == first[0]["test_id"])
    want = (first[0]["file"], first[0]["field"])
    until, runs, best = time.monotonic() + budget, 0, None
    keys = programs.spec(mid).inputs
    files = {**{k: sample_records(mid, k) for k in keys}, **case["files"]}

    def run(changed: dict) -> tuple[list[dict], tuple] | None:
        """The differences, and the return code with the number of records written."""
        nonlocal runs
        if time.monotonic() > until:
            return None
        runs += 1
        try:
            r = run_test(changed, module=mid, lib=lib)
        except Exception:  # not an input the original can run on
            return None
        golden = {**r, "stdout": r.get("sysout", "")}
        diffs = evaluate([{"test_id": case["test_id"], "files": changed, "golden": golden}])["diffs"]
        return diffs, (r["rc"], *(len(golden[k].splitlines() if k == "stdout" else golden[k]) for k in _output_keys_for(mid)))

    def holds(changed: dict) -> bool:
        nonlocal best
        diffs = (run(changed) or ([], ()))[0]
        same = next((d for d in diffs if (d["file"], d["field"]) == want), None)
        if same:
            best = (changed, same)
        return bool(same)

    before = sum(len(v) for k, v in files.items() if k in keys and v != MISSING)
    if not holds(files):
        return None  # it does not repeat, so there is nothing to make smaller
    for key in sorted(keys, key=lambda k: -len(files[k]) if files[k] != MISSING else 0):
        if files[key] and files[key] != MISSING:
            files = {**files, key: fewer(files[key], lambda recs: holds({**files, key: recs}))}
    for key in keys:
        if files[key] != MISSING:
            for n in range(len(files[key])):
                files = {**files, key: [*files[key][:n], _emptied(mid, key, files, n, holds), *files[key][n + 1:]]}
    small, diff = best
    done = time.monotonic() <= until
    return {"test_id": case["test_id"], "records_before": before, "absent": [k for k in keys if small[k] == MISSING], "near": _near(mid, {k: small[k] for k in keys}, small, run),
            "records": sum(len(small[k]) for k in keys if small[k] != MISSING), "runs": runs,
            "finished": done, "inputs": {k: _shown(mid, k, small[k]) for k in keys if small[k] != MISSING}, "diff": diff}


def _next_to(f, v) -> list[tuple[int, object]]:
    """Values close to v with how far away they are: one or a few last digits, or days for a date."""
    if f.kind != "X":
        return [(n, v - s * Decimal(n).scaleb(-f.decimals)) for n in (1, 2, 5, 10, 100) for s in (1, -1)] if v else []
    try:
        day = date.fromisoformat(v)
    except ValueError:
        return []
    return [(n, (day - timedelta(s * n)).isoformat()) for n in (1, 2, 5, 10, 100) for s in (1, -1)]


def _near(mid: str, inputs: dict, small: dict, run) -> dict | None:
    """The same input with one value slightly changed on which both programs agree. Seen next to the one that differs
    it shows what the mistake depends on. A change after which the original writes fewer records does not count."""
    if not (at := run(small)):
        return None
    tries = []
    for key, recs in inputs.items():
        for n, rec in enumerate(recs if recs != MISSING else []):
            try:
                values = decode(lay := _layout(key, mid), rec)
            except ValueError:
                continue
            tries += [(not f.decimals, far, key, n, f, values, v) for f in lay for far, v in _next_to(f, values[f.name])]
    for _, _, key, n, f, values, v in sorted(tries, key=lambda t: t[:2]):  # amounts before keys, nearest first
        try:
            text = encode(_layout(key, mid), {**values, f.name: v})
        except ValueError:
            continue
        got = run({**small, key: [*small[key][:n], text, *small[key][n + 1:]]})
        if got and not got[0] and got[1] == at[1]:
            return {"file": key, "record": n, "field": f.name, "differs": str(values[f.name]), "matches": str(v)}
    return None


def _emptied(mid: str, key: str, files: dict, n: int, holds) -> str:
    """Record n with every field emptied (blank or zero) that does not matter."""
    lay, record = _layout(key, mid), files[key][n]
    try:
        values = decode(lay, record)
    except ValueError:  # not numeric where the layout says it should be: leave it as it is
        return record

    def attempt(names: list[str]) -> bool:
        nonlocal record, values
        new = {**values, **{f.name: "" if f.kind == "X" else 0 for f in lay if f.name in names}}
        try:
            text = encode(lay, new)
        except ValueError:
            return False
        if text != record and holds({**files, key: [*files[key][:n], text, *files[key][n + 1:]]}):
            record, values = text, new
            return True
        return False

    names = [f.name for f in lay if values[f.name] not in ("", 0)]
    for half in (names[len(names) // 2:], names[:len(names) // 2]):
        if half and not attempt(half):
            for name in half:
                attempt([name])
    return record


def _shown(mid: str, key: str, records: list[str]) -> list[dict]:
    """The fields that still hold something."""
    out = []
    for r in records:
        try:
            out.append({k: str(v) for k, v in decode(_layout(key, mid), r).items() if str(v).strip() and v != 0})
        except ValueError:
            out.append({"record": r.rstrip()})
    return out


def as_text(s: dict) -> str:
    """The smallest input in a few lines, for a prompt."""
    rows = "\n".join(f"  {k}: {row}" for k, recs in s["inputs"].items() for row in recs)
    d = s["diff"]
    near = s.get("near")
    return (f"The smallest input that still shows a difference (fields not listed are blank or zero):\n{rows}\n"
            f"On it, {d['file']} {d['field']}: COBOL gave {str(d['expected'])[:300]!r}, Python gave {str(d['actual'])[:300]!r}"
            + (f"\nWith {near['field']} {near['matches']} instead of {near['differs']} both give the same output." if near else ""))
