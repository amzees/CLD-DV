#!/usr/bin/env python3
import argparse
import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

p = argparse.ArgumentParser()
p.add_argument("input", help="vtx/scan_report.csv")
p.add_argument("--name", default="dv_scan")
p.add_argument("--outdir", default="/eos/user/s/singha/llp-dvs/plots")
p.add_argument("--title", default=None)
p.add_argument("--logx", action="store_true", help="log radius axis")
a = p.parse_args()

d = pd.read_csv(a.input).sort_values("radius")

def ratio(num, den):
    return np.divide(num, den, out=np.full(len(d), np.nan, float),
                     where=np.asarray(den) != 0)

d["track_eff"] = ratio(d.n_tracks_total, 2 * d.n_gen)
d["two_track_eff"] = ratio(d.n_2tracks, d.n_gen)
d["eff_tracks"] = ratio(d.n_2tracks, d.n_gen)
d["eff_vtx_given_tracks"] = ratio(d.n_vertex, d.n_2tracks)
d["eff_dv"] = ratio(d.n_vertex, d.n_gen)

# tracker layer radii [mm] — (label, radius)
TRACKER_LAYERS = [("VXD1", 13.0), ("VXD2", 35.0), ("VXD3", 57.0), ("IT1", 127.0)]

fig, (ax0, ax1, ax2) = plt.subplots(3, 1, figsize=(8, 11), sharex=True)

# hits: digitised / simulated -------------------------------------------
for key, lab in (("vxd", "Vertex detector"),
                 ("inner", "Inner tracker"),
                 ("outer", "Outer tracker")):
    col = f"surv_{key}"
    if col in d and d[col].notna().any():
        ax0.plot(d.radius, d[col], "o-", label=lab)
ax0.set_ylabel("Digitised / simulated hits")
ax0.set_ylim(-0.05, 1.05)
ax0.grid(alpha=0.3); ax0.legend()

# tracks: efficiencies ---------------------------------------------------
ax1.plot(d.radius, d.track_eff, "o-", label="track_eff (SiTracks_Refitted)")
ax1.plot(d.radius, d.two_track_eff, "s-", label="two_track_eff (SiTracks_Refitted)")
ax1.set_ylabel("Efficiency")
ax1.set_ylim(0, max(1.05, 1.05 * np.nanmax(d.track_eff)))
ax1.grid(alpha=0.3); ax1.legend()

# vertices ---------------------------------------------------------------
ax2.plot(d.radius, d.eff_tracks, "o-", label="Both tracks reconstructed")
ax2.plot(d.radius, d.eff_vtx_given_tracks, "s-", label="Vertex | tracks")
ax2.plot(d.radius, d.eff_dv, "^-", label="Overall DV")
ax2.set_ylabel("Efficiency")
ax2.set_ylim(0, 1.05)
ax2.set_xlabel(r"Truth DV radius $r_{\rm DV}$ [mm]")
ax2.grid(alpha=0.3); ax2.legend()

# tracker layer radii overlay -------------------------------------------
for ax in (ax1, ax2):
    xlo, xhi = ax.get_xlim()
    for name, rad in TRACKER_LAYERS:
        if not (xlo < rad < xhi):
            continue
        ax.axvline(rad, ls=":", lw=1.2, color="0.35", zorder=0)
        ax.annotate(name, xy=(rad, 1.0),
                    xycoords=("data", "axes fraction"),
                    xytext=(3, -4), textcoords="offset points",
                    rotation=90, va="top", ha="left",
                    fontsize=7.5, color="0.35")

if a.logx:
    ax2.set_xscale("log")
if a.title:
    fig.suptitle(a.title)
fig.tight_layout()

os.makedirs(a.outdir, exist_ok=True)
stem = os.path.join(a.outdir, os.path.splitext(a.name)[0])
for ext, kw in (("pdf", {}), ("png", {"dpi": 200})):
    path = f"{stem}.{ext}"
    fig.savefig(path, **kw)
    print(path)
plt.close(fig)
