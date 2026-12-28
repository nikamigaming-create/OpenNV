#!/bin/bash
# pick.sh: the names on the vault's map, pointed at and chosen in the VR kit.
cd D:/code/OpenNV/local/game-wire || exit 1; unset STAY PROBE MIN TARGET BARE NO_RAYS; export PYTHONIOENCODING=utf-8 PLACE=0; S=D:/code/ttwvr-seated-controls/work/private-playtest
rm -f kit.log shots/pick-*; : > pick.log; T=$(date +%s); bash kit.sh 9 &
until grep -q "^finished" kit.log 2>/dev/null || { [ -f $S/races-ready.json ] && [ $(stat -c %Y $S/races-ready.json) -gt $T ] && grep -q "XR running" kit.log 2>/dev/null; }; do sleep 2; done
grep -q "^finished" kit.log || { python -B -u kit.py pick >> pick.log 2>&1; python -B D:/code/ttwvr-seated-controls/tests/picture_director.py close > /dev/null; }
wait; tail -2 kit.log | cut -c1-200 >> pick.log; echo "pick done" >> pick.log
