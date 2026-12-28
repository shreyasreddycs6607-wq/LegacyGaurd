"""Deterministic map of paragraphs, branches (IF / EVALUATE / READ INVALID KEY / AT END)
and file definitions in a fixed-format COBOL program. No AI here."""
import re
from functools import cache

from runner.paths import FILES, SOURCE


def code_lines(text: str) -> list[tuple[int, str]]:
    """(line number, code in columns 8-72) for every non-comment, non-blank line."""
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        line = line.rstrip("\r")
        if len(line) < 8 or line[6] in "*/":
            continue
        code = line[7:72].rstrip()
        if code.strip():
            out.append((n, code))
    return out


def _proc_start(lines):
    for i, (_, c) in enumerate(lines):
        if c.strip().upper().startswith("PROCEDURE DIVISION"):
            return i
    raise ValueError("no PROCEDURE DIVISION")


def paragraphs(text: str) -> list[dict]:
    lines = code_lines(text)
    start = _proc_start(lines)
    paras = []
    for idx in range(start + 1, len(lines)):
        n, c = lines[idx]
        # Area A (column 8) name ending in a period, single word.
        alone = re.fullmatch(r"[\w-]+", c.strip()) and idx + 1 < len(lines) and lines[idx + 1][1].strip() == "."  # its period is a line below
        if not c.startswith(" ") and (alone or re.fullmatch(r"[\w-]+\.", c.strip())):
            if paras:
                paras[-1]["end"] = lines[idx - 1][0]
            paras.append({"name": c.strip().rstrip(".").upper(), "start": n, "end": None})
    if paras:
        paras[-1]["end"] = lines[-1][0]
    return paras


def branches(text: str) -> list[dict]:
    lines = code_lines(text)
    start = _proc_start(lines)
    body = lines[start + 1:]
    found = []   # finished branches
    stack = []   # open IF / EVALUATE / READ: {"b": branch, "arm": current arm or None}
    pending_read = None  # (line, text) of a READ that may get INVALID KEY / AT END arms
    searching = False    # inside a SEARCH: its WHEN and AT END are not arms of an EVALUATE or READ

    def open_arm(entry, arm_id, first_line):
        entry["arm"] = {"id": arm_id, "start": first_line, "end": None, "_lines": []}
        entry["b"]["arms"].append(entry["arm"])

    def close_entry(entry):
        b = entry["b"]
        for arm in b["arms"]:
            ls = arm.pop("_lines")
            arm["start"], arm["end"] = (ls[0], ls[-1]) if ls else (None, None)
        if b["kind"] == "IF" and len(b["arms"]) == 1:
            b["arms"].append({"id": f"{b['id']}.else", "start": None, "end": None})
        if b["kind"] == "EVALUATE" and not any(a["id"].endswith(".other") for a in b["arms"]):
            b["arms"].append({"id": f"{b['id']}.other", "start": None, "end": None})
        if b["kind"] == "READ" and len(b["arms"]) == 1:
            other = ".found" if b["arms"][0]["id"].endswith(".notfound") else ".notend"
            b["arms"].append({"id": b["id"] + other, "start": None, "end": None})
        found.append(b)

    def new_branch(kind, line, cond):
        b = {"id": None, "kind": kind, "line": line, "condition": cond, "arms": []}
        b["id"] = f"B{len(found) + len(stack) + 1:02d}"  # renumbered by line below
        entry = {"b": b, "arm": None}
        stack.append(entry)
        return entry

    def add_line(n):
        for e in stack:
            if e["arm"] is not None:
                e["arm"]["_lines"].append(n)

    i = 0
    while i < len(body):
        n, raw = body[i]
        c = raw.strip()
        u = c.upper()
        i += 1
        if not raw.startswith(" ") and re.fullmatch(r"[\w-]+\.", c):
            while stack:  # a new paragraph ends any open scope
                close_entry(stack.pop())
            pending_read = None
            continue

        searching = (searching or u.startswith("SEARCH ")) and not u.startswith("END-SEARCH")
        if searching and re.match(r"^(WHEN|AT\s+END)\b", u):
            add_line(n)
            continue
        searching = searching and not u.endswith(".")

        if pending_read and re.match(r"^(NOT\s+)?(INVALID\s+KEY|AT\s+END)\b", u):
            rl, rtext = pending_read
            pending_read = None
            e = new_branch("READ", rl, rtext)
            _read_arm(e, u, n, open_arm)
            continue
        if stack and stack[-1]["b"]["kind"] == "READ" and re.match(r"^(NOT\s+)?(INVALID\s+KEY|AT\s+END)\b", u):
            _read_arm(stack[-1], u, n, open_arm)
            continue
        if u.startswith("END-READ"):
            pending_read = None
            if stack and stack[-1]["b"]["kind"] == "READ":
                close_entry(stack.pop())
            _period(u, stack, close_entry)
            continue
        if u.startswith("READ "):
            add_line(n)
            pending_read = (n, c.rstrip("."))
            if u.endswith("."):
                pending_read = None
            continue
        if pending_read and u.startswith("KEY IS"):
            add_line(n)
            continue
        pending_read = None

        if u.startswith("IF "):
            add_line(n)
            cond = c[3:].strip()
            while i < len(body) and re.match(r"^(OR|AND)\b", body[i][1].strip().upper()):
                cond += " " + body[i][1].strip()
                add_line(body[i][0])
                i += 1
            e = new_branch("IF", n, cond)
            open_arm(e, f"{e['b']['id']}.then", None)
            continue
        if u == "ELSE" or u.startswith("ELSE "):
            e = _innermost(stack, "IF")
            open_arm(e, f"{e['b']['id']}.else", None)
            continue
        if u.startswith("END-IF"):
            close_entry(_pop(stack, "IF"))
            _period(u, stack, close_entry)
            continue
        if u.startswith("EVALUATE "):
            add_line(n)
            new_branch("EVALUATE", n, c[9:].strip())
            continue
        if u.startswith("WHEN "):
            e = _innermost(stack, "EVALUATE")
            if e["arm"] is not None and not e["arm"]["_lines"] and not e["arm"]["id"].endswith(".other") \
                    and not u.startswith("WHEN OTHER"):
                e["arm"]["when"] += ", " + c[5:].strip()  # WHEN a WHEN b: one arm, reached by either value
                continue
            k = len(e["b"]["arms"]) + 1
            arm_id = f"{e['b']['id']}.other" if u.startswith("WHEN OTHER") else f"{e['b']['id']}.w{k}"
            open_arm(e, arm_id, None)
            e["arm"]["when"] = c[5:].strip()
            continue
        if u.startswith("END-EVALUATE"):
            close_entry(_pop(stack, "EVALUATE"))
            _period(u, stack, close_entry)
            continue
        add_line(n)
        _period(u, stack, close_entry)
    while stack:
        close_entry(stack.pop())

    found.sort(key=lambda b: b["line"])
    for k, b in enumerate(found, 1):
        old, new = b["id"], f"B{k:02d}"
        b["id"] = new
        for a in b["arms"]:
            a["id"] = new + a["id"][len(old):]
    return found


def mark_dead_arms(text: str, found: list[dict]) -> list[dict]:
    """Put "dead": <why> on an ELSE that can never run: the loop runs UNTIL X = 'Y', its first statement is IF X = 'N',
    and X only ever holds 'Y' or 'N'. Anything less certain (X inside a group, or set any other way) is not marked."""
    lines = [(n, re.sub(r"\s+", " ", c.strip().upper())) for n, c in code_lines(text)]
    for i in range(1, len(lines)):
        loop = re.fullmatch(r"PERFORM UNTIL ([\w-]+) = 'Y'", lines[i - 1][1])
        if not loop or lines[i][1] != f"IF {loop[1]} = 'N'":
            continue
        x = re.escape(loop[1])
        known = rf"(01|77) {x} PIC X(\(0*1\))? VALUE '[YN]'\.|MOVE '[YN]' TO {x}\.?|(IF|PERFORM UNTIL) {x} = '[YN]'"
        if not all(re.fullmatch(known, c) for _, c in lines if re.search(rf"(?<![\w-]){x}(?![\w-])", c)):
            continue
        b = next((b for b in found if b["kind"] == "IF" and b["line"] == lines[i][0]), None)
        for a in (b["arms"] if b else []):
            if a["id"].endswith(".else"):
                a["dead"] = (f"The loop at line {lines[i - 1][0]} stops when {loop[1]} is 'Y', and it is only ever 'Y' or 'N', "
                             f"so the test at line {lines[i][0]} is always true.")
    return found


def _read_arm(entry, u, n, open_arm):
    bid = entry["b"]["id"]
    if "INVALID" in u:
        suffix = ".found" if u.startswith("NOT") else ".notfound"
        entry["b"]["condition"] += " INVALID KEY"
    else:
        suffix = ".notend" if u.startswith("NOT") else ".atend"
        entry["b"]["condition"] += " AT END"
    open_arm(entry, bid + suffix, None)
    # statements on the same line as INVALID KEY / AT END
    rest = re.sub(r"^(NOT\s+)?(INVALID\s+KEY|AT\s+END)\s*", "", u)
    if rest:
        entry["arm"]["_lines"].append(n)


def _innermost(stack, kind):
    for e in reversed(stack):
        if e["b"]["kind"] == kind:
            return e
    raise ValueError(f"unmatched {kind}")


def _pop(stack, kind):
    while stack:
        e = stack.pop()
        if e["b"]["kind"] == kind:
            return e
    raise ValueError(f"unmatched END-{kind}")


def _period(u, stack, close_entry):
    # ponytail: a period closes every open scope; enough for code that uses END-IF / END-READ.
    if u.endswith("."):
        while stack:
            close_entry(stack.pop())


def files(text: str) -> list[dict]:
    joined = " ".join(c.strip() for _, c in code_lines(text))
    out = []
    for m in re.finditer(r"SELECT\s+([\w-]+)\s+ASSIGN\s+TO\s+([\w-]+)(.*?)\.", joined, re.I):
        fd, key, rest = m.group(1).upper(), m.group(2).upper(), m.group(3).upper()
        org = re.search(r"ORGANIZATION\s+IS\s+([\w-]+)", rest)
        status = re.search(r"FILE\s+STATUS\s+IS\s+([\w-]+)", rest)
        modes = set(re.findall(rf"OPEN\s+(INPUT|OUTPUT|I-O|EXTEND)\s+{re.escape(fd)}\b", joined.upper()))
        copybook, reclen, _ = FILES.get(key, (None, None, None))
        out.append({"key": key, "fd": fd, "copybook": copybook, "record_length": reclen,
                    "org": org.group(1) if org else "SEQUENTIAL", "mode": "/".join(sorted(modes)) or "?",
                    "status": status.group(1) if status else None,
                    "open_line": next((n for n, c in code_lines(text)
                                       if re.search(rf"\bOPEN\s+[\w-]+\s+{re.escape(fd)}\b", c, re.I)), 0)})
    return out


@cache
def program_map(source: str | None = None) -> dict:
    text = source if source is not None else SOURCE.read_text()
    return {"paragraphs": paragraphs(text), "branches": mark_dead_arms(text, branches(text)), "files": files(text)}


def open_error_arms(pmap=None) -> dict[str, str]:
    """{file key: the arm taken when its OPEN fails}: the ELSE of the first `<status> = '00'` test
    after the OPEN (the paragraph that reads the file can come earlier in the source)."""
    pmap = pmap or program_map()
    out = {}
    for f in pmap["files"]:
        b = next((b for b in pmap["branches"] if f["status"] and b["kind"] == "IF" and b["line"] > f["open_line"]
                  and re.fullmatch(rf"{re.escape(f['status'])}\s*=\s*'00'", b["condition"].strip(), re.I)), None)
        if b and len(b["arms"]) == 2:
            out[f["key"]] = b["arms"][1]["id"]
    return out


def all_arms(pmap=None) -> list[dict]:
    pmap = pmap or program_map()
    return [dict(a, branch=b["id"], line=b["line"]) for b in pmap["branches"] for a in b["arms"]]


if __name__ == "__main__":
    pm = program_map()
    for p in pm["paragraphs"]:
        print(f"{p['name']:32} {p['start']}-{p['end']}")
    for b in pm["branches"]:
        print(b["id"], b["kind"], b["line"], b["condition"], [(a["id"], a["start"], a["end"]) for a in b["arms"]])
    for f in pm["files"]:
        print(f)
