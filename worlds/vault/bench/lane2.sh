#!/bin/bash
# lane2.sh <place> <minutes> <command...>: the second line, for work that does not open New Vegas: Godot, imports, exports, checks.
# It runs beside the first line (lane.sh), which keeps the games. One command of this line at a time, so there is still only one Godot of ours.
# Runs that judge frame times belong in the first line. Work here starts only while enough memory is free, and it yields the processor to the game.
L=/d/code/OpenNV/local/bench/lane2; running=$L.running
[ $# -ge 3 ] || { echo "$0 <place> <minutes> <command...>"; exit 2; }
place=$1; minutes=$2; shift 2
mkdir -p $L; ticket=$L/$(printf '%03d-%s-%06d' $place $(date +%s) $$); echo "$$ $minutes" > $ticket
trap 'rm -f $ticket' EXIT

first() {   # the first ticket whose owner is still alive
  for t in $(ls $L | sort); do
    read -r owner _ < $L/$t || continue
    kill -0 $owner 2>/dev/null && { echo $L/$t; return; }
    rm -f $L/$t
  done
}
room() { [ "$(awk '/^MemFree/{print int($2/1048576)}' /proc/meminfo)" -ge 7 ]; }      # gigabytes

until [ "$(first)" = "$ticket" ] && room && mkdir $running 2>/dev/null; do
  p=$(cat $running/pid 2>/dev/null)
  if [ -n "$p" ]; then ! kill -0 $p 2>/dev/null && [ "$(cat $running/pid 2>/dev/null)" = "$p" ] && rm -f $running/pid && rmdir $running 2>/dev/null
  elif [ -d $running ] && [ $(($(date +%s) - $(stat -c %Y $running 2>/dev/null || date +%s))) -gt 30 ]; then rmdir $running 2>/dev/null; fi      # its owner was stopped before it could sign
  sleep 3
done
echo $$ > $running/pid; trap 'rm -f $ticket $running/pid; rmdir $running 2>/dev/null' EXIT
rm -f $ticket
echo "lane2: started $(date +%T)"; nice -n 10 timeout --kill-after=20 ${minutes}m "$@"; code=$?
echo "lane2: ended $(date +%T), code $code"; exit $code
