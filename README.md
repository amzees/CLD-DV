# FCC-ee displaced-vertex pipeline (CLD)

Generation, full simulation, conformal tracking and two-track vertex finding for
displaced `X -> mu+ mu-` decays in CLD, scanned over decay radius, with efficiency,
bias and resolution plots.

This repository holds **only the scan driver and the analysis**. The detector
configuration, the generator and the vertex finder are upstream projects, cloned and
patched by `bootstrap.sh`:

| | |
|---|---|
| [DisplacedVertexTutorial-FCCee](https://github.com/sarahlouisewilliams/DisplacedVertexTutorial-FCCee) | generator, full-sim and reco drivers (Sarah Williams) |
| [DisplacedVertexing](https://github.com/mahmoudali2/DisplacedVertexing) | `HelixPairVertexFinder` (Mahmoud Althakeel) |
| [CLDConfig](https://github.com/key4hep/CLDConfig) | CLD reconstruction, incl. conformal tracking |
| [k4Reco](https://github.com/key4hep/k4Reco) | native reco components |

---

## Install

On lxplus, with `/cvmfs` available:

```bash
git clone <this repo> CLD-DV
cd CLD-DV
./bootstrap.sh          # clone the four repos at pinned commits, apply patches, verify
source env.sh           # pinned Key4hep stack + DETECTOR + $TUT, $DV
./build.sh              # build the vertexer and the generator
```

`bootstrap.sh` refuses to continue if a patch does not apply or an edit did not land,
so a silent half-install is not possible.

If you already have the upstream clones elsewhere, point at them instead of
re-cloning:

```bash
export TUT=~/llp-dv/DisplacedVertexTutorial-FCCee
export DV=~/llp-dv/DisplacedVertexing
source env.sh
```

### What the patches do

Three patches in `patches/`, applied to three different repositories. All three are
required; the pipeline produces wrong results or no results without them.

**`0002` — CLDConfig, `MaxCellAngle` and `MaxCellAngleRZ` 0.1 -> 0.5 in the
`"Displaced"` step.** With CLD's defaults a decay at r = 100 mm yields *zero*
reconstructed tracks. Conformal tracking maps `(x,y) -> (x/r^2, y/r^2)`, under which a
circle through the origin becomes a straight line; a displaced track's circle does not
pass through the origin, so it maps to a circle, and the near-collinearity requirement
rejects it. With no vertex-detector hits the first four tracking steps build nothing
and `Tracker` only extends tracks that do not exist, leaving `Displaced` as the only
step that can create these tracks. The same wall and the same fix are documented in
G. Sadowski's CLD HNL study (March 2025).

Two caveats that travel with this number: the fake rate stays at 10-20%, which is
near-free for a two-muon gun but bites in real physics events; and efficiency still
falls with displacement, with a ceiling around 600 mm. This is compensation, not a
cure. **Every efficiency quoted from this repository is for this configuration, not
for CLD's default.**

**`0003` — DisplacedVertexing, wrap three `edm4hep::TrackState` constants in
`static_cast<int>`.** All three components set a Gaudi property default from a named
constant that is declared with a value but never defined out of line.
`Gaudi::Property`'s constructor takes its default *by reference*, and binding a
reference needs an address, so the link fails with
`undefined symbol: _ZN7edm4hep10TrackState10AtFirstHitE`. The cast forces
lvalue-to-rvalue conversion, so the constant is read as a compile-time value.
Defaults are unchanged (2, 2, 1). All three files must be patched -- they link into
one module, so fixing only `HelixPairVertexFinder.cpp` moves the error to `AtIP` in
the graph finder. Whether you hit this at all depends on EDM4hep version and
optimisation level, which is why it is not caught upstream.

**`0001` — tutorial, `inspect_file.sh`** drops `podio-dump -l`, which is not valid in
current podio and prints a bare usage line.

### Upstream drift

`patches/PINNED_SHAS` records the exact commits the patches were cut against, and
`bootstrap.sh` checks those out. If you deliberately move to newer upstream, re-cut
the patches with `make_patches.sh` or apply with `git apply --3way` to get conflict
markers rather than a refusal. Do not paste the edits in by hand: patch `0002`
targets a block that is easy to match too broadly, and a near-miss is silent.

---

## Run

Edit `config.sh` -- radii, events per point, momentum, and the vertexer's state
location and field. Nothing else needs changing.

```bash
source env.sh
./scripts/run_scan.sh                                    # gen + sim + reco, per radius
./scripts/run_vertexer.sh                                # HelixPairVertexFinder
python3 analysis/scan_report.py                          # -> both CSVs
python3 analysis/plot_scan.py vtx/scan_report.csv --name dv_scan_eff
python3 analysis/plot_response_resolution.py vtx/vertex_distances.csv --name dv_scan
```

| step | reads | writes |
|---|---|---|
| `run_scan.sh` | — | `samples/ sim/ reco/ logs/`, one `rN_pM` tag per radius |
| `run_vertexer.sh` | `reco/*_REC.edm4hep.root` | `vtx/*_VTX.edm4hep.root`, `logs/*_vtx.log` |
| `scan_report.py` | `vtx/*_VTX`, plus `reco/` and `sim/` by tag | `vtx/scan_report.csv`, `vtx/vertex_distances.csv` |
| `plot_scan.py` | `scan_report.csv` | hits / tracks / efficiency, 3 panels |
| `plot_response_resolution.py` | `vertex_distances.csv` | Delta-r histograms, bias and resolution |

All outputs land in `$TUT`, not in this repository.

`scan_report.py` is the only CSV producer, writing both files in one pass, which is
why `n_vertex` in the summary equals the row count per radius in the long file. It
needs `reco/` and `sim/` present, not just `vtx/`: a missing REC file leaves the hit
and track columns blank and silently falls back to `n_gen = n_vtx_events`. Re-running
it is cheap -- it only reads existing ROOT files.

`run_scan.sh` uses `set -euo pipefail`, so one failed point aborts the rest; that is
deliberate, since an aborted scan saves hours of Geant4. `run_vertexer.sh` does not,
since there one failure should not cost the other radii.

A full scan is hours. Launch it under `tmux` or `screen`, and check progress by
files rather than by `ps` -- lxplus is a node pool, so `ps` only sees the node you
logged into while AFS home is shared:

```bash
ls -1 reco/*_REC.edm4hep.root | wc -l
```

---

## Smoke test

Before a scan, run one radius at 10 events and check the pair mass. This exercises
generator, Geant4 transport, track fit and the momenta reconstructed at the vertex in
a single number, which is a better first check than vertex position -- position can
come out right by a well-placed accident, mass cannot.

```bash
source env.sh
cd "$TUT"
./run_point.sh 100 10 10
k4run "$DV/options/runHelixPairVertexing.py" \
  --inputFile reco/r100_p10_REC.edm4hep.root \
  --outputFile r100_smoke_VTX.edm4hep.root \
  --inputTracks SiTracks_Refitted --stateLocation 2 --field 2.0
python3 "$LLP_ROOT/analysis/check_tracks.py" reco/r100_p10_REC.edm4hep.root
```

Expected, for two 10 GeV muons with a 1 rad opening:

| quantity | expect | if wrong |
|---|---|---|
| `r = sqrt(x^2+y^2)` | ~100 mm | wrong `--stateLocation` or `--field` |
| pair mass, `parameters[10]` | ~9.6 GeV | kinematics broken upstream |
| `parameters[8]` | -1 | not an opposite-charge pair |
| `chi2` | >= 0, `ndf` = 1 | -1 means the states carried no covariance |

`m^2 = 2 p^2 (1 - cos theta) = 2 x 100 x (1 - 0.5403) = 91.9 GeV^2`, so m = 9.59 GeV,
which by construction is the mass of the generator's invisible parent.

---

## If it breaks

| symptom | cause |
|---|---|
| `undefined symbol: _ZN7edm4hep10TrackState...` | patch `0003` not applied, or only to one of the three components |
| `podio-dump` prints only its usage line | patch `0001` not applied |
| `source env.sh` prints a blank `DETECTOR` | **stop.** A wrong geometry corrupts surface lookup with no error at all |
| `k4run` cannot find `HelixPairVertexFinder` | `./build.sh` not run, or built against a different stack than you are running |
| `run_reco.sh`: `CLDReconstruction.py` not found | `CLDConfig` not cloned *inside* the tutorial directory |
| **`SiTracks_Refitted` has 0 entries** | patch `0002` not applied. Do not touch the vertexer cuts -- it cannot invent tracks |
| `Helix built for 0 of N tracks` (at DEBUG) | no track state at `StateLocation` |
| vertices found but far from truth | `--stateLocation 1` instead of 2, or wrong `--field` |
| no vertices despite 2 tracks/event | `MaxPairDCA = 5 mm` too tight; raise it, then check `parameters[8]` |

---

## Layout

```
bootstrap.sh      clone at pinned SHAs, apply patches, verify
build.sh          build vertexer + generator
make_patches.sh   re-cut the patches from a working tree (maintainer)
env.sh            pinned stack, DETECTOR, $TUT, $DV
config.sh         radii, events, momentum, vertexer settings
patches/          three patches + PINNED_SHAS
scripts/          run_scan.sh, run_vertexer.sh
analysis/         scan_report.py, plot_scan.py, plot_response_resolution.py, ...
results/          committed summary CSVs -- regenerate every figure without rerunning
external/         gitignored: the upstream clones
```

`run_scan.sh` here is a thin driver over the tutorial's **unmodified** `run_point.sh`,
which handles the reproducible per-radius seed (`12345 + round(1000*R)`) and the
`rN_pM` tagging. The dependency chain is
`run_scan.sh -> run_point.sh -> generate_dv_sample, run_fullsim.sh, run_reco.sh`.
