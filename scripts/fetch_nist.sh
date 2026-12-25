#!/bin/bash
# Fetch the NIST CCVS85 (COBOL 85) validation suite into the git-ignored
# cache/nist/ folder, plus the (GPL-2+) opensource-cobol runner tooling that
# knows how to expand it into per-module programs.
#
# Why not commit any of it: the GnuCOBOL project's README for the suite says
# it "can be used free, copyrights are likely reserved" -- no explicit
# redistribution licence (see docs/ext-nist.md). Every program also prints
# "COPYRIGHT 1985,1986" in its report header. So it is fetched on demand only
# and is never sent to Gemini.
#
#   bash scripts/fetch_nist.sh
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="$ROOT/cache/nist"
mkdir -p "$DEST"

# 1. newcob.zip: the single-file newcob.val distribution (all 421 programs)
if [ ! -s "$DEST/newcob/newcob.val" ]; then
  for m in phoenixnap master netcologne freefr; do
    if curl -sL -f -o "$DEST/newcob.zip" "https://$m.dl.sourceforge.net/project/gnucobol/nist/newcob.zip" \
       && [ "$(wc -c < "$DEST/newcob.zip")" -gt 1000000 ]; then
      echo "downloaded from $m"; break
    fi
  done
  [ -s "$DEST/newcob.zip" ] || { echo "download failed" >&2; exit 1; }
  command -v unzip >/dev/null || { apt-get install -y unzip || sudo apt-get install -y unzip; }
  mkdir -p "$DEST/newcob"
  unzip -o -q "$DEST/newcob.zip" -d "$DEST/newcob"
else
  echo "newcob.val present"
fi

# 2. opensource-cobol: expand.pl / ifedit.sh / EXEC85.conf.in (GPL tooling, used as-is)
if [ ! -s "$DEST/osc/tests/cobol85/expand.pl" ]; then
  TMP=$(mktemp -d)
  git clone --depth 1 https://github.com/opensourcecobol/opensource-cobol.git "$TMP/osc"
  mkdir -p "$DEST/osc"
  cp -r "$TMP/osc/tests" "$DEST/osc/tests"
  rm -rf "$TMP"
  echo "fetched opensource-cobol tooling"
else
  echo "osc tooling present"
fi
ls -la "$DEST" | head
