#!/usr/bin/env python3
"""Vertex response (bias) and resolution vs truth decay radius, from signed radial residuals.

Reads vtx/vertex_distances.csv (one row per reconstructed vertex) and forms

    dr = vtx_r_mm - true_r_mm        [converted to micrometres]

Because the generator puts the decay at a fixed radius with the production point at
the origin, true_r_mm is L_xy(truth) and vtx_r_mm is L_xy(reco), so sigma(dr) is
sigma(L_xy) -- the quantity a displaced-vertex analysis cuts on. Note this is a floor:
L_xy is measured from the nominal origin, not from a reconstructed primary vertex.

Writes two figures:

  <name_>histograms.{pdf,png}            one panel per radius, with the core Gaussian fit
  <name_>response_resolution.{pdf,png}   bias and resolution vs radius

The histograms are produced first by design: the per-radius Gaussian fits they display
are what the response/resolution figure plots. (Strictly the dependency is on the fit
table rather than on the image, so the fits are computed once and shared.)

Fitting follows the ALLEGRO thesis convention (amzees/allegro-pfn-reco,
allegro_reco.ipynb), with two deliberate departures, both documented below.

usage: plot_response_resolution.py vtx/vertex_distances.csv
"""
import argparse
import os

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.optimize import curve_fit

# ---------------------------------------------------------------- settings --
CORE_QLO, CORE_QHI = 10.0, 90.0      # core window, as in the thesis
BIN_WIDTH = 25.0                     # micrometres, common to every radius
XLO, XHI = -1000.0, 1000.0           # display range; tails are clipped into edge bins
TRACKER_LAYERS = [("VXD1", 13.0), ("VXD2", 35.0), ("VXD3", 57.0), ("IT1", 127.0)]

# Tail entries are moved to the boundary rather than dropped, so the end bins are
# underflow/overflow buckets: their height says how much lies beyond, not where.
# All statistics below are computed on the UNCLIPPED data.


# ------------------------------------------------------------------ fitting --
def gauss(x, amplitude, mean, sigma):
    return amplitude * np.exp(-0.5 * ((x - mean) / np.maximum(sigma, 1e-12)) ** 2)


def fit_gaussian_to_core(values, bin_edges):
    """Gaussian fitted to the 10-90 core of the binned distribution.

    Returns None if the fit does not converge -- the caller then falls back to
    robust statistics. Note we do NOT apply the notebook's two gates:

      * its ``mu_fit > 0`` test suits an energy ratio centred on 1; dr is a signed
        residual that may legitimately be negative
      * its ``chi2_red > 4`` test sent r = 20 mm from the fitted sigma (the actual
        core) to the sample standard deviation (destroyed by outliers), i.e. to the
        worse estimator. We fall back only on genuine fit failure.
    """
    values = np.asarray(values, dtype=float)
    values = values[np.isfinite(values)]
    if values.size < 5:
        return None

    low, high = np.percentile(values, [CORE_QLO, CORE_QHI])
    counts, edges = np.histogram(values, bins=bin_edges)
    centres = 0.5 * (edges[:-1] + edges[1:])
    in_core = (centres >= low) & (centres <= high) & (counts > 0)
    core_x, core_y = centres[in_core], counts[in_core].astype(float)
    if core_x.size < 3:
        return None

    weights = 1.0 / np.sqrt(np.maximum(core_y, 1.0))         # Poisson
    amplitude_0 = float(np.max(core_y))
    mean_0 = float(np.sum(core_x * core_y) / np.sum(core_y))
    sigma_0 = float(np.sqrt(np.sum(core_y * (core_x - mean_0) ** 2) / np.sum(core_y)))
    if not np.isfinite(sigma_0) or sigma_0 <= 1e-6:
        sigma_0 = 1.0

    try:
        popt, _ = curve_fit(gauss, core_x, core_y,
                            p0=[amplitude_0, mean_0, sigma_0],
                            sigma=weights, absolute_sigma=True, maxfev=20000,
                            bounds=([0.0, -np.inf, 1e-6], [np.inf, np.inf, np.inf]))
    except Exception:
        return None

    amplitude, mean, sigma = (float(v) for v in popt)
    pulls = (core_y - gauss(core_x, amplitude, mean, sigma)) / np.sqrt(np.maximum(core_y, 1.0))
    chi2_red = float(np.sum(pulls ** 2) / max(len(core_x) - 3, 1))
    return dict(amplitude=amplitude, mean=mean, sigma=sigma,
                chi2_red=chi2_red, n_core_bins=int(core_x.size),
                core_low=float(low), core_high=float(high))


def robust_statistics(values):
    """Median and w68 = (q84 - q16)/2, used when the fit fails.

    For a Gaussian the 15.865th and 84.135th percentiles sit at mean -/+ sigma, so
    w68 equals sigma; for a non-Gaussian distribution it is the half-width of the
    central 68% and degrades gracefully instead of being dragged by tails.
    """
    values = np.asarray(values, dtype=float)
    values = values[np.isfinite(values)]
    low, high = np.percentile(values, [15.865, 84.135])
    core_low, core_high = np.percentile(values, [CORE_QLO, CORE_QHI])
    return dict(median=float(np.median(values)), w68=float((high - low) / 2.0),
                core_low=float(core_low), core_high=float(core_high))


def measure(frame):
    """One row of observables per radius, fit where possible."""
    bins = int(round((XHI - XLO) / BIN_WIDTH))
    bin_edges = np.linspace(XLO, XHI, bins + 1)

    rows = []
    for radius in np.sort(frame.radius.unique()):
        values = frame.dr[frame.radius == radius].values
        robust = robust_statistics(values)
        fit = fit_gaussian_to_core(values, bin_edges)

        if fit is not None:
            mean, sigma = fit["mean"], fit["sigma"]
            # notebook convention: widen the bars when the fit describes the data poorly
            inflation = np.sqrt(max(fit["chi2_red"], 1.0))
        else:
            mean, sigma = robust["median"], robust["w68"]
            inflation = 1.0                                   # no chi2 to inflate by

        n = len(values)
        rows.append(dict(
            radius=float(radius), n=n, fitted=fit is not None, fit=fit,
            mean=mean, sigma=sigma,
            median=robust["median"], w68=robust["w68"],
            chi2_red=(fit["chi2_red"] if fit else np.nan),
            mean_err=sigma / np.sqrt(n) * inflation,
            sigma_err=sigma / np.sqrt(2 * (n - 1)) * inflation,
        ))
    return rows, bin_edges


# ------------------------------------------------------------------ drawing --
def annotate_layers(axis):
    for name, radius in TRACKER_LAYERS:
        low, high = axis.get_xlim()
        if not (low < radius < high):
            continue
        axis.axvline(radius, ls=":", lw=1.1, color="0.35", zorder=0)
        axis.annotate(name, xy=(radius, 1.0), xycoords=("data", "axes fraction"),
                      xytext=(3, -4), textcoords="offset points", rotation=90,
                      va="top", ha="left", fontsize=7.5, color="0.35")


def draw_histograms(frame, rows, bin_edges, title):
    """One panel per radius: the dr distribution and, where it converged, the fit."""
    columns = 5
    axes_rows = int(np.ceil(len(rows) / columns))
    figure, axes = plt.subplots(axes_rows, columns,
                                figsize=(15, 2.5 * axes_rows), sharex=True)

    for axis, row in zip(axes.ravel(), rows):
        values = frame.dr[frame.radius == row["radius"]]
        axis.hist(np.clip(values, XLO, XHI), bins=bin_edges,
                  color=("firebrick" if row["fitted"] else "0.45"), alpha=0.72)
        axis.axvline(0.0, ls=":", color="k", lw=1)            # zero reference, not the median

        if row["fitted"]:
            fit = row["fit"]
            curve_x = np.linspace(XLO, XHI, 1200)
            axis.plot(curve_x, gauss(curve_x, fit["amplitude"], fit["mean"], fit["sigma"]),
                      lw=1.8, color="darkorange")
            label = (f"N={row['n']}\n$\\mu$={fit['mean']:.1f} $\\mu$m\n"
                     f"$\\sigma$={fit['sigma']:.1f} $\\mu$m\n"
                     f"$\\chi^2_{{red}}$={fit['chi2_red']:.2f}")
        else:
            label = (f"N={row['n']}\nfit failed\n"
                     f"median={row['median']:.1f} $\\mu$m\n"
                     f"$w_{{68}}$={row['w68']:.1f} $\\mu$m")

        axis.text(0.03, 0.95, label, transform=axis.transAxes, fontsize=6.5, va="top")
        axis.set_title(rf"$r_{{\rm truth}}={row['radius']:g}$ mm", fontsize=9,
                       color=("k" if row["fitted"] else "0.35"))
        axis.set_xlim(XLO, XHI)
        axis.tick_params(labelsize=6)
        axis.grid(alpha=0.25, ls="--")

    for axis in axes.ravel()[len(rows):]:
        axis.axis("off")
    for axis in axes[-1]:
        axis.set_xlabel(r"$\Delta r$ [$\mu$m]", fontsize=8)

    figure.suptitle(title or r"$\Delta r = r_{\rm reco} - r_{\rm truth}$", fontsize=12)
    figure.tight_layout(rect=[0, 0, 1, 0.96])
    return figure


def draw_response_resolution(rows, title):
    """Bias and resolution vs radius, from the fits drawn in the histogram figure."""
    table = pd.DataFrame([{k: v for k, v in r.items() if k != "fit"} for r in rows])
    fitted = table[table.fitted]
    failed = table[~table.fitted]

    figure, (bias_axis, resolution_axis) = plt.subplots(2, 1, figsize=(8, 7), sharex=True)

    bias_axis.errorbar(fitted.radius, fitted["mean"], yerr=fitted.mean_err,
                       fmt="o-", color="darkorange", capsize=3, label="Gaussian fit")
    if len(failed):
        bias_axis.errorbar(failed.radius, failed["mean"], yerr=failed.mean_err,
                           fmt="o", mfc="none", color="0.45", capsize=3,
                           label="fit failed: median")
    bias_axis.axhline(0.0, ls=":", color="k")
    bias_axis.set_ylabel(r"Bias  $\mu(\Delta r)$  [$\mu$m]")
    bias_axis.legend(fontsize=7)

    resolution_axis.errorbar(fitted.radius, fitted.sigma, yerr=fitted.sigma_err,
                             fmt="s-", color="firebrick", capsize=3, label="Gaussian fit")
    if len(failed):
        resolution_axis.errorbar(failed.radius, failed.sigma, yerr=failed.sigma_err,
                                 fmt="s", mfc="none", color="0.45", capsize=3,
                                 label=r"fit failed: $w_{68}$")
    resolution_axis.set_ylabel(r"Resolution  $\sigma(\Delta r)$  [$\mu$m]")
    resolution_axis.set_xlabel(r"Truth DV radius $r_{\rm DV}$ [mm]")
    resolution_axis.legend(fontsize=7)

    for axis in (bias_axis, resolution_axis):
        axis.grid(alpha=0.3)
        annotate_layers(axis)

    if title:
        figure.suptitle(title, fontsize=12)
        figure.tight_layout(rect=[0, 0, 1, 0.96])
    else:
        figure.tight_layout()
    return figure


# --------------------------------------------------------------------- main --
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input", help="vtx/vertex_distances.csv")
    parser.add_argument("--name", default="",
                        help="optional filename prefix, e.g. --name dv_scan")
    parser.add_argument("--outdir",
                        default="/eos/user/s/singha/llp-dvs/plots/response_resolution")
    parser.add_argument("--title", default=None,
                        help="suptitle for the response/resolution figure")
    args = parser.parse_args()

    frame = pd.read_csv(args.input)
    missing = {"radius", "vtx_r_mm", "true_r_mm"} - set(frame.columns)
    if missing:
        raise SystemExit(f"{args.input} is missing {sorted(missing)}")
    frame["dr"] = (frame.vtx_r_mm - frame.true_r_mm) * 1000.0      # mm -> micrometres

    rows, bin_edges = measure(frame)

    report = pd.DataFrame([{k: v for k, v in r.items() if k != "fit"} for r in rows])
    print(report[["radius", "n", "fitted", "mean", "sigma", "chi2_red",
                  "mean_err", "sigma_err"]].to_string(
                      index=False, float_format=lambda v: f"{v:.2f}"))

    os.makedirs(args.outdir, exist_ok=True)
    prefix = f"{args.name}_" if args.name else ""

    # histograms first: the fits they show are what the second figure plots
    for stem, figure in (("histograms", draw_histograms(frame, rows, bin_edges, None)),
                         ("response_resolution", draw_response_resolution(rows, args.title))):
        for extension in ("pdf", "png"):
            path = os.path.join(args.outdir, f"{prefix}{stem}.{extension}")
            figure.savefig(path, dpi=140)
            print(path)
        plt.close(figure)


if __name__ == "__main__":
    main()
