"""Finds secrets and personal data in text by fixed patterns and check digits, and masks them. No model is used.

Finding nothing does not mean that a text is public. A finding never holds the value itself, only where it stands.
"""
import re
from functools import lru_cache
from typing import NamedTuple

from runner.paths import SAMPLES

SECRET = "secret"


class Finding(NamedTuple):
    category: str     # the word in the placeholder: PASSWORD, CARD, EMAIL ...
    severity: str     # secret or personal
    confidence: str   # high: a fixed form or a check digit. medium: the name beside it says so
    start: int
    end: int
    line: int


def luhn(digits: str) -> bool:
    total = 0
    for i, d in enumerate(reversed(digits)):
        n = int(d) * (1 + i % 2)
        total += n - 9 if n > 9 else n
    return total % 10 == 0


_D = [[0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 2, 3, 4, 0, 6, 7, 8, 9, 5], [2, 3, 4, 0, 1, 7, 8, 9, 5, 6], [3, 4, 0, 1, 2, 8, 9, 5, 6, 7], [4, 0, 1, 2, 3, 9, 5, 6, 7, 8],
      [5, 9, 8, 7, 6, 0, 4, 3, 2, 1], [6, 5, 9, 8, 7, 1, 0, 4, 3, 2], [7, 6, 5, 9, 8, 2, 1, 0, 4, 3], [8, 7, 6, 5, 9, 3, 2, 1, 0, 4], [9, 8, 7, 6, 5, 4, 3, 2, 1, 0]]
_P = [[0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 5, 7, 6, 2, 8, 3, 0, 9, 4], [5, 8, 0, 3, 7, 9, 6, 1, 4, 2], [8, 9, 1, 6, 0, 4, 3, 5, 2, 7],
      [9, 4, 5, 3, 1, 2, 6, 8, 7, 0], [4, 2, 8, 6, 5, 7, 3, 9, 0, 1], [2, 7, 9, 3, 8, 0, 6, 4, 1, 5], [7, 0, 4, 6, 9, 1, 3, 2, 5, 8]]


def verhoeff(digits: str) -> bool:
    """The check digit of an Aadhaar number."""
    c = 0
    for i, d in enumerate(reversed(digits)):
        c = _D[c][_P[i % 8][int(d)]]
    return c == 0


def _card(m) -> bool:
    d = re.sub(r"\D", "", m[0])
    return 13 <= len(d) <= 19 and d[0] in "3456" and len(set(d)) > 2 and luhn(d)


def _aadhaar(m) -> bool:
    d = re.sub(r"\D", "", m[0])
    return d[0] not in "01" and len(set(d)) > 2 and verhoeff(d)


_SEP = r"(?<![\w.+-])"
# (category, severity, confidence, pattern, check). A group named v is the value; without one the whole match is.
RULES = [
    ("PRIVATE_KEY", SECRET, "high", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)"), None),
    ("API_KEY", SECRET, "high", re.compile(r"\b(?:AIza[\w-]{35}|AQ\.[\w-]{30,}|sk-[\w-]{20,}|gh[pousr]_\w{30,}|github_pat_\w{30,}|AKIA[0-9A-Z]{16}|xox[abpr]-[\w-]{10,}|glpat-[\w-]{20,})"), None),
    ("TOKEN", SECRET, "high", re.compile(r"\beyJ[\w-]{10,}\.[\w-]{10,}\.[\w-]{5,}"), None),
    ("CONNECTION", SECRET, "high", re.compile(r"\b[a-z][a-z0-9+]{1,20}://[^\s:/'\"]+:(?P<v>[^\s@/'\"]+)@", re.I), None),
    ("PASSWORD", SECRET, "medium", re.compile(
        r"\b[\w-]*(?:PASSWORD|PASSWD|PASSCODE|PWD|SECRET|API-?_?KEY|ACCESS-?_?KEY|AUTH-?_?TOKEN)[\w-]*\b(?:\s+PIC(?:TURE)?\s+(?:IS\s+)?[\w()]+\s+VALUE(?:\s+IS)?|\s+VALUE(?:\s+IS)?|\s*[:=]|\s+TO)?\s*(['\"])(?P<v>[^'\"\n]{4,})\1", re.I), None),
    ("PASSWORD", SECRET, "medium", re.compile(r"\bMOVE\s+(['\"])(?P<v>[^'\"\n]{4,})\1\s+TO\s+[\w-]*(?:PASSWORD|PASSWD|PWD|SECRET|API-KEY|TOKEN)", re.I), None),
    ("PASSWORD", SECRET, "medium", re.compile(r"\b(?:password|passwd|pwd|api[_-]?key|secret)\s*[:=]\s*(?P<v>[^\s'\",;]{6,})", re.I), None),
    ("EMAIL", "personal", "high", re.compile(_SEP + r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b"), None),
    ("CARD", "personal", "high", re.compile(r"(?<![\d.-])\d(?:[ -]?\d){12,18}(?![\d-])"), _card),
    ("AADHAAR", "personal", "high", re.compile(r"(?<![\d.-])(?<!\d )\d{4}([ -]?)\d{4}\1\d{4}(?![ -]?\d)"), _aadhaar),
    ("PAN", "personal", "high", re.compile(r"\b[A-Z]{3}[ABCFGHLJPT][A-Z]\d{4}[A-Z]\b"), None),
    ("SSN", "personal", "high", re.compile(r"(?<![\d-])(?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4}(?![\d-])"), None),
    ("IBAN", "personal", "high", re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b"), lambda m: int("".join(str(int(c, 36)) for c in m[0][4:] + m[0][:4])) % 97 == 1),
    ("PHONE", "personal", "medium", re.compile(r"(?<![\w.])(?:\+\d{1,3}[ -]?\d{4,5}[ -]?\d{5,6}|\(\d{3}\) ?\d{3}-\d{4})(?![\w-])"), None),
    ("ACCOUNT", "personal", "medium", re.compile(r"\b(?:account|acct|customer|employee|policy)\s*(?:number|no\.?|num|id)\s*(?:is\s+|[:=#]\s*)(?P<v>\d{6,18})\b", re.I), None),
]
PLACEHOLDER = re.compile(r"\[([A-Z_]+)_(\d{3})\]")


@lru_cache(maxsize=1)
def _published() -> frozenset[str]:
    """What looks sensitive in the CardDemo sample, which is made up and published. Masking it would only hide the demo's data."""
    out = set()
    for f in SAMPLES.rglob("*"):
        if f.is_file() and f.stat().st_size < 5_000_000:
            text = f.read_text(encoding="latin-1")
            out.update(text[x.start:x.end] for x in _scan(text))
    return frozenset(out)


def _scan(text: str) -> list[Finding]:
    found, taken = [], []
    for category, severity, confidence, pattern, check in RULES:
        for m in pattern.finditer(text):
            if check and not check(m):
                continue
            a, b = m.span("v") if "v" in pattern.groupindex else m.span()
            if PLACEHOLDER.fullmatch(text[a:b]) or any(a < y and x < b for x, y in taken):
                continue
            taken.append((a, b))
            found.append(Finding(category, severity, confidence, a, b, text.count("\n", 0, a) + 1))
    return sorted(found, key=lambda f: f.start)


def find(text: str) -> list[Finding]:
    return [f for f in _scan(text) if text[f.start:f.end] not in _published()]


def mask(text: str) -> tuple[str, dict[str, str]]:
    """(the text with placeholders, placeholder -> value). The same value gets the same placeholder. Keep the map in memory only."""
    by_value, count, out, at = {}, {}, [], 0
    used = {m[0] for m in PLACEHOLDER.finditer(text)}  # a placeholder that stands in the text already is not ours
    for f in find(text):
        v = text[f.start:f.end]
        while v not in by_value:
            count[f.category] = count.get(f.category, 0) + 1
            name = f"[{f.category}_{count[f.category]:03d}]"
            if name not in used:
                by_value[v] = name
        out += [text[at:f.start], by_value[v]]
        at = f.end
    return "".join(out) + text[at:], {p: v for v, p in by_value.items()}


def unmask(reply, values: dict[str, str]):
    """Put the values back into a model's answer, so that converted code holds what the original held."""
    if isinstance(reply, str):
        return PLACEHOLDER.sub(lambda m: values.get(m[0], m[0]), reply)
    if isinstance(reply, list):
        return [unmask(x, values) for x in reply]
    return {k: unmask(v, values) for k, v in reply.items()} if isinstance(reply, dict) else reply


CLASSES = ("public", "unknown", "confidential", "restricted")  # from the least to the most sensitive
MARKED = re.compile(r"\b(?:company\s+confidential|confidential|proprietary|internal\s+use\s+only|trade\s+secret|do\s+not\s+distribute)\b", re.I)


def classify(files: dict[str, str]) -> dict:
    """{classification, reason, findings}: a suggestion for a person to confirm. It never answers public by itself."""
    findings = [{"file_name": n, "line": f.line, "category": f.category, "severity": f.severity, "confidence": f.confidence} for n, t in files.items() for f in find(t)]
    marked = next((f"{n} line {t.count(chr(10), 0, m.start()) + 1}" for n, t in files.items() if (m := MARKED.search(t))), None)
    if findings:
        what = ", ".join(sorted({f["category"].replace("_", " ").lower() for f in findings}))
        return {"classification": "restricted", "reason": f"Looks like it holds: {what}.", "findings": findings}
    if marked:
        return {"classification": "confidential", "reason": f"A comment marks it as confidential ({marked}).", "findings": []}
    return {"classification": "unknown", "reason": "No secrets or personal data were found. That does not make it public.", "findings": []}
