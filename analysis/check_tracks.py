#!/usr/bin/env python3
"""Per-event track counts, state locations and hit counts."""
import sys
from podio.root_io import Reader

path = sys.argv[1] if len(sys.argv) > 1 else "reco/r100_p10_REC.edm4hep.root"
print(path)
for i, ev in enumerate(Reader(path).get("events")):
    t = ev.get("SiTracks_Refitted")
    print(i, "ntracks:", len(t),
          "| states:", [[s.location for s in tr.getTrackStates()] for tr in t],
          "| nhits:", [len(tr.getTrackerHits()) for tr in t])
