#!/bin/bash
# try.sh <minutes> <script> ...: one test in the vault, flat, in plain New Vegas, or with GAME=ttw in Tale of Two Wastelands. What it says is in <script>.log, its pictures in shots.
unset STAY PROBE MIN BARE TARGET PLACE; cd D:/code/OpenNV/local/game-wire || exit 1; export PYTHONIOENCODING=utf-8; rm -f session.log; minutes=$1 name=$2; shift 2; : > $name.log
# A build waits in "next" until no game holds the old one: this is the moment.
[ -f ../map-world/next/OpenNV.esp ] && rm -rf ../map-world/hall && mv ../map-world/next ../map-world/hall
bash session.sh ${GAME:-new-vegas} $minutes D:/code/OpenNV/local/map-world/hall &
until grep -qE " start|^finished" session.log 2>/dev/null; do sleep 2; done
python -B -u $name.py "$@" >> $name.log 2>&1; touch wire/end; wait; echo "done" >> $name.log
