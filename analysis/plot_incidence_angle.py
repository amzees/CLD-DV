#!/usr/bin/env python3
"""Does the digitiser drop primary-muon tracker hits by incidence angle?

Pools every radius point found under sim/ and reco/.
"""
import glob
import math
import os
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from podio.root_io import Reader

SIM_GLOB = "sim/*_SIM.edm4hep.root"
PAIRS_COLL = [
    ("InnerTrackerBarrelCollection", "ITrackerHits"),
    ("OuterTrackerBarrelCollection", "OTrackerHits"),
]
MATCH_MM = 0.5

TITLE = ("Digitisation vs incidence angle, primary muon hits, inner + outer tracker - "
         "CLD Displaced Vertices, all radii, p(mu) = 10 GeV")
STEM = "incidence_angle_muons_all_radii"

user = os.environ.get("USER", "")
OUTDIR = f"/eos/user/{user[0]}/{user}/llp-dvs/plots" if user else "plots"


def rec_for(sim_path):
    base = os.path.basename(sim_path).replace("_SIM.edm4hep.root", "")
    return os.path.join("reco", base + "_REC.edm4hep.root")


def radius_of(path):
    m = re.search(r"r([0-9p]+)_p", os.path.basename(path))
    return float(m.group(1).replace("p", ".")) if m else 0.0


def collect(sim_path, rec_path, r_dv):
    rows = []
    for sv, rv in zip(Reader(sim_path).get("events"), Reader(rec_path).get("events")):
        for sim_coll, digi_coll in PAIRS_COLL:
            digi = [(h.getPosition().x, h.getPosition().y, h.getPosition().z)
                    for h in rv.get(digi_coll)]
            for h in sv.get(sim_coll):
                try:
                    mc = h.getParticle()
                    if abs(mc.getPDG()) != 13 or mc.getGeneratorStatus() != 1:
                        continue
                except Exception:
                    continue
                p, m = h.getPosition(), h.getMomentum()
                r = math.hypot(p.x, p.y)
                pmag = math.sqrt(m.x**2 + m.y**2 + m.z**2)
                if r == 0 or pmag == 0:
                    continue
                cos_psi = abs((m.x * p.x + m.y * p.y) / (pmag * r))
                psi = math.degrees(math.acos(min(1.0, cos_psi)))
                kept = any(math.dist((p.x, p.y, p.z), d) < MATCH_MM for d in digi)
                rows.append((psi, r, kept, r_dv))
    return rows


def layer_ticks(radii, tol=50.0):
    groups = []
    for r in sorted(radii):
        if groups and r - groups[-1][-1] <= tol:
            groups[-1].append(r)
        else:
            groups.append([r])
    return [round(sum(g) / len(g)) for g in groups]


pairs = []
for s in sorted(glob.glob(SIM_GLOB), key=radius_of):
    r = rec_for(s)
    if os.path.exists(r):
        pairs.append((s, r))
    else:
        print(f"skip {s}: no matching {r}")

if not pairs:
    raise SystemExit("No sim/reco pairs found - run this where sim/ and reco/ are.")

rows = []
print(f"{'sample':<16}{'hits':>6}{'kept':>6}{'lost':>6}")
for s, r in pairs:
    these = collect(s, r, radius_of(s))
    k = sum(1 for t in these if t[2])
    print(f"{os.path.basename(s).replace('_SIM.edm4hep.root',''):<16}"
          f"{len(these):>6}{k:>6}{len(these) - k:>6}")
    rows += these

if not rows:
    raise SystemExit("No primary muon hits in any sample.")

kept = [r for r in rows if r[2]]
lost = [r for r in rows if not r[2]]

print(f"\n{len(pairs)} radius points, {len(rows)} primary muon hits: "
      f"{len(kept)} digitised, {len(lost)} dropped")

fig, (ax, ax_h, ax_r) = plt.subplots(1, 3, figsize=(17.5, 5.0))
GREEN, RED = "#2ca02c", "#d62728"

for subset, colour, marker, name in ((kept, GREEN, "o", "digitised"),
                                     (lost, RED, "X", "dropped")):
    if subset:
        ax.scatter([r[1] for r in subset], [r[0] for r in subset],
                   c=colour, marker=marker, s=60, alpha=0.75,
                   edgecolors="white", linewidths=0.6, label=name, zorder=3)

ticks = layer_ticks([r[1] for r in rows])
ax.set_xticks(ticks)
ax.set_xticklabels([str(t) for t in ticks])
span = max(ticks) - min(ticks) if len(ticks) > 1 else max(ticks)
ax.set_xlim(min(ticks) - 0.12 * span, max(ticks) + 0.12 * span)
ax.set_ylim(0, max(r[0] for r in rows) * 1.15)
ax.set_xlabel("hit radius  [mm]")
ax.set_ylabel("incidence angle  [deg]")
ax.grid(alpha=0.3, zorder=0)
ax.legend(fontsize=10, loc="upper right")

all_psi = [r[0] for r in rows]
bins = [i * max(all_psi) / 24.0 for i in range(25)]
if kept:
    ax_h.hist([r[0] for r in kept], bins=bins, color=GREEN, alpha=0.75)
if lost:
    ax_h.hist([r[0] for r in lost], bins=bins, color=RED, alpha=0.75)
ax_h.set_xlabel("incidence angle  [deg]")
ax_h.set_ylabel("hits")
ax_h.grid(axis="y", alpha=0.3)

for subset, colour, marker in ((kept, GREEN, "o"), (lost, RED, "X")):
    if subset:
        ax_r.scatter([r[3] for r in subset], [r[0] for r in subset],
                     c=colour, marker=marker, s=60, alpha=0.75,
                     edgecolors="white", linewidths=0.6, zorder=3)

r_dv = [r[3] for r in rows if r[3] > 0]
if r_dv:
    ax_r.set_xscale("log")
    decades = [t for t in (1, 10, 100, 1000, 10000) if min(r_dv) / 2 <= t <= max(r_dv) * 2]
    if decades:
        ax_r.set_xticks(decades)
        ax_r.set_xticklabels([str(t) for t in decades])
ax_r.set_ylim(0, max(r[0] for r in rows) * 1.15)
ax_r.set_xlabel("DV generation radius  [mm]")
ax_r.set_ylabel("incidence angle  [deg]")
ax_r.grid(alpha=0.3, zorder=0)

fig.suptitle(TITLE, fontsize=10.5)
fig.tight_layout()

written = []
for outdir in (OUTDIR, "."):
    try:
        os.makedirs(outdir, exist_ok=True)
        for ext in ("png", "pdf"):
            path = os.path.join(outdir, f"{STEM}.{ext}")
            fig.savefig(path, dpi=150, bbox_inches="tight")
            written.append(path)
        break
    except OSError as exc:
        print(f"\nCould not write to {outdir}: {exc}")

print("")
for path in written:
    print("wrote", path)
