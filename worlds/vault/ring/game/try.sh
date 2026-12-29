#!/bin/bash
# try.sh <minutes> <script> ...: one test of the ring in plain New Vegas, in line with every other run. What it says is in <script>.log, its pictures in shots.
{   # read as a whole, so that it can be changed while it waits
cd D:/code/OpenNV/local/ring/game || exit 1
export PYTHONIOENCODING=utf-8; minutes=$1 name=$2; shift 2; rm -f session.log; : > $name.log
bash D:/code/OpenNV/local/bench/lane.sh ${PLACE:-5} $((minutes + 2)) python -B -u session.py $minutes > session.log 2>&1 &
until grep -qE " start|^finished" session.log 2>/dev/null; do sleep 2; kill -0 $! 2>/dev/null || break; done
python -B -u $name.py "$@" >> $name.log 2>&1; mkdir -p wire; touch wire/end; wait; echo "done" >> $name.log
exit
}
