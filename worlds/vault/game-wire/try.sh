#!/bin/bash
# try.sh <minutes> <script> ...: one test in the vault, flat, in plain New Vegas, or with GAME=ttw in Tale of Two Wastelands. What it says is in <script>.log, its pictures in shots.
# It takes its turn in the line by itself. A second test from this folder waits until the first is over, because both use the same wire.
{   # read as a whole, so that it can be changed while it waits
unset STAY PROBE MIN BARE TARGET PLACE; cd D:/code/OpenNV/local/game-wire || exit 1
until mkdir testing 2>/dev/null; do
  owner=$(cat testing/pid 2>/dev/null)
  [ -n "$owner" ] && ! kill -0 "$owner" 2>/dev/null && rm -f testing/pid && rmdir testing
  sleep 2
done
echo $$ > testing/pid; trap 'rm -f testing/pid; rmdir testing' EXIT
export PYTHONIOENCODING=utf-8; rm -f session.log; minutes=$1 name=$2; shift 2; : > $name.log
bash session.sh ${GAME:-new-vegas} $minutes D:/code/OpenNV/local/map-world/hall &
until grep -qE " start|^finished" session.log 2>/dev/null; do sleep 2; done
python -B -u $name.py "$@" >> $name.log 2>&1; touch wire/end; wait; echo "done" >> $name.log
exit
}
