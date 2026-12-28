"""Score explicitly annotated rankings and extracted rule anchors, without generating labels."""


def ranking_metrics(judgments, k):
    if k < 1 or not judgments:
        raise ValueError("Provide labeled queries and a positive cutoff")
    precision = recall = rr = 0
    for ranked, relevant in judgments:
        gold = set(relevant)
        if not gold:
            raise ValueError("Each query requires at least one relevant ID")
        matches = [i for i, key in enumerate(dict.fromkeys(ranked), 1) if i <= k and key in gold]
        precision += len(matches) / k
        recall += len(matches) / len(gold)
        rr += 1 / matches[0] if matches else 0
    n = len(judgments)
    return {"k": k, "queries": n, "precision": precision / n, "recall": recall / n, "mrr_at_k": rr / n}


def extraction_metrics(rules, gold):
    """Gold maps unique normalized (condition or calculation) identifiers to source spans."""
    if not gold:
        raise ValueError("Supply a manually verified rule set")
    matched = set()
    attributed = 0
    for r in rules:
        key = r["condition"] or r["action"]
        if key not in gold or key in matched:
            continue
        matched.add(key)
        attributed += any(
            (ref["file_id"], ref["start_line"], ref["end_line"]) == gold[key] for ref in r["source_refs"]
        )
    return dict(
        precision=len(matched) / max(1, len(rules)),
        recall=len(matched) / len(gold),
        attribution_accuracy=attributed / len(matched) if matched else None,
    )
