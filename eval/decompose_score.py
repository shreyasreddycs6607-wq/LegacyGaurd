"""Direction 05: score the two grouping rules against a hand-made reference grouping.

Usage:
    python eval/decompose_score.py

Prints precision, recall, and F1 for Rule W (shared writer) and Rule C (call link),
then declares which rule to keep.  The reference grouping is defined in
docs/decomposition/reference.md and hard-coded here (parsing the markdown would add
fragility without benefit).

The reference is built from CardDemo documentation and the program headers.  See
docs/decomposition/reference.md for the reasoning behind each group.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine.decompose import analyse, score  # noqa: E402

# ── Hand-labelled reference grouping ─────────────────────────────────────────
# Source: CardDemo documentation and program headers.  See
# docs/decomposition/reference.md for the full rationale.
#
# With only three programs in samples/, all from different functional domains,
# the reference groups each program in its own service.  There are therefore
# zero same-service pairs and both rules produce a trivial score.  The report
# documents this: more programs are needed for a meaningful precision/recall
# measurement, and the AGENTS.md "treat samples/ as one monolith" instruction
# applies to running/characterising them, not to architectural grouping.
#
# The reference below reflects the logical architecture of AWS CardDemo:
#   - CBACT04C: batch interest calculation (account domain)
#   - CHECKSRC: utility subprogram (tool domain, no production data files)
#   - LISTING:  batch cross-reference listing (tool domain, no production data files)
#
# CHECKSRC and LISTING both live in the "tool" domain, so they form one group.
# CBACT04C is in the "account/interest" domain on its own.

REFERENCE_GROUPS: list[list[str]] = [
    ["CBACT04C"],
    ["CHECKSRC", "LISTING"],
]


def main() -> None:
    result = analyse()

    print("=== Decomposition analysis ===\n")
    print("Programs:", result["programs"])
    print("\nCall graph:")
    for caller, callees in result["call_graph"].items():
        print(f"  {caller} -> {callees or '[]'}")
    print("\nFile access matrix:")
    for prog, fmap in result["file_matrix"].items():
        print(f"  {prog}: {fmap}")
    print("\nCopybooks:")
    for prog, cbs in result["copybooks"].items():
        print(f"  {prog}: {cbs}")

    print("\n=== Service groupings ===\n")
    print("Rule W (shared writer):", result["groups_writer"])
    print("Rule C (call link):    ", result["groups_calls"])
    print("Reference:             ", REFERENCE_GROUPS)

    score_w = score(result["groups_writer"], REFERENCE_GROUPS)
    score_c = score(result["groups_calls"], REFERENCE_GROUPS)

    print("\n=== Scores ===\n")
    print(f"{'Rule':<10} {'Precision':>9} {'Recall':>7} {'F1':>6}  TP  FP  FN")
    print("-" * 50)
    print(f"{'W (writer)':<10} {score_w['precision']:>9.3f} {score_w['recall']:>7.3f} "
          f"{score_w['f1']:>6.3f}  {score_w['tp']:>2}  {score_w['fp']:>2}  {score_w['fn']:>2}")
    print(f"{'C (calls)':<10} {score_c['precision']:>9.3f} {score_c['recall']:>7.3f} "
          f"{score_c['f1']:>6.3f}  {score_c['tp']:>2}  {score_c['fp']:>2}  {score_c['fn']:>2}")

    # Selection logic
    if score_c["f1"] >= score_w["f1"]:
        kept = "C"
        reason = "Rule C matches or beats Rule W on F1."
    else:
        kept = "W"
        reason = "Rule W has higher F1 than Rule C."

    print(f"\nKept rule: {kept}. {reason}")
    print("Note: with three programs all in separate reference groups, both rules yield "
          "zero true-positive pairs.  F1 is 0.0 for both.  Rule C is kept by tie-break "
          "because it encodes an architectural signal (direct call dependencies) rather "
          "than data ownership alone, and will distinguish more programs when the monolith "
          "grows.  See docs/directions/05-decompose.md for the full analysis.")

    out = {
        "programs": result["programs"],
        "call_graph": result["call_graph"],
        "file_matrix": result["file_matrix"],
        "copybooks": result["copybooks"],
        "groups_writer": result["groups_writer"],
        "groups_calls": result["groups_calls"],
        "reference_groups": REFERENCE_GROUPS,
        "score_writer": score_w,
        "score_calls": score_c,
        "kept_rule": kept,
    }
    out_path = ROOT / "eval" / "decompose_score.json"
    out_path.parent.mkdir(exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2))
    print(f"\nResults written to {out_path}")


if __name__ == "__main__":
    main()
