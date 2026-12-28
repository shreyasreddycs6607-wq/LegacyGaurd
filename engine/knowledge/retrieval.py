"""Local sparse concept embeddings, Okapi BM25 and reciprocal rank fusion."""

import hashlib
import json
import math
import re
from collections import Counter

MODEL = "concepts-1"
VERSION = "bm25-rrf-1"
GROUPS = [
    "subtract deduct deduction decrease reduce debit subtracts deducted",
    "add increase credit deposit increment",
    "withdrawal withdraw withdrawals cash",
    "funds balance balances money available sufficient insufficient",
    "account acct accounts",
    "customer client customerid cust cardholder",
    "interest apr rate percentage finance",
    "compute calculate calculates calculated calculation formula arithmetic",
    "validate validation check checks compare comparison validates verify evaluate if",
    "declined reject rejects rejection rejected decline denied invalid error exception",
    "accept approved success successful accepted",
    "payment pay paid payments",
    "payroll salary wage wages employee earnings compensation",
    "inventory stock item product quantity warehouse",
    "insurance premium coverage policy claim",
    "invoice billing bill charge fee",
    "transaction tran txn transactions",
    "write save store persist update rewrite",
    "read load fetch lookup retrieve",
    "status result outcome",
    "fail failure failed mismatch differences parity",
    "modified edit edited correction corrected changed change reason",
]
CONCEPTS = {t: str(i) for i, g in enumerate(GROUPS) for t in g.split()}
STOP = set(
    "a an the is are how why what which this that does do was were to for with of and in on by from program business rule rules".split()
)


def terms(s):
    for word in re.findall(r"\w+(?:-\w+)*", s.lower()):
        if word not in STOP:
            yield word
        if "-" in word:
            yield from (w for w in word.split("-") if w not in STOP)


def vector(tokens):
    vals = Counter()
    for t, n in tokens.items():
        vals["w:" + t] += math.sqrt(n)
        if t in CONCEPTS:
            vals["c:" + CONCEPTS[t]] += 2 * math.sqrt(n)
    norm = math.sqrt(sum(v * v for v in vals.values()))
    return {k: v / norm for k, v in vals.items()}


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def index(c, state):
    p, rev = state["project_id"], state["source_revision"]
    old = dict(c.execute("SELECT id,hash FROM ki_chunks WHERE project=? AND revision=?", (p, rev)))
    static = state["static_analysis"]
    nodes = {n["id"]: n for n in static["nodes"]}
    sources = {k: v.splitlines() for k, v in state["files"].items()}

    def put(key, kind, content, obj, status=None):
        ref = obj["source_refs"][0]
        meta = dict(
            project_id=p,
            source_revision=rev,
            chunk_id=key,
            document_type=kind,
            chunk_type=obj.get("kind", kind),
            parent=obj.get("parent"),
            file_id=ref["file_id"],
            program_id=obj.get("program_id", nodes[ref["file_id"] + ":0"]["program_id"]),
            source_refs=obj["source_refs"],
            approval_status=status,
            dependencies=obj.get("dependencies", []),
            rule_id=obj.get("rule_id"),
            version=obj.get("version"),
            embedding_model=MODEL,
            index_version=VERSION,
            content_hash=digest(content),
        )
        fingerprint = digest(json.dumps(meta, sort_keys=True))
        if old.pop(key, None) == fingerprint:
            return
        tokens = Counter(terms(content))
        c.execute(
            "INSERT OR REPLACE INTO ki_chunks VALUES (?,?,?,?,?,?,?,?)",
            (
                p,
                rev,
                key,
                fingerprint,
                json.dumps(meta),
                content,
                json.dumps(tokens),
                json.dumps(vector(tokens)),
            ),
        )

    for k, n in nodes.items():
        if n["kind"] == "reference":
            continue
        ref = n["source_refs"][0]
        f = ref["file_id"]
        body = "\n".join(sources[f][ref["start_line"] - 1 : ref["end_line"]])
        put(k, "copybook" if nodes[f + ":0"]["kind"] == "copybook" else "source", body, n)
    for r in state["rules"]:
        if r["review_status"] == "approved":
            guards = [g["condition"] + " (" + g["arm"] + ")" for g in r.get("guards", [])]
            body = " • ".join(
                [r["rule_id"], r["business_process"], *guards, r["description"], *r["dependencies"]]
            )
            put(r["rule_id"], "business_rule", body, r, "approved")
            if r.get("correction"):
                put(
                    "edit:" + r["rule_id"],
                    "engineer_correction",
                    body + " • " + r["correction"],
                    r,
                    "approved",
                )
    for doc in state["documents"]:
        for j, section in enumerate(re.split(r"(?m)(?=^#{1,5} )", doc["content"])):
            if section.strip():
                if doc.get("name"):  # say which policy, and which version, a passage is from
                    section = f"{doc['name']}, version {doc['policy']['version']}\n{section}"
                put(f"doc:{doc['id']}:{j}", doc["document_type"], section, doc, doc["approval_status"])
    c.executemany(
        "DELETE FROM ki_chunks WHERE project=? AND revision=? AND id=?", [(p, rev, k) for k in old]
    )


def fuse(lists):
    scores = Counter()
    for ranked in lists:
        for i, k in enumerate(ranked, 1):
            scores[k] += 1 / (60 + i)
    return [k for k, _ in scores.most_common()]


def search(
    c,
    project_id,
    source_revision,
    query,
    mode="hybrid",
    top_k=5,
    document_types=None,
    approved_only=False,
):
    docs, vectors, counts, df = {}, {}, {}, Counter()
    for row in c.execute(
        "SELECT * FROM ki_chunks WHERE project=? AND revision=? ORDER BY id",
        (project_id, source_revision),
    ):
        m = json.loads(row["metadata"])
        if document_types and m["document_type"] not in document_types:
            continue
        if m["approval_status"] == "pending" or approved_only and m["approval_status"] != "approved":
            continue
        k = row["id"]
        docs[k] = dict(m, content=row["body"])
        counts[k] = json.loads(row["tokens"])
        df.update(counts[k].keys())
        vectors[k] = json.loads(row["embedding"])
    q = Counter(terms(query))
    v = vector(q)
    n = len(docs)
    avg = sum(sum(t.values()) for t in counts.values()) / max(1, n) or 1
    bm, sim = Counter(), Counter()
    for k, tf in counts.items():
        scale = 1.5 * (0.25 + 0.75 * sum(tf.values()) / avg)
        for t in q.keys() & tf.keys():
            bm[k] += math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5)) * tf[t] * 2.5 / (tf[t] + scale)
        dot = sum(val * vectors[k].get(t, 0) for t, val in v.items())
        if dot > 0:
            sim[k] = dot
    ranks = [[k for k, _ in s.most_common()] for s in (bm, sim)]
    order = fuse(ranks) if mode == "hybrid" else ranks[0 if mode == "bm25" else 1]
    results, seen = [], set()
    for k in order:
        d = docs[k]
        if d["content_hash"] in seen:
            continue
        seen.add(d["content_hash"])
        results.append(dict(d, retrieval_method=mode, rank=len(results) + 1, bm25=bm[k], cosine=sim[k]))
        if len(results) >= top_k:
            break
    return dict(
        results=results,
        warnings=[] if mode == "bm25" else ["Local concept vectors • limited synonym coverage"],
    )
