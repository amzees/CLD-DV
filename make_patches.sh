#!/usr/bin/env bash
# Run ONCE, on lxplus, against your existing working tree. Cuts the three patches
# and records the upstream commits they apply to.
#
#   export TUT=~/llp-dv/DisplacedVertexTutorial-FCCee
#   export DV=~/llp-dv/DisplacedVertexing
#   ./make_patches.sh
set -euo pipefail
: "${TUT:?set TUT to your DisplacedVertexTutorial-FCCee clone}"
: "${DV:?set DV to your DisplacedVertexing clone}"
OUT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/patches"
mkdir -p "$OUT"

# Tutorial: inspect_file.sh and run_reco.sh only.
#   run_scan.sh      -- NOT patched; replaced by scripts/run_scan.sh in this repo
#   plot_efficiency.py -- add it here only if plot_scan.py has not superseded it
git -C "$TUT" diff -- inspect_file.sh run_reco.sh \
  > "$OUT/0001-tutorial-inspect-file-and-reco.patch"

git -C "$TUT/CLDConfig" diff \
  > "$OUT/0002-cldconfig-displaced-maxcellangle.patch"

git -C "$DV" diff \
  > "$OUT/0003-displacedvertexing-trackstate-static-cast.patch"

cat > "$OUT/PINNED_SHAS" << EOF
# Upstream commits these patches were cut against. bootstrap.sh checks these out.
TUT_SHA=$(git -C "$TUT" rev-parse HEAD)
CLDCONFIG_SHA=$(git -C "$TUT/CLDConfig" rev-parse HEAD)
K4RECO_SHA=$(git -C "$TUT/k4Reco" rev-parse HEAD)
DV_SHA=$(git -C "$DV" rev-parse HEAD)
EOF

echo
wc -l "$OUT"/*.patch
echo
cat "$OUT/PINNED_SHAS"
echo
echo "Sanity: patch 3 should touch all THREE components/*.cpp --"
grep -c '^+++' "$OUT/0003-displacedvertexing-trackstate-static-cast.patch"
