#!/usr/bin/env python3
"""Per-radius hit, track and vertex summary for the whole scan.

Absorbs what analyse_radius_scan.C did (hit and track counts, without the
ROOT dependency) into the vertex-level summary, so one CSV carries all
three stages on a shared radius axis.

Writes:
  vtx/scan_report.csv       one row per sample; keeps the radius/n_gen/
                            n_2tracks/n_vertex names plot_efficiency.py wants
  vtx/vertex_distances.csv  one row per reconstructed vertex
"""
import argparse
import csv
import glob
import math
import os
import re

from podio.root_io import Reader

VTX_COLL = "HelixPairVertices"
TRK_COLL = "SiTracks_Refitted"      # what the vertexer uses
TRK_CT = "SiTracksCT"               # conformal tracking's raw output
SUMMARY = "vtx/scan_report.csv"
LONG = "vtx/vertex_distances.csv"

# subdetector -> (simulated collection, digitised collection)
SUB = {
    "vxd":   ("VertexBarrelCollection",       "VXDTrackerHits"),
    "inner": ("InnerTrackerBarrelCollection", "ITrackerHits"),
    "outer": ("OuterTrackerBarrelCollection", "OTrackerHits"),
}

ap = argparse.ArgumentParser()
ap.add_argument("--max-events", type=int, default=None,
                help="cap events per sample (for a quick look)")
args = ap.parse_args()


def radius_of(path):
    m = re.search(r"r([0-9p]+)_p", os.path.basename(path))
    return float(m.group(1).replace("p", ".")) if m else 0.0


def quantile(sorted_vals, p):
    """Same convention as check_truth_distance.py, so numbers agree."""
    if not sorted_vals:
        return None
    return sorted_vals[min(int(p * len(sorted_vals)), len(sorted_vals) - 1)]


def truth_vertex(event):
    for part in event.get("MCParticles"):
        if abs(part.getPDG()) == 13 and part.getGeneratorStatus() == 1:
            return part.getVertex()
    return None


def size(event, name):
    try:
        return len(event.get(name))
    except Exception:
        return 0


files = sorted(glob.glob("vtx/*_VTX.edm4hep.root"), key=radius_of)
if not files:
    raise SystemExit("nothing in vtx/ - run the vertexing loop first")

summary_rows, long_rows = [], []

for vtx_path in files:
    tag = os.path.basename(vtx_path).replace("_VTX.edm4hep.root", "")
    rec_path = os.path.join("reco", tag + "_REC.edm4hep.root")
    sim_path = os.path.join("sim", tag + "_SIM.edm4hep.root")
    radius = radius_of(vtx_path)

    # ---- hits and tracks, from REC (and SIM when present) ----------------
    n_gen = n_2trk = n_0trk = n_1trk = 0
    tracks_total = tracks_ct_total = 0
    sim_tot = {k: 0 for k in SUB}
    digi_tot = {k: 0 for k in SUB}
    have_sim = os.path.exists(sim_path)

    if os.path.exists(rec_path):
        rec_events = Reader(rec_path).get("events")
        sim_events = Reader(sim_path).get("events") if have_sim else None
        stream = zip(sim_events, rec_events) if have_sim else ((None, e) for e in rec_events)
        for sev, rev in stream:
            if args.max_events and n_gen >= args.max_events:
                break
            n_gen += 1
            ntrk = size(rev, TRK_COLL)
            tracks_total += ntrk
            tracks_ct_total += size(rev, TRK_CT)
            if ntrk == 0:
                n_0trk += 1
            elif ntrk == 1:
                n_1trk += 1
            else:
                n_2trk += 1
            for key, (sim_coll, digi_coll) in SUB.items():
                digi_tot[key] += size(rev, digi_coll)
                if sev is not None:
                    sim_tot[key] += size(sev, sim_coll)
    else:
        print(f"  (no {rec_path}; hit/track columns unavailable for {tag})")

    # ---- vertices --------------------------------------------------------
    n_vertex = 0
    dists = []
    n_vtx_events = 0
    for ev in Reader(vtx_path).get("events"):
        if args.max_events and n_vtx_events >= args.max_events:
            break
        n_vtx_events += 1
        vs = list(ev.get(VTX_COLL))
        if not vs:
            continue
        truth = truth_vertex(ev)
        if truth is None:
            continue
        n_vertex += 1
        v = vs[0]
        pos = v.getPosition()
        par = list(v.getParameters())
        d = math.dist((pos.x, pos.y, pos.z), (truth.x, truth.y, truth.z))
        dists.append(d)
        long_rows.append({
            "radius": radius,
            "sample": tag,
            "distance_mm": f"{d:.5f}",
            "vtx_r_mm": f"{math.hypot(pos.x, pos.y):.4f}",
            "vtx_z_mm": f"{pos.z:.4f}",
            "true_r_mm": f"{math.hypot(truth.x, truth.y):.4f}",
            "pair_dca_mm": f"{par[3]:.4f}" if len(par) > 3 else "",
            "mass_gev": f"{par[10]:.4f}" if len(par) > 10 else "",
            "chi2": f"{v.getChi2():.4f}",
        })

    if n_gen == 0:
        n_gen = n_vtx_events

    dists.sort()
    row = {
        "radius": radius,
        "sample": tag,
        "n_gen": n_gen,
    }
    for key in SUB:
        per_ev = (lambda x: x / n_gen if n_gen else 0.0)
        row[f"mean_{key}_sim"] = f"{per_ev(sim_tot[key]):.3f}" if have_sim else ""
        row[f"mean_{key}_digi"] = f"{per_ev(digi_tot[key]):.3f}"
        row[f"surv_{key}"] = (f"{digi_tot[key]/sim_tot[key]:.4f}"
                              if have_sim and sim_tot[key] else "")
    row.update({
        "n_tracks_total": tracks_total,
        "n_tracks_ct_total": tracks_ct_total,
        "mean_tracks": f"{tracks_total/n_gen:.3f}" if n_gen else "",
        "mean_tracks_ct": f"{tracks_ct_total/n_gen:.3f}" if n_gen else "",
        "n_0track": n_0trk,
        "n_1track": n_1trk,
        "n_2tracks": n_2trk,
        "n_vertex": n_vertex,
        "median_mm": f"{quantile(dists, 0.50):.5f}" if dists else "",
        "q68_mm": f"{quantile(dists, 0.68):.5f}" if dists else "",
        "p16_mm": f"{quantile(dists, 0.16):.5f}" if dists else "",
        "p84_mm": f"{quantile(dists, 0.84):.5f}" if dists else "",
        "mean_mm": f"{sum(dists)/len(dists):.5f}" if dists else "",
    })
    summary_rows.append(row)

os.makedirs("vtx", exist_ok=True)
with open(SUMMARY, "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(summary_rows[0].keys()))
    w.writeheader()
    w.writerows(summary_rows)

with open(LONG, "w", newline="") as fh:
    if long_rows:
        w = csv.DictWriter(fh, fieldnames=list(long_rows[0].keys()))
        w.writeheader()
        w.writerows(long_rows)
    else:
        fh.write("radius,sample,distance_mm,vtx_r_mm,vtx_z_mm,true_r_mm,"
                 "pair_dca_mm,mass_gev,chi2\n")

hdr = (f"{'sample':<16}{'radius':>7}{'n_gen':>7}"
       f"{'surv_in':>9}{'surv_out':>9}{'<CT>':>7}{'<fit>':>7}"
       f"{'2trk':>6}{'vtx':>6}{'median':>10}{'p16-p84':>18}")
print(hdr)
print("-" * len(hdr))
for r in summary_rows:
    band = f"{r['p16_mm']}-{r['p84_mm']}" if r["median_mm"] else "-"
    print(f"{r['sample']:<16}{r['radius']:7.0f}{r['n_gen']:>7}"
          f"{r['surv_inner'] or '-':>9}{r['surv_outer'] or '-':>9}"
          f"{r['mean_tracks_ct'] or '-':>7}{r['mean_tracks'] or '-':>7}"
          f"{r['n_2tracks']:>6}{r['n_vertex']:>6}"
          f"{r['median_mm'] or '-':>10}{band:>18}")

print(f"\nwrote {SUMMARY}  ({len(summary_rows)} samples)")
print(f"wrote {LONG}  ({len(long_rows)} vertices)")
