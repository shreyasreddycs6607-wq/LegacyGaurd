"""Business policies in Markdown next to what the COBOL does. Read with rules, not with AI.

A policy starts with lines such as `- Status: proposed` and names its numbers in a table with the columns
Limit, Value and Name in the program. Each number is compared with the fixed value in the source. A policy never
changes the program: a difference waits for an engineer's decision.
"""

import re
from decimal import Decimal, InvalidOperation

from . import meaning

DECISIONS = {
    "preserve": "Keep what the program does",
    "change": "Record an intended change for the migration",
    "clarify": "Ask the business",
}
HEAD = re.compile(r"^-\s*(Policy ID|Version|Effective date|Status|Program)\s*:\s*(.+?)\s*$", re.I | re.M)


def number(text):
    """The number a value stands for, or None: 5,000 and 5000.00 are the same."""
    try:
        return Decimal(text.replace(",", "").replace("%", "").strip())
    except InvalidOperation:
        return None


def parse(content):
    """What a policy says about itself, and its limits: [{label, value, name}]"""
    head = {k.lower().replace(" ", "_"): v for k, v in HEAD.findall(content)}
    title = re.search(r"^#\s+(.+)$", content, re.M)
    limits, inside = [], False
    for line in content.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.strip().startswith("|") else []
        if len(cells) != 3:
            inside = False
        elif [c.lower() for c in cells] == ["limit", "value", "name in the program"]:
            inside = True
        elif inside and not re.fullmatch(r"[-: ]+", cells[0]):
            limits.append(dict(label=cells[0], value=cells[1], name=cells[2].upper()))
    return dict(
        title=title[1].strip() if title else "Policy",
        policy_id=head.get("policy_id", ""),
        version=head.get("version", ""),
        effective_date=head.get("effective_date", ""),
        status=head.get("status", "unknown").lower(),
        program=head.get("program", ""),
        limits=limits,
    )


def _status(policy, value, fixed):
    if not fixed:
        return "INSUFFICIENT_EVIDENCE"
    a, b = number(value), number(fixed["value"])
    if a == b if a is not None and b is not None else value.strip() == fixed["value"]:
        return "MATCHED"
    return "PROPOSED_POLICY_CHANGE" if policy["status"] == "proposed" else "POLICY_CONFLICT"


def compare(state):
    """(checks, undocumented limits). A decision counts only for the values it was made on."""
    fixed = meaning.constants(state["static_analysis"])
    checks, named = [], set()
    for d in state["documents"]:
        p = d.get("policy")
        for n in p["limits"] if p else ():
            c = fixed.get(n["name"])
            named.add(n["name"])
            key = f"{d['name']}:{n['name']}"
            made = state.get("policy_decisions", {}).get(key)
            on = [n["value"], c and c["value"], d["version"]]
            checks.append(
                dict(
                    check_id=key,
                    label=n["label"],
                    name=n["name"],
                    code_value=c and c["value"],
                    code_ref=c
                    and dict(file_id=c["file_name"], file_name=c["file_name"], start_line=c["line"], end_line=c["line"]),
                    policy_value=n["value"],
                    document=d["name"],
                    policy_id=p["policy_id"],
                    policy_version=p["version"],
                    policy_status=p["status"],
                    effective_date=p["effective_date"],
                    status=_status(p, n["value"], c),
                    rule_ids=[r["rule_id"] for r in state["rules"] if any(x["name"] == n["name"] for x in r.get("constants", []))],
                    decision=made if made and made["on"] == on else None,
                )
            )
    used = {x["name"] for r in state["rules"] for x in r.get("constants", [])}
    return checks, [fixed[k] for k in sorted((used & fixed.keys()) - named)]


def document(state, name, content, actor):
    """The policy as an entry of the knowledge base. A proposed one stays out of search until it is approved."""
    p = parse(content)
    programs = [f for f in state["files"] if f.upper().rsplit(".", 1)[0] == p["program"].upper()]
    file = (programs or sorted(state["files"]))[0]
    old = next((d for d in state["documents"] if d.get("name") == name), None)
    if old and old["content"] == content:
        return None
    if old:
        state["documents"].remove(old)
    d = dict(
        id="policy-" + re.sub(r"[^\w-]", "-", name),
        name=name,
        version=old["version"] + 1 if old else 1,
        document_type="policy",
        content=content,
        policy=p,
        reviewer_id=actor,
        approval_status="approved" if p["status"] == "approved" else "pending",
        source_refs=[dict(file_id=file, file_name=file, start_line=1, end_line=max(1, len(state["files"][file].splitlines())))],
    )
    state["documents"].append(d)
    return d


def decide(state, check_id, decision, reason, actor, at):
    """Record what an engineer decided about one difference."""
    check = next((c for c in compare(state)[0] if c["check_id"] == check_id), None)
    if not check or check["status"] not in ("POLICY_CONFLICT", "PROPOSED_POLICY_CHANGE"):
        raise ValueError("There is no such difference to decide on.")
    d = next(d for d in state["documents"] if d.get("name") == check["document"])
    made = dict(decision=decision, reason=reason, reviewer_id=actor, at=at, on=[check["policy_value"], check["code_value"], d["version"]])
    state.setdefault("policy_decisions", {})[check_id] = made
    return dict(id=check_id, version=d["version"], explanation=reason, **made)
