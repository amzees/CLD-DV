# FCC-ee displaced-vertex pipeline (CLD)

Generation, full simulation, conformal tracking and vertex finding for
displaced particle gun dimuon decays in CLD, scanned over decay radius, with efficiency,
bias and resolution plotting scripts.

This repository holds **only the radius scan driver and the analysis scripts**. The detector
geometry, the generator and the vertex finder are external dependencies, cloned and
patched by `bootstrap.sh`:

| | |
|---|---|
| [DisplacedVertexTutorial-FCCee](https://github.com/sarahlouisewilliams/DisplacedVertexTutorial-FCCee) | generator, full-sim, and reco drivers (Sarah Williams) |
| [DisplacedVertexing](https://github.com/mahmoudali2/DisplacedVertexing) | `HelixPairVertexFinder` (Mahmoud Althakeel) |
| [CLDConfig](https://github.com/key4hep/CLDConfig) | CLD reconstruction, including Conformal Tracking |
| [k4Reco](https://github.com/key4hep/k4Reco) | native reco components |

---

## Install

On lxplus,

```bash
git clone https://github.com/amzees/CLD-DV.git
cd CLD-DV
./bootstrap.sh          # clone the four repos at pinned commits, apply patches, verify
source env.sh           # source pinned Key4hep stack (stable 2026-04-08), CLD_o2_v07 geometry, and the path structure for this prokect
./build.sh              # build the event generator and vertexer
```

`bootstrap.sh` will refuse to continue if a patch does not apply or an edit did not land.

If you already have the upstream clones elsewhere, point at them instead of
re-cloning:

```bash
export TUT=~/llp-dv/DisplacedVertexTutorial-FCCee
export DV=~/llp-dv/DisplacedVertexing
source env.sh
```

### Patches

Three patches in `patches/`, applied to three different repositories. All three are
required; the pipeline produces wrong results or no results without them.

**`0001` — tutorial, `inspect_file.sh`** drops the flag `podio-dump -l`, which is not valid in
current podio.

**`0002` — CLDConfig, `MaxCellAngle` and `MaxCellAngleRZ` 0.1 -> 0.5 in the
`"Displaced"` step.** Conformal Tracking maps circles passing through the origin to 
straight lines, but displaced tracks become circles in conformal space. These two 
parameters set how much a track is allowed to bend in conformal space. This fix is 
documented in [G. Sadowski's CLD HNL study](https://indico.in2p3.fr/event/36609/contributions/158059/attachments/93821/143818/HNL_GSadowski.pdf) 
(March 2025). No tracks are reconstructed without this.

**`0003` — DisplacedVertexing, wrap three `edm4hep::TrackState` constants in
`static_cast<int>`.** Without it the module does not link, failing with
`undefined symbol: _ZN7edm4hep10TrackState10AtFirstHitE`. The property defaults are
unchanged; all three components must be patched, not just `HelixPairVertexFinder.cpp`..

#### Note:

`patches/PINNED_SHAS` records the exact commits for the upstream repos that these 
patches were designed for, and `bootstrap.sh` checks those out. If you do want to 
use the newest versions of the upstream repos, the code might shift enough for the 
patches to not work. Clone the repos and edit the files by hand for the tutorial, 
CLDConfig, and DisplacedVertexing fixes, then

```bash
export TUT=~/llp-dv/DisplacedVertexTutorial-FCCee
export DV=~/llp-dv/DisplacedVertexing
./make_patches.sh
git commit -am "Re-cut patches against newer upstream"
```

You can also use  `git apply --3way` to get conflict markers. Do not paste in the 
edits by hand.

---

## Run

Edit `config.sh` to configure radii, events per point, momentum, and the vertexer's state
location and field.

```bash
source env.sh
./scripts/run_scan.sh                                    # gen + sim + reco, per radius
./scripts/run_vertexer.sh                                # HelixPairVertexFinder
python3 analysis/scan_report.py                          # writes both CSVs
python3 analysis/plot_scan.py vtx/scan_report.csv --name dv_scan_eff  # writes efficiency plots
python3 analysis/plot_response_resolution.py vtx/vertex_distances.csv --name dv_scan  # writes 
```

| step | reads | writes |
|---|---|---|
| `run_scan.sh` | — | `samples/ sim/ reco/ logs/`, with tag `rN_pM` for radius `N` and muon momentum `M` |
| `run_vertexer.sh` | `reco/*_REC.edm4hep.root` | `vtx/*_VTX.edm4hep.root`, `logs/*_vtx.log` |
| `scan_report.py` | `vtx/*_VTX`, plus `reco/` and `sim/` by tag | `vtx/scan_report.csv`, `vtx/vertex_distances.csv` |
| `plot_scan.py` | `scan_report.csv` | hits / track efficiency / vertex efficiency plots |
| `plot_response_resolution.py` | `vertex_distances.csv` | Delta-r histograms, bias and resolution |

All outputs land in the DisplacedVertexTutorial-DCCee directory (`$TUT`), not in this repository.

`scan_report.py` is the only CSV producer, writing both files in one pass, which is
why `n_vertex` in the summary equals the row count per radius in the long file. It
needs `reco/` and `sim/` present, not just `vtx/`: a missing REC file leaves the hit
and track columns blank and silently falls back to `n_gen = n_vtx_events`. Re-running
it is cheap -- it only reads existing ROOT files.

`run_scan.sh` uses `set -euo pipefail`, so it aborts if one radius point fails.
`run_vertexer.sh` does not.

A full scan will probably take several hours. Launch it under `tmux` or `screen`, 
and check progress by files:

```bash
ls -1 reco/*_REC.edm4hep.root | wc -l
```

---

## Smoke test

Before a scan, run one radius at 10 events and check the dimuon invariant mass.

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

| quantity | expect |
|---|---|
| `r = sqrt(x^2+y^2)` | ~100 mm |
| pair mass, `parameters[10]` | ~9.6 GeV |
| `parameters[8]` | -1 |
| `chi2` | >= 0, `ndf` = 1 |

---

## Debugging stuff

| symptom | cause |
|---|---|
| `undefined symbol: _ZN7edm4hep10TrackState...` | patch `0003` not applied, or only to one of the three components |
| `podio-dump` prints only its usage line | patch `0001` not applied |
| `source env.sh` prints a blank `DETECTOR` | The detector geometry is wrong |
| `k4run` cannot find `HelixPairVertexFinder` | `./build.sh` not run, or built against a different stack |
| `run_reco.sh`: `CLDReconstruction.py` not found | `CLDConfig` not cloned *inside* the tutorial directory |
| **`SiTracks_Refitted` has 0 entries** | patch `0002` not applied |
| `Helix built for 0 of N tracks` (at DEBUG) | no track state at `StateLocation` |
| vertices found but far from truth | `--stateLocation 1` instead of 2, or wrong `--field` |
| no vertices despite 2 tracks/event | `MaxPairDCA = 5 mm` too tight, so raise it, then check `parameters[8]` |

---

## Repo layout

```
bootstrap.sh                                clone pinned repos, apply patches, verify
build.sh                                    build vertexer + generator
make_patches.sh                             re-cut the patches from a working tree (for maintenance)
env.sh                                      pinned stack, detector geometry, environment variables
config.sh                                   radii, events, momentum, vertexer settings
patches/                                    three patches
scripts/                                    run_scan.sh, run_vertexer.sh
analysis/                                   scan_report.py, plot_scan.py, plot_response_resolution.py, and some other tests
results/                                    committed summary CSVs to regenerate every figure without rerunning
Aman Singh Part III Project Project Report  pretty self explanatory, walks through entire pipeline, methodology, results, and extensions
```

I will keep committing stuff to this repo as the pipeline extends. Right now, 
I'm working on setting up the Combinatorial Track Finder tracking algorithm in [DisplacedVertexing](https://github.com/mahmoudali2/DisplacedVertexing) to replace Conformal Tracking, and will be 
extending the functionality to be able to vary the opening angle, `z_DV`, and muon momenta.
