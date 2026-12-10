#!/usr/bin/env python3
"""List events with an unusually high reconstructed track multiplicity.

Scans reco/*_REC.edm4hep.root and prints the file and event number of every
event holding at least --min-tracks tracks in the given collection.

usage: find_multitrack_events.py                      # reco/*_REC.edm4hep.root, >= 3 tracks
       find_multitrack_events.py 'vtx/*_VTX*.root' --min-tracks 4
"""
import argparse
import glob
import os
import re

from podio.root_io import Reader


def radius_of(path):
    match = re.search(r"r([0-9p]+)_p", os.path.basename(path))
    return float(match.group(1).replace("p", ".")) if match else 0.0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("pattern", nargs="?", default="reco/*_REC.edm4hep.root")
    parser.add_argument("--collection", default="SiTracks_Refitted")
    parser.add_argument("--min-tracks", type=int, default=3)
    parser.add_argument("--quiet", action="store_true",
                        help="print only the per-file totals")
    args = parser.parse_args()

    files = sorted(glob.glob(args.pattern), key=radius_of)
    if not files:
        raise SystemExit(f"no files match {args.pattern}")

    grand_total = grand_events = 0
    for path in files:
        tag = os.path.basename(path).replace("_REC.edm4hep.root", "")
        hits, n_events = [], 0
        for event_number, event in enumerate(Reader(path).get("events")):
            n_events += 1
            try:
                n_tracks = len(event.get(args.collection))
            except Exception:
                n_tracks = 0            # collection absent in this file
            if n_tracks >= args.min_tracks:
                hits.append((event_number, n_tracks))

        if not args.quiet:
            for event_number, n_tracks in hits:
                print(f"{tag:<16} event {event_number:<6} tracks {n_tracks}")
        print(f"{tag:<16} {len(hits):4d} / {n_events} events with >= "
              f"{args.min_tracks} tracks")
        grand_total += len(hits)
        grand_events += n_events

    print(f"\ntotal: {grand_total} / {grand_events} events across {len(files)} files")


if __name__ == "__main__":
    main()
