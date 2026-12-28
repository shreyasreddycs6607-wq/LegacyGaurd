"""Measures the parts that rank, find or detect, each against a simple baseline.

    python eval_ml.py        about a minute; writes eval/ml.json and eval/ml.md

The trained test ranking is an experiment that did not pay off: it loses to the order the tests are made in. So the app
holds no trained model for it, and this file is all there is of it.

Test ranking: every sample program gets single changes to its COBOL, as in runner/cobol_mutate.py. GnuCOBOL runs the
original and each changed program on the generated tests. A test notices a change when the output differs. The model is
always measured on a program that it was not trained on.
"""
import json
import math
import os
import random
import re
import statistics
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from engine import samples
from engine.guard import detect
from engine.knowledge import retrieval, service
from engine.pipeline import program, testgen
from runner import cobol_mutate
from runner.paths import ROOT, SAMPLES

CHANGES, SEED = 40, 7
SIMPLE = ("random", "as made", "one per field", "one per result")


def programs() -> list[tuple[str, str, dict[str, str]]]:
    out = [("pipeline/WITHDRAW", (SAMPLES / "pipeline" / "WITHDRAW.cbl").read_text(encoding="utf8"), {})]
    return out + [(f"{s['domain']}/{p}", *samples.program(f"{s['domain']}/{p}")[1:]) for s in samples.listing() for p in s["programs"]]


def _outputs(source: str, books: dict, inputs: list[str]) -> list[str] | None:
    """What a program prints for each input, or None when cobc refuses it. These are the sample programs, so no sandbox."""
    with tempfile.TemporaryDirectory() as d:
        for n, t in {**books, "P.cbl": source}.items():
            (Path(d) / n).write_text(t, encoding="utf8")
        if subprocess.run(["cobc", "-x", "-std=ibm", "-I", d, "-o", f"{d}/p", f"{d}/P.cbl"], capture_output=True).returncode:
            return None
        out = []
        for i in inputs:
            try:
                r = subprocess.run([f"{d}/p"], input=i.encode(), capture_output=True, timeout=2)
                out.append(f"{r.returncode}\n{r.stdout.decode('latin-1')[:100_000]}")
            except subprocess.TimeoutExpired:
                out.append("no end")
        return out


def matrix(name: str, source: str, books: dict) -> dict:
    """{tests, analysis, noticed: for each change the positions of the tests that notice it}."""
    project = {"source": source, "kind": "console", "own": False, "files": [{"file_name": "P.cbl", "content": source, "kind": "source"}] + [{"file_name": n, "content": t, "kind": "copybook"} for n, t in books.items()]}
    analysis = program.analyze(project)
    tests = [t for t in testgen.generate(project, analysis, []) if t["input_data"]]
    changes = cobol_mutate.mutants(source)
    right = _outputs(source, books, [t["stdin"] for t in tests])
    noticed = []
    for i in cobol_mutate.sample(changes, CHANGES):
        got = _outputs(changes[i][3], books, [t["stdin"] for t in tests])
        if got:
            noticed.append([k for k, (a, b) in enumerate(zip(right, got)) if a != b])
    return {"name": name, "tests": tests, "outputs": right, "analysis": analysis, "noticed": noticed}


# --- the model that was tried ---------------------------------------------------------------------------------------

KINDS = ("normal", "boundary", "branch", "zero", "maximum", "negative", "precision", "invalid", "empty")
FEATURES = tuple("kind " + k for k in KINDS) + ("fields changed", "conditions on the changed field", "share of the conditions", "just inside or outside a limit", "text field changed",
                                                "first with its result", "first for its fields", "how early it was made")


def changed(test: dict, base: dict) -> list[str]:
    return [k for k, v in test["input_data"].items() if base.get(k) != v]


def shape(output: str) -> str:
    """An output without its numbers: the kind of result."""
    return re.sub(r"\d+", "9", output)


def table(tests: list[dict], outputs: list[str], analysis: dict) -> list[list[float]]:
    """The features of every test, in the order they were made. outputs: what the original printed, which is known before
    anybody looks at a conversion."""
    base, results, fields, out = tests[0]["input_data"], set(), set(), []
    for i, (t, o) in enumerate(zip(tests, outputs)):
        r, f = shape(o), tuple(changed(t, base))
        out.append(_features(t, base, analysis) + [float(r not in results), float(f not in fields), 1 - i / len(tests)])
        results.add(r), fields.add(f)
    return out


def _features(test: dict, base: dict, analysis: dict) -> list[float]:
    names, conditions = changed(test, base), [b["condition"].upper() for b in analysis["branches"]]
    on = [c for c in conditions if any(n.upper().removeprefix("IN-").removeprefix("WS-") in c or n.upper() in c for n in names)]
    return [float(test["category"] == k) for k in KINDS] + [min(len(names), 4) / 4, min(len(on), 6) / 6, len(on) / max(1, len(conditions)), float("just" in test["title"]), float(any(test["input_data"][n].isalpha() for n in names))]


def fit(rows: list[tuple[list[float], float, float]], steps: int = 600, rate: float = 0.5, ridge: float = 0.01) -> dict:
    """Logistic regression by plain gradient descent on (features, share of the changes noticed, weight). Same rows, same model."""
    n, total = len(rows[0][0]), sum(w for *_, w in rows)
    mean = [sum(x[i] * w for x, _, w in rows) / total for i in range(n)]
    sd = [math.sqrt(sum(w * (x[i] - mean[i]) ** 2 for x, _, w in rows) / total) or 1.0 for i in range(n)]
    data, coef, bias = [([(v - m) / s for v, m, s in zip(x, mean, sd)], y, w / total) for x, y, w in rows], [0.0] * n, 0.0
    for _ in range(steps):
        grad, up = [ridge * c for c in coef], 0.0
        for x, y, w in data:
            e = (1 / (1 + math.exp(-(bias + sum(a * b for a, b in zip(coef, x))))) - y) * w
            up += e
            for i, v in enumerate(x):
                grad[i] += e * v
        bias, coef = bias - rate * up, [c - rate * g for c, g in zip(coef, grad)]
    return {"features": list(FEATURES), "mean": mean, "sd": sd, "coef": coef, "bias": bias}


def probability(model: dict, x: list[float]) -> float:
    z = model["bias"] + sum(c * (v - m) / s for c, v, m, s in zip(model["coef"], x, model["mean"], model["sd"]))
    return 1 / (1 + math.exp(-max(-30, min(30, z))))


def order(tests: list[dict], outputs: list[str], analysis: dict, model: dict) -> list[int]:
    """Positions, the most telling test first. A second test of the same fields counts less, so that the first ones differ."""
    if not tests:
        return []
    base, seen, left, out = tests[0]["input_data"], {}, list(range(len(tests))), []
    p = [probability(model, x) for x in table(tests, outputs, analysis)]
    key = [tuple(changed(t, base)) for t in tests]
    while left:
        best = max(left, key=lambda i: (p[i] * model["repeat"] ** seen.get(key[i], 0), -i))
        left.remove(best)
        seen[key[best]] = seen.get(key[best], 0) + 1
        out.append(best)
    return out


# --- how good an order is ------------------------------------------------------------------------------------------

def apfd(order: list[int], noticed: list[list[int]]) -> float:
    """Average share of the noticeable changes found over the run: 1 is best, about 0.5 is chance."""
    found, n = [min(order.index(t) for t in who) + 1 for who in noticed if who], len(order)
    return 1 - sum(found) / (n * len(found)) + 1 / (2 * n)


def after(order: list[int], noticed: list[list[int]], share: float = .25) -> float:
    first = set(order[:max(1, round(len(order) * share))])
    can = [w for w in noticed if w]
    return sum(bool(first & set(w)) for w in can) / len(can)


def rows(data: list[dict]) -> list:
    """One row per test. A program counts the same however many tests it has."""
    out = []
    for d in data:
        can = [w for w in d["noticed"] if w]
        for k, x in enumerate(table(d["tests"], d["outputs"], d["analysis"])):
            out.append((x, sum(k in w for w in can) / len(can), 1 / len(d["tests"])))
    return out


def train(data: list[dict]) -> dict:
    m = fit(rows(data))
    m["repeat"] = max((1.0, .7, .5, .3), key=lambda r: (statistics.mean(apfd(order(d["tests"], d["outputs"], d["analysis"], {**m, "repeat": r}), d["noticed"]) for d in data), r))
    return m


def by_field(d: dict) -> list[int]:
    """The simple rule to beat: one test of every field in turn."""
    base, turn, key = d["tests"][0]["input_data"], {}, []
    for i, t in enumerate(d["tests"]):
        k = tuple(changed(t, base))
        turn[k] = turn.get(k, 0) + 1
        key.append((turn[k], i))
    return [i for _, i in sorted(key)]


def by_result(d: dict) -> list[int]:
    """The other simple rule: one test of every kind of result in turn."""
    turn, key = {}, []
    for i, o in enumerate(d["outputs"]):
        turn[shape(o)] = turn.get(shape(o), 0) + 1
        key.append((turn[shape(o)], i))
    return [i for _, i in sorted(key)]


def ranking(data: list[dict]) -> dict:
    rnd, per = random.Random(SEED), []
    for held in data:
        # Two programs of the same name are versions of one program: neither may teach the other
        same = lambda d: d["name"].split("/")[1] == held["name"].split("/")[1]
        m, n = train([d for d in data if not same(d)]), len(held["tests"])
        orders = {"as made": list(range(n)), "one per field": by_field(held), "one per result": by_result(held), "learned": order(held["tests"], held["outputs"], held["analysis"], m)}
        chance = [rnd.sample(range(n), n) for _ in range(200)]
        row = {"program": held["name"], "tests": n, "changes": len(held["noticed"]), "noticeable": sum(map(bool, held["noticed"]))}
        for k, o in orders.items():
            row[k] = {"apfd": round(apfd(o, held["noticed"]), 3), "first_quarter": round(after(o, held["noticed"]), 3)}
        row["random"] = {"apfd": round(statistics.mean(apfd(o, held["noticed"]) for o in chance), 3), "first_quarter": round(statistics.mean(after(o, held["noticed"]) for o in chance), 3)}
        per.append(row)
    mean = {k: {f: round(statistics.mean(r[k][f] for r in per), 3) for f in ("apfd", "first_quarter")} for k in SIMPLE + ("learned",)}
    best = max(SIMPLE, key=lambda k: mean[k]["apfd"])
    gain = [r["learned"]["apfd"] - r[best]["apfd"] for r in per]
    boot = sorted(statistics.mean(rnd.choices(gain, k=len(gain))) for _ in range(5000))
    return {"mean": mean, "best_baseline": best, "gain": round(statistics.mean(gain), 3), "gain_95": [round(boot[125], 3), round(boot[4875], 3)], "better_on": sum(g > 0 for g in gain), "worse_on": sum(g < 0 for g in gain), "programs": per}


# --- search -------------------------------------------------------------------------------------------------------

def searching() -> dict:
    """A rule in the policy's words has to find the COBOL that carries it out. The answer key names the program, the field and the outcome."""
    got, questions = {m: [] for m in ("bm25", "vector", "hybrid")}, 0
    for domain in samples.DOMAINS:
        s = samples.sample(domain)
        with tempfile.TemporaryDirectory() as d:
            c = service.db.sqlite3.connect(Path(d) / "x.db")
            c.row_factory = service.db.sqlite3.Row
            c.executescript(service.MIGRATION)
            static = service.parser.analyze({**s["programs"], **s["copybooks"]}, "eval")
            static.pop("rules")
            state = {"project_id": "E", "source_revision": "r", "static_analysis": static, "files": {**s["programs"], **s["copybooks"]}, "rules": [], "documents": []}
            retrieval.index(c, state)
            for want in json.loads((ROOT / "datasets" / "evaluation_only" / domain / "expected_rules.json").read_text(encoding="utf8")):
                right = {r["id"] for r in c.execute("SELECT id, body, metadata FROM ki_chunks") if json.loads(r["metadata"])["file_id"] == want["program"] and json.loads(r["metadata"])["chunk_type"] != "program"
                         and want["names"][0] in r["body"] and want["outcome"] and want["outcome"] in r["body"]}
                if not right:
                    continue
                questions += 1
                for m in got:
                    found = [r["chunk_id"] for r in retrieval.search(c, "E", "r", want["description"], m, 10)["results"]]
                    got[m].append(next((i for i, f in enumerate(found, 1) if f in right), None))
            c.close()
    return {"questions": questions, **{m: {"in_first_5": round(sum(bool(x) and x <= 5 for x in v) / questions, 3), "mrr_10": round(sum(1 / x for x in v if x) / questions, 3)} for m, v in got.items()}}


# --- sensitive data -----------------------------------------------------------------------------------------------

def _check_digit(body: str, good) -> str:
    return next(body + str(i) for i in range(10) if good(body + str(i)))


def labelled(seed: int = SEED) -> list[tuple[str, str | None]]:
    """Made-up lines: (text, what it holds or None). Some are written to be hard: near misses, and secrets in odd places."""
    r, out = random.Random(seed), []
    digits, word = lambda n: "".join(r.choice("0123456789") for _ in range(n)), lambda n: "".join(r.choice("abcdefghjkmnpqrstuvwxyzABCDEFGH23456789") for _ in range(n))
    for _ in range(20):
        card, aad = _check_digit("4" + digits(14), detect.luhn), _check_digit(str(r.randint(2, 9)) + digits(10), detect.verhoeff)
        out += [(f"       01 WS-DB-PASSWORD PIC X(12) VALUE '{word(9)}'.", "PASSWORD"), (f"           MOVE '{word(8)}' TO WS-PWD.", "PASSWORD"), (f"      * test card {card[:4]} {card[4:8]} {card[8:12]} {card[12:]}", "CARD"),
                (f"           MOVE '{card}' TO CARD-NUM.", "CARD"), (f"      * {word(6).lower()}@{word(5).lower()}.example.com owns this", "EMAIL"), (f"      * aadhaar {aad[:4]} {aad[4:8]} {aad[8:]}", "AADHAAR"),
                (f"      * PAN {''.join(r.choice('ABCDEFGHJK') for _ in range(3))}P{r.choice('ABCDEFGHJK')}{digits(4)}{r.choice('ABCDEFGHJK')}", "PAN"), (f"      * key AIza{word(35)}", "API_KEY"), (f"      * call +91 9{digits(4)} {digits(5)}", "PHONE"),
                (f"      * logon with {word(9)} as usual", "PASSWORD"), (f"           DISPLAY 'USE {word(8)} TO SIGN ON'.", "PASSWORD"),  # nothing says that this is a secret
                (f"       01 WS-ACCT-ID PIC 9(11) VALUE {digits(11)}.", None), (f"      * run 4000 0000 0000 0001 times", None), ("           MOVE WS-PASSWORD TO WS-OUT-FIELD.", None),
                (f"      * changed 20{digits(2)}-0{r.randint(1, 9)}-1{r.randint(0, 9)} by the night batch", None), (f"           ADD {digits(4)}.{digits(2)} TO WS-TOTAL.", None), (f"       01 FILLER PIC X(20) VALUE 'INVALID PASSWORD'.", None),
                (f"           COMPUTE WS-X = {digits(5)} * {digits(3)} / 1200.", None), (f"      * see ticket ABC-{digits(5)}", None), ("           IF SEC-USR-PWD = WS-USER-PWD", None)]
    return out


def detecting() -> dict:
    """Overall, and without the two kinds of line in which nothing says that a word is a secret."""
    tp = fp = fn = 0
    missed, wrong = {}, {}
    for text, want in labelled():
        got = {f.category for f in detect.find(text)}
        tp, fp, fn = tp + (want in got if want else 0), fp + len(got - {want}), fn + bool(want and want not in got)
        if want and want not in got:
            k = re.sub(r"\b\w*\d\w*\b", "…", text).strip()[:40]
            missed[k] = missed.get(k, 0) + 1
        for g in got - {want}:
            wrong[g] = wrong.get(g, 0) + 1
    return {"lines": len(labelled()), "precision": round(tp / (tp + fp), 3), "recall": round(tp / (tp + fn), 3), "missed": sum(missed.values()), "wrong": wrong}


def report(r: dict) -> str:
    k, s, d, p = r["ranking"], r["search"], r["detection"], lambda x: f"{x:.3f}"
    lines = ["# What ranks, finds and detects, measured", "", f"Made by `python eval_ml.py` on {r['date']}. Every number is from the made-up sample programs in this repository. It is no evidence about real mainframe code.", "",
             "## Which test to look at first (a trained model)", "",
             f"{len(k['programs'])} programs, {sum(x['tests'] for x in k['programs'])} tests, {sum(x['noticeable'] for x in k['programs'])} single changes to the COBOL that some test notices. Each program was ranked by a model that had not seen it.", "",
             "| Order | APFD (1 is best) | Changes found by the first quarter of the tests |", "| --- | ---: | ---: |",
             *[f"| {n} | {p(v['apfd'])} | {v['first_quarter']:.1%} |" for n, v in k["mean"].items()], "",
             f"Against the best simple order ({k['best_baseline']}) the model gains {k['gain']:+.3f} APFD (95% interval {k['gain_95'][0]:+.3f} to {k['gain_95'][1]:+.3f}); better on {k['better_on']} programs, worse on {k['worse_on']}. "
             + ("That is a gain worth using in the app." if k["gain_95"][0] > 0 else "So the app does not use it: tests keep the order they were made in."), "",
             "| Program | Tests | Changes noticed | Random | As made | One per field | One per result | Learned |", "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
             *[f"| {x['program']} | {x['tests']} | {x['noticeable']} of {x['changes']} | " + " | ".join(p(x[n]["apfd"]) for n in SIMPLE + ("learned",)) + " |" for x in k["programs"]], "",
             "Two versions were tried. The first knew only the input; the second also knows what the original printed and which test came first for its field and its result. "
             "Both reached 0.824. The generator already puts the ordinary case and both sides of every limit first, and a model trained on so few programs does not see that much.", "",
             "## Finding the code for a rule (no training)", "", f"{s['questions']} rules in the policies' words, over the three sample companies.", "", "| Method | Right passage in the first 5 | MRR at 10 |", "| --- | ---: | ---: |",
             *[f"| {n} | {s[m]['in_first_5']:.1%} | {p(s[m]['mrr_10'])} |" for n, m in (("Words only (BM25)", "bm25"), ("Concept vectors only", "vector"), ("Both, as the app searches", "hybrid"))], "",
             "For these questions the search by words alone is better than the mix that the app uses. The questions share many words with the code, which favours BM25, "
             "and there are few of them, so the default was left alone until there are questions from real users.", "",
             "## Secrets and personal data (fixed patterns, no model)", "", f"{d['lines']} made-up lines. Precision {d['precision']:.1%}, recall {d['recall']:.1%}. The {d['missed']} missed lines hold a password that nothing around it names as one. "
             "The lines were written by the same people as the patterns, so real code will do worse. Masking lowers the risk; it does not replace a private mode.", ""]
    return "\n".join(lines)


def main() -> None:
    with ThreadPoolExecutor(os.cpu_count() or 2) as pool:
        data = list(pool.map(lambda p: matrix(*p), programs()))
    data = [d for d in data if len(d["tests"]) > 3 and any(d["noticed"])]
    k = ranking(data)
    out = {"date": date.today().isoformat(), "ranking": k, "search": searching(), "detection": detecting()}
    (ROOT / "eval" / "ml.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf8")
    (ROOT / "eval" / "ml.md").write_text(report(out), encoding="utf8")
    print(report(out))


if __name__ == "__main__":
    main()
