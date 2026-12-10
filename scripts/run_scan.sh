#!/usr/bin/env bash
# Generate + simulate + reconstruct one sample per decay radius.
# Delegates to the tutorial's unmodified run_point.sh, which handles the per-radius
# seed (12345 + 1000*R) and the rN_pM tagging.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$HERE/env.sh"
source "$HERE/config.sh"

cd "$TUT"
mkdir -p logs

echo "=============================================================="
echo " scan start  $(date -Is)"
echo "   radii    : ${RADII[*]}  mm"
echo "   nev      : $NEV per point"
echo "   momentum : $MOMENTUM GeV"
echo "   DETECTOR : ${DETECTOR:?DETECTOR unset}"
echo "   TUT      : $TUT"
echo "=============================================================="

for R in "${RADII[@]}"; do
  echo
  echo "--- r = $R mm ---"
  ./run_point.sh "$R" "$NEV" "$MOMENTUM"
done

echo
echo " scan done  $(date -Is)"
