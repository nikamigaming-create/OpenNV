#!/bin/bash
# deliver.sh <person>...: full size build and pictures to judge; handover.sh gives it to the game once it has been looked at
cd "$(dirname "$0")"
for p in "$@"; do echo "== $p"; rm -f out/$p.glb; LINES_MAX=9 ./bl.sh build.py $p 2048 .075; [ -s out/$p.glb ] || { echo "FAILED $p"; continue; }; LINES_MAX=3 ./bl.sh view.py $p pair close talk; python pair.py $p; python glbinfo.py out/$p.glb | cut -c1-150; echo "built $p"; done
