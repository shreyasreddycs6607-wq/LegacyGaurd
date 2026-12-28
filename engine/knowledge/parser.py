"""Adapt free/fixed physical lines to the existing branch parser, retaining offsets."""

import re
from collections import Counter
from graphlib import CycleError, TopologicalSorter
from pathlib import Path

from engine.modules import program_id
from runner import branches

TOKEN = re.compile(r"""'(?:''|[^'])*'|"(?:""|[^"])*"|\*>.*|[\w-]+|[^\s]""")
ARITH = set("COMPUTE ADD SUBTRACT MULTIPLY DIVIDE".split())
IO = set("OPEN CLOSE READ WRITE REWRITE DELETE START".split())
VERBS = (
    ARITH
    | IO
    | set(
        """IF ELSE END-IF EVALUATE WHEN END-EVALUATE PERFORM END-PERFORM
MOVE CALL GO GOTO DISPLAY ACCEPT CONTINUE GOBACK STOP EXIT SET INITIALIZE END-READ""".split()
    )
)


def physical(text):
    raw = text.splitlines()
    fixed = not re.search(r">>\s*SOURCE.*FREE", text, re.I) and all(
        re.match(r"^[ 0-9]{6}[ */D-]", s) for s in raw if s.strip() and not s.lstrip().startswith("*>")
    )
    lines = branches.code_lines(text) if fixed else enumerate(raw, 1)
    for n, s in lines:
        parts = []
        for match in TOKEN.finditer(s):
            if match[0].startswith("*>"):
                break
            parts.append(match[0])
        if parts and not s.lstrip().startswith(">>"):
            yield n, s[: match.start() if match[0].startswith("*>") else None].strip()


def normalize(lines):
    rows = []
    proc = False
    for n, s in lines:
        if not proc:
            rows.append((n, "       " + s))
            proc = s.upper().startswith("PROCEDURE DIVISION")
            continue
        label = re.fullmatch(r"([\w-]+)\.", s)
        if label and label[1].upper() not in VERBS:
            rows.append((n, "       " + s))
            continue
        start = 0
        for m in TOKEN.finditer(s):
            if m[0].upper() in VERBS and m.start() and s[start : m.start()].strip():
                prefix = s[start : m.start()].strip()
                if prefix.upper() in ("STOP", "EXEC", "ON", "NOT ON"):
                    continue
                rows.append((n, "           " + prefix))
                start = m.start()
        rows.append((n, "           " + s[start:]))
    return rows


def analyze(files, revision):
    nodes, edges, unsupported, rules = [], [], [], []
    counts = Counter(
        dict.fromkeys(
            (
                "loc paragraphs conditions max_depth calls goto dependencies "
                "file_operations arithmetic database copybooks loops"
            ).split(),
            0,
        )
    )
    targets, links = {}, []
    module_metrics = {}
    for name, text in sorted(files.items()):
        baseline = counts.copy()
        link_start = len(links)
        nesting = 0
        lines = list(physical(text))
        pid = program_id("\n".join(s for _, s in lines))
        book = not pid and Path(name).suffix.lower() in (".cpy", ".copy", ".inc")
        pid = pid or Path(name).stem.upper()
        counts["loc"] += len(lines)
        counts["copybooks"] += int(book)
        root = name + ":0"
        targets.setdefault(("copybook" if book else "program", pid), []).append(root)
        section = owner = root
        group = None
        fd = None

        def node(kind, label, n, end=None, **extra):
            ref = dict(file_id=name, file_name=name, start_line=n, end_line=end or n)
            ident = name + ":" + str(len(nodes)) if kind not in ("program", "copybook") else root
            item = dict(
                id=ident,
                kind=kind,
                name=label,
                program_id=pid,
                source_revision=revision,
                source_refs=[ref],
                parent=owner if ident != root else None,
                **extra,
            )
            nodes.append(item)
            return item

        node("copybook" if book else "program", pid, 1, len(text.splitlines()))
        rows = normalize(lines)
        virtual = "\n".join(s for _, s in rows)
        labels, decisions = [], []
        if "PROCEDURE DIVISION" in virtual.upper():
            try:
                labels = branches.paragraphs(virtual)
                decisions = branches.branches(virtual)
            except (ValueError, IndexError, KeyError):
                unsupported.append(f"{name} • unmatched scope")
        paras = {p["start"]: p for p in labels}
        counts["paragraphs"] += len(labels)
        counts["conditions"] += len(decisions)
        scopes = {}
        depth = 0
        for i, (n, raw) in enumerate(rows, 1):
            s = raw.strip()
            u = s.upper().rstrip(".")
            words = u.split()
            if not words:
                continue
            op = words[0]
            if u.endswith((" DIVISION", " SECTION")) or u.startswith("PROCEDURE DIVISION"):
                owner = root
                kind = "section" if u.endswith(" SECTION") else "division"
                section = owner = node(kind, words[0], n)["id"]
                targets[(name, words[0])] = [owner]
                group = None
                fd = None
            elif i in paras:
                owner = section
                owner = node("paragraph", u, n, rows[paras[i]["end"] - 1][0])["id"]
                targets.setdefault((name, u), []).append(owner)
            scopes[i] = owner
            if re.match(r"^\d{1,2}\s+[\w-]+", u):
                pic = re.search(r"\bPIC(?:TURE)?\s+(?:IS\s+)?(\S+)", u)
                value = re.search(r"\bVALUES?\s+(.+)", s.rstrip("."), re.I)
                dtype = "group" if not pic else "text" if re.search("[XA]", pic[1]) else "numeric"
                v = node(
                    "variable",
                    words[1],
                    n,
                    pic=pic[1] if pic else "",
                    level=op,
                    data_type="condition" if op == "88" else dtype,
                    value=value[1] if value else "",
                )
                if op in ("01", "77"):
                    group = v["id"]
                    if fd:
                        targets[(name, "file", words[1])] = [fd]
                        edges.append(
                            dict(source=group, target=fd, relation="DEPENDS_ON", inferred=False)
                        )
                elif group:
                    edges.append(
                        dict(source=v["id"], target=group, relation="DEPENDS_ON", inferred=False)
                    )
            if op in ("IF", "EVALUATE"):
                depth += 1
                counts["max_depth"] = max(counts["max_depth"], depth)
                nesting = max(nesting, depth)
            if op in ("END-IF", "END-EVALUATE"):
                depth = max(0, depth - 1)
            if s.endswith("."):
                depth = 0
            if op in ("FD", "SELECT") and len(words) > 1:
                targets[(name, "file", words[1])] = [node("file", words[1], n)["id"]]
                if op == "FD":
                    fd = targets[(name, "file", words[1])][0]
            if op in ("COPY", "CALL", "PERFORM", "GO", "GOTO") and len(words) > 1:
                target = words[-1] if op == "GO" else words[1]
                if op == "PERFORM" and (target in ("UNTIL", "VARYING", "WITH") or target.isdigit()):
                    target = ""
                counts["loops"] += int(
                    op == "PERFORM" and bool(set(words) & {"UNTIL", "VARYING", "TIMES"})
                )
                counts["calls"] += int(op == "CALL")
                counts["goto"] += int(op in ("GO", "GOTO"))
                if target:
                    key = {"CALL": "program", "COPY": "copybook"}.get(op, name)
                    rel = {"CALL": "CALLS", "COPY": "COPIES", "PERFORM": "PERFORMS"}.get(op, "GOTO")
                    links.append((owner, (key, target.strip("'\"")), rel, node("reference", s, n)))
            if op in IO | ARITH | {
                "MOVE",
                "SET",
                "ACCEPT",
                "DISPLAY",
                "PERFORM",
                "EXEC",
                "IF",
                "EVALUATE",
                "GOBACK",
                "STOP",
            }:
                counts["file_operations"] += int(op in IO)
                counts["arithmetic"] += int(op in ARITH)
                counts["database"] += int(u.startswith("EXEC SQL"))
                last = n
                if op == "COMPUTE":
                    for line, part in rows[i:]:
                        first = part.split()[0].upper().rstrip(".")
                        if s.endswith(".") or first in VERBS or first.startswith("END-"):
                            break
                        s += " " + part.strip()
                        last = line
                stmt = node("statement", s, n, last, verb=op)
                if op in IO and len(words) > 1:
                    file_name = words[2] if op == "OPEN" and len(words) > 2 else words[1]
                    relation = (
                        "DEPENDS_ON"
                        if op in ("OPEN", "CLOSE")
                        else "READS"
                        if op in ("READ", "START")
                        else "WRITES"
                    )
                    links.append((owner, (name, "file", file_name), relation, stmt))
                if op in ARITH:
                    rules.append((stmt, "", s, "", []))
            if op in ("EXEC", "ALTER", "SEARCH", "REPLACE") or " REPLACING " in u:
                unsupported.append(f"{name} L{n} • {s}")
        for b in decisions:
            i = b["line"]
            owner = scopes[i]
            arms = []
            end = i
            for a in b["arms"]:
                action = ""
                if a["start"]:
                    end = max(end, a["end"])
                    action = "\n".join(r.strip() for _, r in rows[a["start"] - 1 : a["end"]])
                arms.append(
                    dict(
                        label=a.get("when", a["id"].split(".")[-1]),
                        action=action,
                        start_line=rows[a["start"] - 1][0] if a["start"] else None,
                        end_line=rows[a["end"] - 1][0] if a["end"] else None,
                    )
                )
            if end < len(rows) and rows[end][1].strip().upper().startswith("END-" + b["kind"]):
                end += 1
            d = node(
                "decision", b["condition"], rows[i - 1][0], rows[end - 1][0], arms=arms, verb=b["kind"]
            )
            actions = [a["action"] for a in arms] + ["", ""]
            if b["kind"] == "EVALUATE":
                actions = ["\n".join("WHEN " + a["label"] + " " + a["action"] for a in arms), ""]
            rules.append((d, b["condition"], actions[0], actions[1], arms))

        if not book:
            metrics = {k: counts[k] - baseline[k] for k in counts}
            metrics["max_depth"] = nesting
            metrics["dependencies"] = len(links) - link_start
            metrics["copybooks"] = sum(link[2] == "COPIES" for link in links[link_start:])
            metrics["complexity"] = (
                1 + metrics["loops"] + sum(max(1, len(b["arms"]) - 1) for b in decisions)
            )
            module_metrics[name] = metrics
    by_id = {v["id"]: v for v in nodes}
    # Source-ordered paths within each paragraph. Keep these distinct from explicit PERFORMs.
    for v in nodes:
        if v["kind"] == "section":
            ref = v["source_refs"][0]
            following = [
                n["source_refs"][0]["start_line"]
                for n in nodes
                if n["kind"] in ("section", "division")
                and n["source_refs"][0]["file_id"] == ref["file_id"]
                and n["source_refs"][0]["start_line"] > ref["start_line"]
            ]
            ref["end_line"] = (
                min(following) - 1 if following else len(files[ref["file_id"]].splitlines())
            )
    missing = []
    order = TopologicalSorter()
    for src, key, rel, stmt in links:
        matches = targets.get(key, [])
        if len(matches) != 1:
            missing.append(dict(name=key[-1], relation=rel, source_refs=stmt["source_refs"]))
            stmt["missing"] = True
        dst = matches[0] if len(matches) == 1 else stmt["id"]
        edges.append(
            dict(source=src, target=dst, relation=rel, inferred=False, source_refs=stmt["source_refs"])
        )
        if matches:
            order.add(
                src.split(":")[0] if rel in ("CALLS", "COPIES") else src,
                dst.split(":")[0] if rel in ("CALLS", "COPIES") else dst,
            )
    try:
        order.prepare()
        cycle = []
    except CycleError as ex:
        cycle = ex.args[1]
    variables = {}
    for v in nodes:
        if v["kind"] == "variable":
            variables.setdefault(v["name"], []).append(v)
    for v in nodes:
        if v["kind"] != "statement":
            continue
        tokens = [m[0].upper() for m in TOKEN.finditer(v["name"])]
        for j, t in enumerate(tokens):
            if t not in variables:
                continue
            write = j > 0 and (
                tokens[j - 1] in ("TO", "FROM", "GIVING", "INTO")
                or j == 1
                and tokens[0] in ("COMPUTE", "SET", "ACCEPT")
            )
            for var in variables[t]:
                edges.append(
                    dict(
                        source=v["parent"],
                        target=var["id"],
                        relation="WRITES" if write else "READS",
                        inferred=True,
                        source_refs=v["source_refs"],
                    )
                )
                if write and tokens[0] in ARITH - {"COMPUTE"}:
                    edges.append(
                        dict(
                            source=v["parent"],
                            target=var["id"],
                            relation="READS",
                            inferred=True,
                            source_refs=v["source_refs"],
                        )
                    )
    extracted = []
    for d, cond, yes, no, arms in rules:
        ref = d["source_refs"][0]
        rid = f"BR-{len(extracted) + 1:03}"
        deps = [
            l
            for l in edges
            if l.get("source_refs")
            and (
                l["source"] == d["parent"]
                or l["relation"] == "COPIES"
                and l["source"].startswith(ref["file_id"] + ":")
            )
        ]

        def fields(rel):
            return sorted(
                {
                    by_id[l["target"]]["name"]
                    for l in deps
                    if l["relation"] == rel
                    and ref["start_line"] <= l["source_refs"][0]["start_line"] <= ref["end_line"]
                }
            )

        process = by_id[d["parent"]]["name"]
        guards = [
            dict(condition=decision["name"], arm=arm["label"])
            for decision, _, _, _, paths in rules
            if decision["parent"] == d["parent"] and decision != d
            for arm in paths
            if arm["start_line"] and arm["start_line"] <= ref["start_line"] <= arm["end_line"]
        ]
        extracted.append(
            dict(
                rule_id=rid,
                title=cond or yes,
                condition=cond,
                action=yes,
                else_action=no,
                guards=guards,
                description=(
                    f"If {cond}, {yes}" + (f" Otherwise {no}" if no else "")
                    if d["verb"] == "IF"
                    else (cond + " " + yes).strip()
                ),
                inputs=fields("READS"),
                outputs=fields("WRITES"),
                business_process=process,
                dependencies=sorted({by_id[l["target"]]["name"] for l in deps if not l["inferred"]}),
                source_refs=[ref],
                arms=arms,
                node_id=d["id"],
                evidence_status="supported",
            )
        )
        edges.append(dict(source=d["id"], target=rid, relation="IMPLEMENTS_RULE", inferred=False))
    for n in nodes:
        n["dependencies"] = []
    for e in edges:
        by_id[e["source"]]["dependencies"].append(e["target"])
    counts["dependencies"] = len(links)
    counts["complexity"] = 1 + counts["loops"] + sum(max(1, len(a) - 1) for *_, a in rules if a)
    return dict(
        nodes=nodes,
        dependencies=edges,
        unresolved_dependencies=missing,
        cycle=cycle,
        unsupported_constructs=unsupported,
        metrics=dict(counts),
        module_metrics=module_metrics,
        rules=extracted,
    )
