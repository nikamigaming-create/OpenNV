#!/bin/bash
# session.sh <new-vegas|ttw> <minutes> [mod folder]: a game on the wire, in line with every other run.
cd D:/code/OpenNV/local/game-wire || exit 1; rm -rf wire session.log
export PYTHONIOENCODING=utf-8
bash D:/code/OpenNV/local/bench/lane.sh ${PLACE:-0} $(($2 + 2)) python -B -u session.py "$@" > session.log 2>&1
echo "finished $?" >> session.log
