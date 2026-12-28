#!/bin/bash
# kit.sh <minutes>: our vault in the VR test kit, in line with every other run. It is asked to close in good time, so that the kit can tidy up; never after its own end, when the kit may belong to someone else.
cd D:/code/OpenNV/local/game-wire || exit 1; rm -f kit.log; export PYTHONIOENCODING=utf-8
( until grep -q "XR running" kit.log 2>/dev/null; do sleep 2; grep -q ^finished kit.log 2>/dev/null && exit; done; end=$(($(date +%s) + $1 * 60 - 60)); while [ $(date +%s) -lt $end ]; do grep -q ^finished kit.log && exit; sleep 2; done; python -B D:/code/ttwvr-seated-controls/tests/picture_director.py close ) > /dev/null 2>&1 &
bash D:/code/OpenNV/local/bench/lane.sh ${PLACE:-0} $(($1 + 4)) python -B -u kit.py open > kit.log 2>&1
echo "finished $?" >> kit.log
