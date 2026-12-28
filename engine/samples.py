"""The three made-up companies in datasets/enterprise_samples: real COBOL, copybooks and policies.

They go through the same analysis as an upload. Nothing here reads datasets/evaluation_only, where the answers are.
"""
import json
import re
from functools import cache

from engine.knowledge import policies, service
from runner.paths import ROOT

HOME = ROOT / "datasets" / "enterprise_samples"
SCORES = ROOT / "eval" / "business_rules.json"
DOMAINS = ("banking", "payroll", "insurance")


def project_id(domain: str) -> str:
    return "SAMPLE-" + domain.upper()


def _read(domain: str, folder: str) -> dict[str, str]:
    if domain not in DOMAINS:
        raise KeyError(domain)
    return {f.name: f.read_text(encoding="utf8").replace("\r\n", "\n") for f in sorted((HOME / domain / folder).iterdir())}


@cache
def sample(domain: str) -> dict:
    """Everything of one company: programs, copybooks, documents, revisions and what the manifest says."""
    out = {k: _read(domain, k) for k in ("programs", "copybooks", "documents", "revisions")}
    return {**json.loads((HOME / domain / "manifest.json").read_text(encoding="utf8")), "domain": domain, **out,
            "tests": json.loads((HOME / domain / "test_data" / "test_suite.json").read_text(encoding="utf8"))}


def copybooks_of(source: str, books: dict[str, str]) -> dict[str, str]:
    """The copybooks a program names."""
    names = {n.upper() for n in re.findall(r"^\s+COPY\s+([\w-]+)", source, re.I | re.M)}
    return {k: v for k, v in books.items() if k.rsplit(".", 1)[0].upper() in names}


def program(name: str) -> tuple[str, str, dict[str, str]]:
    """(file name, source, its copybooks) of "banking/WITHDRAW", a program that runs on its own."""
    domain, _, mid = name.partition("/")
    s = sample(domain)
    if f"{mid}.cbl" not in s["programs"] or mid == s["main_program"]:
        raise KeyError(name)
    source = s["programs"][f"{mid}.cbl"]
    return f"{mid}.cbl", source, copybooks_of(source, s["copybooks"])


def listing() -> list[dict]:
    """The companies with counts from their files, and the last measured score of the rule extraction."""
    scores = json.loads(SCORES.read_text(encoding="utf8"))["domains"] if SCORES.is_file() else {}
    return [{"domain": d, "project_id": project_id(d), **{k: s[k] for k in ("title", "company", "notice")}, "counts": {k: len(s[k]) for k in ("programs", "copybooks", "documents", "revisions", "tests")},
             "programs": [p[:-4] for p in s["programs"] if p[:-4] != s["main_program"]], "score": scores.get(d)} for d in DOMAINS for s in [sample(d)]]


def load(domain: str, actor: str, revisions: bool = False) -> str:
    """Analyze the company as an upload would be, and add its policies. Loading it again keeps every review."""
    s, pid = sample(domain), project_id(domain)
    service.analyze(pid, {**s["programs"], **s["copybooks"]}, actor)
    with service.session(True) as c:
        state = service.read(c, pid)
        for name, text in {**s["documents"], **(s["revisions"] if revisions else {})}.items():
            if d := policies.document(state, name, text, actor):
                service.event(c, state, "KNOWLEDGE_UPDATED", actor, None, d, "knowledge")
        service.save(c, state)
    return pid
