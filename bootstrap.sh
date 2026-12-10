#!/usr/bin/env bash
# Clone the upstream repos at pinned commits, apply the patches, verify they landed.
# No Key4hep stack needed for this step. Build afterwards with ./build.sh
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/patches/PINNED_SHAS"
mkdir -p "$HERE/external"

clone_at() {   # url  dir  sha
  local url=$1 dir=$2 sha=$3
  [[ -d "$dir/.git" ]] || git clone --quiet "$url" "$dir"
  git -C "$dir" fetch --quiet origin
  git -C "$dir" checkout --quiet --detach "$sha"
  printf '  %-32s %s\n' "$dir" "$(git -C "$dir" rev-parse --short HEAD)"
}

echo "[1/4] cloning at pinned commits"
cd "$HERE/external"
clone_at https://github.com/sarahlouisewilliams/DisplacedVertexTutorial-FCCee.git \
         DisplacedVertexTutorial-FCCee "$TUT_SHA"
clone_at https://github.com/mahmoudali2/DisplacedVertexing.git \
         DisplacedVertexing "$DV_SHA"
# CLDConfig and k4Reco MUST live inside the tutorial directory: run_reco.sh and
# setup.sh reference CLDConfig/CLDConfig/CLDReconstruction.py relative to cwd.
cd DisplacedVertexTutorial-FCCee
clone_at https://github.com/key4hep/CLDConfig.git CLDConfig "$CLDCONFIG_SHA"
clone_at https://github.com/key4hep/k4Reco.git    k4Reco    "$K4RECO_SHA"

cd "$HERE"
T=external/DisplacedVertexTutorial-FCCee
V=external/DisplacedVertexing

echo "[2/4] checking patches apply cleanly"
git -C "$T"            apply --check "$HERE/patches/0001-tutorial-inspect-file-and-reco.patch"
git -C "$T/CLDConfig"  apply --check "$HERE/patches/0002-cldconfig-displaced-maxcellangle.patch"
git -C "$V"            apply --check "$HERE/patches/0003-displacedvertexing-trackstate-static-cast.patch"
echo "  all three apply"

echo "[3/4] applying"
git -C "$T"            apply "$HERE/patches/0001-tutorial-inspect-file-and-reco.patch"
git -C "$T/CLDConfig"  apply "$HERE/patches/0002-cldconfig-displaced-maxcellangle.patch"
git -C "$V"            apply "$HERE/patches/0003-displacedvertexing-trackstate-static-cast.patch"

echo "[4/4] verifying the edits actually landed"

n=$(grep -ho 'static_cast<int>(edm4hep::TrackState::' "$V"/components/*.cpp | wc -l)
[[ "$n" -eq 3 ]] || { echo "  FAIL: expected 3 static_cast wraps, found $n"; exit 1; }
echo "  DisplacedVertexing: 3 TrackState constants wrapped"

if grep -q 'podio-dump -l' "$T/inspect_file.sh"; then
  echo "  FAIL: inspect_file.sh still calls 'podio-dump -l'"; exit 1
fi
echo "  inspect_file.sh: podio-dump -l removed"

python3 - "$T/CLDConfig/CLDConfig/Tracking/ConformalTracking.py" << 'PY'
import re, sys
src = open(sys.argv[1]).read()
blk = re.search(r'"Displaced":\s*\{.*?"functions"', src, re.S)
if not blk:
    sys.exit("  FAIL: Displaced block not found in ConformalTracking.py")
for key in ("MaxCellAngle", "MaxCellAngleRZ"):
    m = re.search(rf'"{key}"\s*:\s*([0-9.]+)', blk.group(0))
    if not m or float(m.group(1)) != 0.5:
        sys.exit(f"  FAIL: {key} = {m.group(1) if m else 'absent'}, expected 0.5")
print("  ConformalTracking Displaced: MaxCellAngle = MaxCellAngleRZ = 0.5")
PY

echo
echo "bootstrap complete.  Next:  source env.sh  &&  ./build.sh"
