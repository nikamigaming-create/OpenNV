#!/bin/bash
# after.sh <film>: waits for the stills of a film that are already in the queue, then lays them beside the original.
cd /d/code/OpenNV; while ls local/bench/queue | grep -q "still-$1"; do sleep 2; done
cd local/films/ours/stills; for f in $(ls $1-*.jpg | grep -v ours); do [ -e ${f%.jpg}-ours.jpg ] || mv $f ${f%.jpg}-ours.jpg; done
bash /d/code/OpenNV/local/crew-models/vats/tile.sh $1
