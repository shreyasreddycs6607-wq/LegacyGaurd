#!/bin/bash
# Fetch the external public COBOL benchmarks into the git-ignored cache/benchmarks/ folder.
#
# Both sources are Apache-2.0, so redistribution would be permitted; we still keep
# them out of the repository and fetch on demand (see docs/ext-benchmarks.md).
#
#   bash scripts/fetch_benchmarks.sh
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="$ROOT/cache/benchmarks"
mkdir -p "$DEST"

# 1. COBOL-JavaTrans (143 COBOL/Java task pairs) from the COBOL-Coder repository
if [ ! -s "$DEST/COBOL-JavaTrans.jsonl" ]; then
  TMP=$(mktemp -d)
  git clone --depth 1 https://github.com/COBOL-Coder/COBOL-Coder.git "$TMP/coder"
  cp "$TMP/coder/evaluation/data/COBOL-JavaTrans.jsonl" "$DEST/"
  rm -rf "$TMP"
  echo "fetched COBOL-JavaTrans.jsonl"
else
  echo "COBOL-JavaTrans.jsonl present"
fi

# 2. CobolCodeBench (46 file-processing tasks) from Hugging Face
if [ ! -s "$DEST/CobolCodeBench_Dataset.jsonl" ]; then
  curl -sS -f -L -o "$DEST/CobolCodeBench_Dataset.jsonl" \
    "https://huggingface.co/datasets/harshini-kumar/CobolCodeBench/resolve/main/CobolCodeBench_Dataset.jsonl"
  echo "fetched CobolCodeBench_Dataset.jsonl"
else
  echo "CobolCodeBench_Dataset.jsonl present"
fi
ls -la "$DEST"
