"""What a rule means beyond its own lines: the fixed values it uses, the conditions on the way to it, its kind. No AI.

A limit often stands in a copybook, so a rule that reads CREDIT-SCORE < MIN-CREDIT-SCORE says nothing until the 700 is
found. A field counts as fixed only when it has a VALUE and no statement writes to it.
"""

import re

WORD = re.compile(r"[A-Z0-9][A-Z0-9-]*")
QUOTED = re.compile(r"\"[^\"]*\"|'[^']*'")


def words(text):
    """The names in a piece of COBOL, without what stands in quotes."""
    return set(WORD.findall(QUOTED.sub(" ", text.upper())))


def constants(static):
    """{name: {name, value, file_name, line}} for every field with a VALUE that nothing writes to."""
    nodes = {n["id"]: n for n in static["nodes"]}
    written = {
        nodes[e["target"]]["name"]
        for e in static["dependencies"]
        if e["relation"] == "WRITES" and e["target"] in nodes
    }
    for n in static["nodes"]:  # MOVE A TO B C writes to C as well
        if n["kind"] == "statement" and (m := re.match(r"MOVE\s.+?\sTO\s+(.+)", n["name"], re.I | re.S)):
            written |= words(m[1])
    out, twice = {}, set()
    for n in static["nodes"]:
        if n["kind"] != "variable" or not n["value"] or n["data_type"] in ("condition", "group"):
            continue
        name, ref = n["name"], n["source_refs"][0]
        if name in written or name == "FILLER":
            continue
        value = n["value"].strip().strip("'\"")
        if name in out and out[name]["value"] != value:
            twice.add(name)  # two programs use the name for different values: say nothing
        out[name] = dict(name=name, value=value, file_name=ref["file_name"], line=ref["start_line"])
    return {k: v for k, v in out.items() if k not in twice}


def text(rule):
    """Everything a rule says, with the conditions around it."""
    around = [g["condition"] + " " + g["arm"] for g in rule.get("guards", []) + rule.get("callers", [])]
    return "\n".join([rule["condition"], rule["action"], rule["else_action"], *around])


def category(rule):
    act = rule["action"].upper()
    if not rule["condition"]:
        if re.search(r"FUNCTION\s+NUMVAL", act):
            return "input conversion"
        return "calculation"
    if re.search(r"\b(COMPUTE|ADD|SUBTRACT|MULTIPLY|DIVIDE)\b", act + rule["else_action"].upper()):
        return "decision with calculation"
    return "decision"


def _callers(static, rules):
    """{(file, paragraph): conditions of the one place that performs it}. With several places nothing is said."""
    nodes = {n["id"]: n for n in static["nodes"]}
    places = {}
    for e in static["dependencies"]:
        if e["relation"] == "PERFORMS" and e["target"] in nodes:
            places.setdefault(e["target"], []).append((e["source"], e["source_refs"][0]["start_line"]))
    decisions = [r for r in rules if r["condition"]]
    out = {}

    def around(target, seen=()):
        if len(places.get(target, [])) != 1 or target in seen:
            return []
        source, line = places[target][0]
        file = nodes[source]["source_refs"][0]["file_id"]
        here = [
            dict(condition=r["condition"], arm=a["label"], paragraph=r["business_process"])
            for r in decisions
            if r["source_refs"][0]["file_id"] == file
            for a in r["arms"]
            if a["start_line"] and a["start_line"] <= line <= a["end_line"]
        ]
        return around(source, (*seen, target)) + here

    for k in places:
        n = nodes[k]
        out[(n["source_refs"][0]["file_id"], n["name"])] = around(k)
    return out


def _own(part):
    """An action without the decisions nested in it; those are rules of their own."""
    return re.split(r"(?m)^(?:IF|EVALUATE)\b", part)[0]


def add(static, rules):
    """Put `callers`, `constants` and `category` on each rule."""
    fixed = constants(static)
    callers = _callers(static, rules)
    for r in rules:
        r["callers"] = callers.get((r["source_refs"][0]["file_id"], r["business_process"]), [])
        used = words(" ".join([r["condition"], _own(r["action"]), _own(r["else_action"])]))
        r["constants"] = [fixed[k] for k in sorted(used & fixed.keys())]
        r["category"] = category(r)
    return rules
