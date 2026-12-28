#!/bin/bash
# run.sh <new-vegas|ttw> <mod folder>: the walk into the vault, in line with every other run. Start it from a terminal:
# inside the desktop app the game does not find Steam and hands itself back to it.
cd D:/code/OpenNV/local/map-world || exit 1
export PYTHONIOENCODING=utf-8
bash D:/code/OpenNV/local/bench/lane.sh 0 7 python -B -u try.py "$1" shots 4 "$2" > run.log 2>&1
echo "finished $?" >> run.log
