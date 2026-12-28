#!/bin/bash
# queue.sh: does the jobs in local/bench/queue in the order of their names, each in a turn of its own. A job is a script <order>-<name>.sh; its log lands in out/job-<name>.txt.
# Ends when there is nothing left for ten minutes, or when queue/stop exists.
cd /d/code/OpenNV; T="python3 D:/code/ttwvr-seated-controls/tools/turn.py"; Q=local/bench/queue; idle=0
while [ ! -e $Q/stop ] && [ $idle -lt 60 ]; do
  [ -n "$(ls $Q/*.sh 2>/dev/null | head -1)" ] || { idle=$((idle+1)); sleep 10; continue; }; idle=0
  $T take opennv --minutes 20 --wait 9 > /dev/null; c=$?; [ $c = 3 ] && continue; [ $c = 0 ] || { sleep 10; continue; }
  job=$(ls $Q/*.sh 2>/dev/null | head -1); [ -n "$job" ] || { $T give opennv > /dev/null; continue; }
  name=$(basename $job .sh); mv $job $Q/$name.running
  cp local/bench/raybin/OpenNV.{dll,pdb} runtime/.godot/mono/temp/bin/Debug/
  echo "$(date +%T) begins $name"; bash $Q/$name.running > local/bench/out/job-$name.txt 2>&1; echo "$(date +%T) ended $name: $?"; rm -f $Q/$name.running
  $T give opennv > /dev/null
done
