#!/bin/bash
# go.sh <land, or land+land of one plugin> <minutes> [squares]: one round: rays first, then pictures in New Vegas when it is our turn.
# Without squares, everything that has changed since its last picture. Start it from a terminal. What it says is in local/inspector/run.log.
cd "$(dirname "$0")/../.." || exit 1
export PYTHONIOENCODING=utf-8
lands=$1 minutes=$2; shift 2
log=local/inspector/run.log
mkdir -p local/inspector; : > $log
for land in ${lands//+/ }; do python -B -u worlds/inspector/go.py rays "$land" >> $log 2>&1 & done
wait
bash D:/code/OpenNV/local/bench/lane.sh 7 $((minutes + 2)) python -B -u worlds/inspector/go.py pictures "$lands" "$minutes" "$@" >> $log 2>&1
echo "finished $?" >> $log
