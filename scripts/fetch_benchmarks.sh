#!/usr/bin/env bash
# Download the two public benchmarks into a git-ignored folder (scripts/_fetched/ via scripts/.gitignore).
# Both are Apache-2.0 (see docs/ext-benchmarks.md) but we still do not commit their data.
set -euo pipefail
DEST="${1:-$(dirname "$0")/_fetched/benchmarks}"
mkdir -p "$DEST"
curl -fL -o "$DEST/COBOL-JavaTrans.jsonl" \
  "https://raw.githubusercontent.com/COBOL-Coder/COBOL-Coder/HEAD/evaluation/data/COBOL-JavaTrans.jsonl"
curl -fL -o "$DEST/CobolCodeBench_Dataset.jsonl" \
  "https://huggingface.co/datasets/harshini-kumar/CobolCodeBench/resolve/main/CobolCodeBench_Dataset.jsonl"
wc -l "$DEST"/*.jsonl
