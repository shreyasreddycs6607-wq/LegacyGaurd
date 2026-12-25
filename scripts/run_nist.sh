#!/bin/bash
# One command for the NIST CCVS85 file-I/O slice (docs/ext-nist.md):
# fetch (if missing) -> expand SQ/IX/RL modules -> compile+run+cover -> results.
#   bash scripts/run_nist.sh
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
if [ ! -s cache/nist/newcob/newcob.val ]; then
  bash scripts/fetch_nist.sh
fi
if [ ! -d cache/nist/SQ ]; then
  bash scripts/gen_nist_modules.sh SQ IX RL
fi
python3 scripts/nist_slice.py --modules SQ IX RL
