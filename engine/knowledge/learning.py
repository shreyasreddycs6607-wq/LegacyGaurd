"""Offline, explicit labels only. python -m engine.knowledge.learning labels.json model.json"""

import json
import math
import os
import sys
from collections import Counter
from pathlib import Path

from .retrieval import digest, terms

DOMAINS = {
    "Banking": "bank account balance withdrawal deposit interest acct credit debit loan",
    "Payroll": "payroll salary employee wages payslip deductions",
    "Insurance": "insurance policy premium claim insured deductible",
    "Inventory": "inventory stock quantity sku warehouse reorder",
    "Billing": "billing invoice bill payment charges",
    "General enterprise": "department vendor organisation company enterprise",
}


def fit(rows):
    labels = sorted({r["domain"] for r in rows})
    if len(labels) < 2 or not set(labels) <= DOMAINS.keys():
        raise ValueError("Need at least two supported domain classes")
    df = Counter()
    weights = {l: Counter() for l in labels}
    for r in rows:
        df.update(set(terms(r["text"])))
    idf = {t: 1 + math.log((len(rows) + 1) / (n + 1)) for t, n in df.items()}
    for r in rows:
        weights[r["domain"]].update(
            {t: math.log1p(n) * idf[t] for t, n in Counter(terms(r["text"])).items()}
        )
    return dict(version=digest(json.dumps(rows, sort_keys=True))[:16], idf=idf, weights=weights)


def classify(text, model=None):
    tf = Counter(terms(text))
    if model:
        v = {t: math.log1p(n) * model["idf"].get(t, 0) for t, n in tf.items()}
        scores = {
            l: sum(v.get(t, 0) * w for t, w in vec.items())
            / (math.sqrt(sum(w * w for w in vec.values())) or 1)
            for l, vec in model["weights"].items()
        }
        method, version = "TF-IDF nearest centroid", model["version"]
    else:
        scores = {l: len(set(s.split()) & tf.keys()) for l, s in DOMAINS.items()}
        method, version = "keyword heuristic", "1"
    best = [l for l, s in scores.items() if s and s == max(scores.values())]
    return dict(label=best[0] if len(best) == 1 else "Unknown", method=method, model_version=version)


def domain(files, metrics):
    text = "\n".join(files.values()) + " " + " ".join(k for k, n in metrics.items() if n)
    try:
        path = os.getenv("LG_DOMAIN_MODEL")
        return classify(text, json.loads(Path(path).read_text()) if path else None)
    except (OSError, ValueError, AttributeError, KeyError, TypeError):
        return dict(classify(text), warning="Domain model unavailable")


def train(rows):
    if not rows or any(
        r.get("verified") is not True or not r["project_id"] or not r["text"] for r in rows
    ):
        raise ValueError("Only explicitly verified project labels are allowed")
    projects = sorted({r["project_id"] for r in rows})
    if len(projects) < 3:
        raise ValueError("Need three projects for holdout")
    hold = set(projects[::5])
    model = fit([r for r in rows if r["project_id"] not in hold])
    pairs = [(r["domain"], classify(r["text"], model)["label"]) for r in rows if r["project_id"] in hold]
    labels = set(sum(([a, b] for a, b in pairs), []))
    f1 = sum(2 * pairs.count((l, l)) / sum((a == l) + (b == l) for a, b in pairs) for l in labels) / len(
        labels
    )
    return dict(fit(rows), evaluation=dict(macro_f1=f1, held_out=sorted(hold), examples=len(pairs)))


def risk(a, failures=0, conversions=0):
    metrics = dict(
        a["metrics"],
        missing=len(a["unresolved_dependencies"]),
        parity_failures=failures,
        conversion_failures=conversions,
        unsupported=len(a["unsupported_constructs"]),
    )
    factors = {
        k: min(cap, round(metrics[k] * weight, 1))
        for k, weight, cap in [
            ("loc", 0.01, 10),
            ("complexity", 1, 15),
            ("max_depth", 2, 10),
            ("goto", 4, 12),
            ("calls", 2, 8),
            ("missing", 10, 30),
            ("copybooks", 1, 5),
            ("database", 4, 12),
            ("file_operations", 1, 10),
            ("arithmetic", 1, 10),
            ("parity_failures", 10, 30),
            ("conversion_failures", 8, 24),
            ("unsupported", 4, 12),
        ]
        if metrics[k]
    }
    score = min(100, round(sum(factors.values()), 1))
    level = "high" if score >= 50 else "medium" if score >= 20 else "low"
    return dict(
        level=level,
        score=score,
        factors=factors,
        method="capped additive heuristic",
        model_version="1",
        review_priority=level,
        explanation="Points for observed factors, capped at 100. Missing history contributes zero.",
    )


if __name__ == "__main__":
    Path(sys.argv[2]).write_text(json.dumps(train(json.loads(Path(sys.argv[1]).read_text()))))
