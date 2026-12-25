#!/bin/bash
# Expand the NIST CCVS85 suite into per-module program folders, using the
# suite's own EXEC85 command processor (built from newcob.val) exactly the way
# the opensource-cobol project's Makefile does it. Output: cache/nist/<MODULE>/,
# cache/nist/copy/, cache/nist/copyalt/ containing the .CBL programs with
# X-cards substituted for this environment.
#
#   bash scripts/gen_nist_modules.sh SQ IX RL
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
NIST="$ROOT/cache/nist"
OSC="$NIST/osc/tests/cobol85"
VAL="$NIST/newcob/newcob.val"
[ -s "$VAL" ] || { echo "run scripts/fetch_nist.sh first" >&2; exit 1; }
MODULES="${@:-SQ IX RL}"

W=$(mktemp -d)
trap 'rm -rf "$W"' EXIT
cd "$W"
cp "$VAL" .

# EXEC85, built per the opensource-cobol recipe (tests/cobol85/Makefile.am):
# its own X-cards are substituted, then it reads newcob.val + EXEC85.conf
# and writes newcob.tmp (the selected module's programs, X-cards applied).
perl -pe 'BEGIN{<>; <>;} exit if /^\*END/;' newcob.val \
| sed -e 's/XXXXX001.*/"newcob.val" ORGANIZATION LINE SEQUENTIAL./' \
      -e 's/XXXXX002.*/"newcob.tmp" ORGANIZATION LINE SEQUENTIAL./' \
      -e 's/XXXXX003.*/"unused"./' \
      -e 's/XXXXX055.*/"newcob.log"./' \
      -e 's/XXXXX058.*/"EXEC85.conf" ORGANIZATION LINE SEQUENTIAL./' \
      -e 's/ORGANIZATION SEQUENTIAL.*//' > EXEC85.cob
cobc -x -std=cobol85 EXEC85.cob

for MODULE in $MODULES; do
  sed "s/@MODULE@/$MODULE/" "$OSC/EXEC85.conf.in" > EXEC85.conf
  ./EXEC85
  # published workarounds for a few IF/IX programs (opensource-cobol ifedit.sh)
  cp newcob.tmp newcob.tmp2
  sed -e 's/^061200.*IF1194.*/rogerw     COMPUTE WS-NUM = FUNCTION MAX (4 0 5 3 7)\./' \
      -e 's/^050300.*IF1204.*/rogerw     COMPUTE WS-NUM = FUNCTION MEAN (4 0 5 3 7)\./' \
      -e 's/^050000.*IF1214.*/rogerw     COMPUTE WS-NUM = FUNCTION MEDIAN (4 0 5 3 7)\./' \
      -e 's/^052200.*IF1224.*/rogerw     COMPUTE WS-NUM = FUNCTION MIDRANGE (4 0 5 3 7)\./' \
      -e 's/^061500.*IF1234.*/rogerw     COMPUTE WS-NUM = FUNCTION MIN (4 0 5 3 7)\./' \
      -e 's/^054900.*IF1284.*/rogerw     COMPUTE WS-INT = FUNCTION ORD-MAX (4 0 5 3 7)\./' \
      -e 's/^055200.*IF1294.*/rogerw     COMPUTE WS-INT = FUNCTION ORD-MIN (4 0 5 3 7)\./' \
      -e 's/^049800.*IF1324.*/rogerw     COMPUTE WS-NUM = FUNCTION RANGE (4 0 5 3 7)\./' \
      -e 's/^053100.*IF1374.*/rogerw     COMPUTE WS-NUM = FUNCTION STANDARD-DEVIATION (4 0 5 3 7)\./' \
      -e 's/^049800.*IF1384.*/rogerw     COMPUTE WS-NUM = FUNCTION SUM (4 0 5 3 7)\./' \
      -e 's/^012250.*IX1104.*/rogerw 01  STATUS-TEST-10          PIC 9 VALUE ZERO\./' \
      -e 's/^000200.*K2SEA4.*/rogerw     GO TO PARA-4\./' \
      -e 's/^052500.*IF1414.*/rogerw     COMPUTE WS-NUM = FUNCTION VARIANCE (4 0 5 3 7)\./' \
      < newcob.tmp2 > newcob.tmp
  rm -f newcob.tmp2
  cp "$OSC/expand.pl" . && tr -d '\r' < expand.pl > x.pl && mv x.pl expand.pl
  perl expand.pl newcob.tmp
  echo "module $MODULE: $(ls $MODULE/*.CBL 2>/dev/null | wc -l) programs"
done

# move results out (cumulative: copy/copyalt shared, one dir per module)
for d in copy copyalt $MODULES; do
  [ -d "$d" ] || continue
  mkdir -p "$NIST/$d"
  cp -r "$d"/. "$NIST/$d/"
done
echo "written to $NIST"
