"""How well the rule extraction does on the three sample companies, against an answer key written from their policies.

    python eval_rules.py        writes eval/business_rules.json and eval/business_rules.md

The key is in datasets/evaluation_only; only this file and the tests read it. An expected rule counts as found when one
extracted rule of the right program names its fields, resolves its limit to the right number, uses its comparison or
arithmetic, and shows its outcome, with the conditions around it. Reading typed input into a number is not a business
rule and is left out of the count.
"""
import json
import re

from engine import samples
from engine.knowledge import meaning, parser, policies
from runner.paths import ROOT

KEY = ROOT / "datasets" / "evaluation_only"


def extracted(domain: str) -> tuple[dict, list[dict]]:
    s = samples.sample(domain)
    static = parser.analyze({**s["programs"], **s["copybooks"]}, "eval")
    return static, meaning.add(static, static.pop("rules"))


def shows(rule: dict, want: dict) -> bool:
    """Whether one extracted rule is the expected one."""
    own, everything = "\n".join([rule["condition"], rule["action"], rule["else_action"]]), meaning.text(rule)
    names = meaning.words(everything)
    if rule["source_refs"][0]["file_id"] != want["program"] or not set(w for w in want["names"] if not w.isdigit()) <= names | set(re.findall(r"\b[A-Z]+\b", everything)):
        return False
    if want["names"][0] not in meaning.words(own) or any(w.isdigit() and w not in everything for w in want["names"]):
        return False
    if want["expected_value"] and policies.number(want["expected_value"]) not in [policies.number(c["value"]) for c in rule["constants"]]:
        return False
    if want["operator"] and not re.search(rf"(?<![<>]){re.escape(want['operator'])}(?!=)" if want["operator"] in "<>=" else re.escape(want["operator"]), own):
        return False
    return want["outcome"] in own


def score(domain: str) -> dict:
    static, rules = extracted(domain)
    business = [r for r in rules if r["category"] != "input conversion"]
    key = json.loads((KEY / domain / "expected_rules.json").read_text(encoding="utf8"))
    found = {w["expected_rule_id"]: [r["rule_id"] for r in business if shows(r, w)] for w in key}
    right = {i for ids in found.values() for i in ids}
    hits, missing = sum(map(bool, found.values())), [f"{w['expected_rule_id']} {w['description']}" for w in key if not found[w["expected_rule_id"]]]
    precision, recall = len(right) / len(business) if business else None, hits / len(key)
    return {"expected": len(key), "found": hits, "extracted": len(business), "supported": len(right), "input_conversions": len(rules) - len(business),
            "precision": round(precision, 3) if precision is not None else None, "recall": round(recall, 3), "f1": round(2 * precision * recall / (precision + recall), 3) if precision and recall else None,
            "missing": missing, "extra": [f"{r['rule_id']} {r['source_refs'][0]['file_id']} L{r['source_refs'][0]['start_line']}: {' '.join((r['condition'] or r['action']).split())[:90]}" for r in business if r["rule_id"] not in right],
            "conflicts": conflicts(domain, static, rules)}


def conflicts(domain: str, static: dict, rules: list[dict]) -> dict:
    """The planted differences between policy and code: how many were found, and how many others were reported."""
    s = samples.sample(domain)
    state = {"static_analysis": static, "rules": rules, "files": {**s["programs"], **s["copybooks"]}, "documents": []}
    for name, text in {**s["documents"], **s["revisions"]}.items():
        policies.document(state, name, text, "eval")
    told = {(c["name"], policies.number(c["code_value"] or ""), policies.number(c["policy_value"]), c["status"]) for c in policies.compare(state)[0] if c["status"] != "MATCHED"}
    planted = {(c["name"], policies.number(c["code"]), policies.number(c["policy"]), c["status"]) for c in json.loads((KEY / domain / "expected_conflicts.json").read_text(encoding="utf8"))}
    return {"planted": len(planted), "found": len(planted & told), "false_alarms": len(told - planted)}


def report(domains: dict) -> str:
    pct = lambda x: "n/a" if x is None else f"{100 * x:.0f}%"
    out = ["# Rule extraction on the three sample companies", "", "Measured by `python eval_rules.py` against an answer key written from the policies. These are small, tidy programs made for this",
           "project, and the programs, the policies and the key have the same author. The numbers say nothing about other programs.", "", "| Company | Expected rules found | Extracted rules in the key | F1 | Policy differences found | False alarms |", "| --- | --- | --- | --- | --- | --- |"]
    for d, s in domains.items():
        c = s["conflicts"]
        out.append(f"| {d} | {s['found']} of {s['expected']} ({pct(s['recall'])}) | {s['supported']} of {s['extracted']} ({pct(s['precision'])}) | {s['f1']} | {c['found']} of {c['planted']} | {c['false_alarms']} |")
    for d, s in domains.items():
        out += ["", f"## {d}", "", "Not found:", "", *([f"- {m}" for m in s["missing"]] or ["- nothing"]), "", "Extracted, but not in the key:", "", *([f"- {m}" for m in s["extra"]] or ["- nothing"])]
    return "\n".join(out) + "\n"


def main() -> dict:
    domains = {d: score(d) for d in samples.DOMAINS}
    (ROOT / "eval" / "business_rules.json").write_text(json.dumps({"domains": domains}, indent=1) + "\n", encoding="utf8", newline="\n")
    (ROOT / "eval" / "business_rules.md").write_text(report(domains), encoding="utf8", newline="\n")
    return domains


if __name__ == "__main__":
    main()
    print((ROOT / "eval" / "business_rules.md").read_text(encoding="utf8"))
