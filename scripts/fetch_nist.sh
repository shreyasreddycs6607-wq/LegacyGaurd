#!/usr/bin/env bash
# Download the NIST COBOL85 (CCVS85) test suite into a git-ignored folder and print its module counts.
# Not committed to the repo: its redistribution terms were not found (see docs/ext-nist.md).
set -euo pipefail
DEST="${1:-$(dirname "$0")/_fetched/nist}"   # git-ignored via scripts/.gitignore
mkdir -p "$DEST"
curl -fL -o "$DEST/newcob.zip" "https://sourceforge.net/projects/gnucobol/files/nist/newcob.zip/download"
unzip -q -o "$DEST/newcob.zip" -d "$DEST"
python3 -I - "$DEST/newcob.val" <<'PY'
import sys, collections
c = collections.defaultdict(set)
for ln in open(sys.argv[1], encoding="latin-1"):
    p = ln.rstrip().split(",")
    if ln.startswith("*HEADER,COBOL,"):
        c[p[2][:2]].add(p[2])
print("program names by module prefix (unique):", {k: len(v) for k, v in sorted(c.items())})
PY
