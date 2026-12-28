"""Test inputs from the program itself: its conditions, its fields and their limits. A model may add more.

Only inputs are made here. What the right output is, the original decides when it runs. An engineer may write down
what they expect; that is compared with the original's output and never replaces it.
"""
import re
from decimal import Decimal

from engine import config, translate
from engine.gemini_client import call_json
from engine.pipeline import program, reach, store
from engine.pipeline.store import Problem

MOST = 60
KEPT = ("engineer", "regression")  # what a new generation never drops


def rule_ids(rules: list[dict], lines: list[int]) -> list[str]:
    """The rules whose source lines hold one of these lines."""
    return sorted({r["rule_id"] for r in rules if r["review_status"] != "rejected"
                   for s in r["source_refs"] if any(s["start_line"] <= n <= s["end_line"] for n in lines)})


def from_conditions(source: str, analysis: dict, books: str = "") -> list[dict]:
    """[{title, category, lines, input_data, stdin}] for a program that reads its fields with ACCEPT."""
    fields = program.accepted_fields(source + "\n" + books)
    if not fields:
        return []
    numbers = {f["number"]: f for f in fields if f["number"]}
    step = lambda f: Decimal(1).scaleb(-f["size"]["decimals"])
    top = lambda f: Decimal(10) ** f["size"]["digits"] - step(f)
    fits = lambda f, v: abs(v) <= top(f) and (v >= 0 or f["size"]["signed"])
    show = lambda f, v: f"{v:.{f['size']['decimals']}f}"
    base = {}
    for i, f in enumerate(fields):  # an ordinary case: each number a quarter of the one before it
        base[f["name"]] = show(f, min(Decimal(1000) / 4 ** i, top(f)).quantize(step(f))) if f["number"] else "TEXT"[:(f["text"] or {}).get("text", 4)]
    found = []
    if books:  # limits stand in copybooks and behind other checks: start from an input that passes those
        reached, found = reach.cases(source, books, analysis)
        base = reached or base
    out, seen = [], set()

    def test(title, category, lines=(), **change):
        data = {**base, **change}
        stdin = "".join(v + "\n" for v in data.values())
        if stdin not in seen:
            seen.add(stdin)
            out.append({"title": title, "category": category, "lines": list(lines), "input_data": data, "stdin": stdin})
    every = [b["line"] for b in analysis["branches"]]
    test("An ordinary case", "normal", every)
    for t in found:
        test(t["title"], t["category"], [t["line"]], **t["input_data"])
    for c in program.comparisons(analysis) if not books else ():
        a, b, value = numbers.get(c["left"]), numbers.get(c["right"]), program.literal(c["right"])
        if a and b:
            v = Decimal(base[b["name"]])
            for words, w in (("equals", v), ("is just above", v + step(a)), ("is just below", v - step(a)), ("is well above", v * 3), ("is well below", v / 2)):
                w = w.quantize(step(a))
                if fits(a, w):
                    test(f"{c['left']} {words} {c['right']}", "boundary" if "well" not in words else "branch", [c["line"]], **{a["name"]: show(a, w)})
        elif a and value is not None:
            for words, w in (("is", value), ("is just above", value + step(a)), ("is just below", value - step(a))):
                if fits(a, w):
                    test(f"{c['left']} {words} {c['right']}", "zero" if value == 0 and w == 0 else "boundary", [c["line"]], **{a["name"]: show(a, w)})
    for f in numbers.values():
        test(f"{f['number']} is zero", "zero", every, **{f["name"]: show(f, Decimal(0))})
        test(f"{f['number']} is the largest its field holds", "maximum", every, **{f["name"]: show(f, top(f))})
        if f["size"]["signed"]:
            test(f"{f['number']} is negative", "negative", every, **{f["name"]: show(f, -Decimal(base[f["name"]]))})
        if f["size"]["decimals"]:
            test(f"{f['number']} has one decimal more than its field", "precision", every, **{f["name"]: base[f["name"]] + "9"})
        test(f"{f['number']} is one digit too long for its field", "maximum", every, **{f["name"]: "1" + show(f, top(f))})
        test(f"{f['number']} is not a number", "invalid", every, **{f["name"]: "ABC"})
        test(f"{f['number']} is left empty", "empty", every, **{f["name"]: ""})
    for f in numbers.values():
        if len(numbers) > 1:
            test("Every number is the largest its field holds", "maximum", every, **{g["name"]: show(g, top(g)) for g in numbers.values()})
            break
    out.append({"title": "No input at all", "category": "empty", "lines": every, "input_data": {}, "stdin": ""})
    return out


def _kind(why: str) -> str:
    words = {"boundary": r"limit|just|largest|smallest|exactly|boundary", "zero": r"\bzero\b", "negative": r"negative", "empty": r"empty|no record|blank", "normal": r"sample data"}
    return next((k for k, p in words.items() if re.search(p, why, re.I)), "records")


def generate(project: dict, analysis: dict, rules: list[dict], runner=None, use_model: bool = False, log=lambda m: None) -> list[dict]:
    """New tests as TestCase dicts without ids. runner: the original, for a program that works on records."""
    if project["kind"] == "records":
        found = [{"title": t["why"], "category": _kind(t["why"]), "lines": [], "input_data": {}, "stdin": t["stdin"], "files": t["files"]}
                 for t in runner.tests(translate._accepted(project["module"]) if not project["own"] else [], translate.MAX_TESTS)]
    else:
        found = from_conditions(project["source"], analysis, "\n".join(program.copybooks(project).values()))
    if use_model and project["kind"] == "console":
        log("Asking the model for more test inputs. It gives inputs only.")
        reply = call_json("any_inputs", translate.inputs_prompt("cobol", project["source"]), translate.TESTS_SCHEMA, config.GENERATION_MODEL, on_event=log, timeout=60)
        for t in filter(None, map(translate.clean_test, reply.get("tests", []))):
            found.append({"title": t["why"], "category": "suggested by the model", "lines": [], "input_data": {}, "stdin": t["stdin"], "files": t["files"], "by": "model"})
    return [{"title": t["title"][:200], "category": t["category"], "business_rule_ids": rule_ids(rules, t["lines"]), "input_data": t["input_data"], "stdin": t["stdin"],
             "input_files": [{"name": n, "content": c} for n, c in t.get("files", {}).items()], "expected_output": None, "expected_output_source": None,
             "created_by": t.get("by", "generated"), "review_status": "pending"} for t in found]


def _same(t: dict) -> str:
    return store.short_hash([t["stdin"], sorted((f["name"], f["content"]) for f in t["input_files"])])


def suite(pid: str) -> dict | None:
    return store.latest(pid, "suite")


def save(pid: str, tests: list[dict], actor: str, why: str, run: str | None = None) -> dict:
    """The next version of the suite. Tests keep their number for as long as they exist; new ones get the next."""
    old = suite(pid)
    if len(tests) > MOST:
        raise Problem(f"A suite holds at most {MOST} tests.")
    used = max((int(t["test_id"][3:]) for v in store.versions(pid, "suite") for t in v["tests"]), default=0)
    out, seen = [], set()
    for t in tests:
        if _same(t) in seen:
            continue
        seen.add(_same(t))
        if not t.get("test_id"):
            used += 1
            t = {"test_id": f"TC-{used:03d}", **t}
        out.append(t)
    if old and old["tests"] == out:
        return old
    s = store.add(pid, "suite", {"tests": out, "why": why, "source_revision": store.project(pid)["source_revision"]})
    before = {t["test_id"] for t in old["tests"]} if old else set()
    store.emit(pid, "TEST_CREATED" if {t["test_id"] for t in out} - before else "TEST_CHANGED", "test_suite", "suite", s["version"], actor, run, why=why, tests=len(out),
               added=[t["test_id"] for t in out if t["test_id"] not in before])
    return s


def refresh(pid: str, found: list[dict], actor: str, run: str | None = None) -> dict:
    """Put generated tests in the suite. What engineers wrote and what regression found stays; so do numbers of tests that did not change."""
    old = (suite(pid) or {"tests": []})["tests"]
    by = {_same(t): t for t in old}
    kept = [t for t in old if t["created_by"] in KEPT]
    fresh = [{**t, "test_id": by[_same(t)]["test_id"], "review_status": by[_same(t)]["review_status"]} if _same(t) in by else t for t in found]
    return save(pid, (kept + fresh)[:MOST], actor, "Generated from the program", run)
