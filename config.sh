#!/usr/bin/env bash
# Scan parameters. This is the only file you need to edit for a different scan.

# Decay radii in mm. 1 rather than 0: --logx cannot place zero, and a decay on the
# beamline makes the displaced and primary vertices coincide, leaving truth matching
# nothing to distinguish.
RADII=(1 10 20 30 40 50 60 70 80 90 100 120 150 200)

NEV=1000            # events per radius
MOMENTUM=10         # muon momentum, GeV

# HelixPairVertexFinder
INPUT_TRACKS=SiTracks_Refitted
STATE_LOCATION=2    # 2 = AtFirstHit (conformal + RefitFinal).
                    # 0 = AtOther = the GenFit fit, for CombinatorialTrackFinder tracks.
FIELD=2.0           # T, CLD solenoid
