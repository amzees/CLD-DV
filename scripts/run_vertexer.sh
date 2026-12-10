#!/usr/bin/env bash
# HelixPairVertexFinder over every reco file.
# NOTE: deliberately no -e. One failed radius should not abort the rest.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$HERE/env.sh"
source "$HERE/config.sh"

cd "$TUT"
mkdir -p vtx logs

for f in reco/*_REC.edm4hep.root; do
  tag=$(basename "$f" _REC.edm4hep.root)
  out="vtx/${tag}_VTX.edm4hep.root"
  printf '%-20s ' "$tag"
  if k4run "$DV/options/runHelixPairVertexing.py" \
       --inputFile "$f" --outputFile "$out" \
       --inputTracks "$INPUT_TRACKS" \
       --stateLocation "$STATE_LOCATION" \
       --field "$FIELD" \
       > "logs/${tag}_vtx.log" 2>&1; then
    echo "-> $out"
  else
    echo "FAILED  (logs/${tag}_vtx.log)"
  fi
done
