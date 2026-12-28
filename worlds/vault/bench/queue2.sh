#!/bin/bash
# queue2.sh: does the jobs in local/bench/queue in the order of their names, as many in one turn of 20 minutes as fit. A job is a script
# <order>-<name>.sh; "# minutes N" in it says how long it needs (films: 6, everything else: 18). Its log lands in out/job-<name>.txt.
# Ends when there is nothing left for ten minutes, or when queue/stop exists.
cd /d/code/OpenNV; T="python3 D:/code/ttwvr-seated-controls/tools/turn.py"; Q=local/bench/queue; idle=0
needs() { n=$(grep -m1 -oE "^# minutes [0-9]+" $1 | grep -oE "[0-9]+$"); case $1 in */14*) echo ${n:-6};; *) echo ${n:-18};; esac; }
while [ ! -e $Q/stop ] && [ $idle -lt 60 ]; do
  [ -n "$(ls $Q/*.sh 2>/dev/null | head -1)" ] || { idle=$((idle+1)); sleep 10; continue; }; idle=0
  $T take opennv --minutes 20 --wait 9 > /dev/null; c=$?; [ $c = 3 ] && continue; [ $c = 0 ] || { sleep 10; continue; }
  began=$SECONDS
  while [ ! -e $Q/stop ]; do
    job=; for each in $(ls $Q/*.sh 2>/dev/null); do [ $(( (SECONDS - began) / 60 + $(needs $each) )) -le 19 ] && { job=$each; break; }; done
    [ -n "$job" ] || break
    name=$(basename $job .sh); mv $job $Q/$name.running
    cp local/bench/raybin/OpenNV.{dll,pdb} runtime/.godot/mono/temp/bin/Debug/
    echo "$(date +%T) begins $name"; bash $Q/$name.running > local/bench/out/job-$name.txt 2>&1; echo "$(date +%T) ended $name: $?"; rm -f $Q/$name.running
  done
  $T give opennv > /dev/null
done
