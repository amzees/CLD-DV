#!/usr/bin/env bash
# Run check_truth_distance.py over every vtx/*_VTX file.
# Raw output -> logs/truth_distance/, parsed table -> vtx/resolution_scan.csv
set -uo pipefail

OUT=${1:-vtx/resolution_scan.csv}
RAW=logs/truth_distance

[[ -n "${DV:-}" ]] || { echo "run llpsetup first"; exit 1; }
compgen -G "vtx/*_VTX.edm4hep.root" > /dev/null || { echo "nothing in vtx/"; exit 1; }

mkdir -p "$RAW" "$(dirname "$OUT")"
echo "radius_mm,sample,n_events,n_vertex,median_mm,q68_mm" > "$OUT"

for f in vtx/*_VTX.edm4hep.root; do
  tag=$(basename "$f" _VTX.edm4hep.root)
  radius=$(echo "$tag" | sed -n 's/^r\([0-9p]*\)_p.*/\1/p' | tr 'p' '.')
  log="$RAW/${tag}.txt"

  if ! python3 "$DV/test/check_truth_distance.py" "$f" HelixPairVertices > "$log" 2>&1; then
    echo "$tag: FAILED (see $log)"
    continue
  fi

  n_events=$(sed -n 's/^\([0-9]*\) events.*/\1/p' "$log")
  n_vertex=$(sed -n 's/^[0-9]* events, \([0-9]*\) with a vertex.*/\1/p' "$log")
  median=$(sed -n 's/.*median \([0-9.]*\) mm.*/\1/p' "$log")
  q68=$(sed -n 's/.*68% below \([0-9.]*\) mm.*/\1/p' "$log")

  echo "${radius},${tag},${n_events:-0},${n_vertex:-0},${median:-},${q68:-}" >> "$OUT"
  printf '%-18s %4s events %4s vertices   median %-8s 68%% %-8s\n' \
         "$tag" "${n_events:-?}" "${n_vertex:-0}" "${median:--}" "${q68:--}"
done

{ head -1 "$OUT"; tail -n +2 "$OUT" | sort -t, -k1 -g; } > "${OUT}.tmp" && mv "${OUT}.tmp" "$OUT"

echo
echo "raw output: $RAW/"
echo "table:      $OUT"
