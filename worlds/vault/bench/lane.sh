#!/bin/bash
# lane.sh <place> <minutes> <command...>: one line for every OpenNV run that needs the PC turn.
# Lower places go first, then whoever came first. One command runs at a time, for at most its minutes.
# The turn is handed on afterwards, unless the next in our line still fits into what is left of it.
T=D:/code/ttwvr-seated-controls/tools/turn.py; L=${LANE_DIR:-/d/code/OpenNV/local/bench/lane}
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
left() {    # whole minutes left of our turn
  python - "${PC_TURN_FILE:-D:/code/ttwvr-seated-controls/work/pc-turn.json}" <<'P'
import json,sys,time
held=json.load(open(sys.argv[1])).get('holder') or {}
print(int(max(0,held.get('until',0)-time.time())//60) if held.get('who')=='opennv' else 0)
P
}

running=$L.running
until [ "$(first)" = "$ticket" ] && mkdir $running 2>/dev/null; do
  p=$(cat $running/pid 2>/dev/null)
  if [ -n "$p" ]; then ! kill -0 $p 2>/dev/null && [ "$(cat $running/pid 2>/dev/null)" = "$p" ] && rm -f $running/pid && rmdir $running 2>/dev/null
  elif [ -d $running ] && [ $(($(date +%s) - $(stat -c %Y $running 2>/dev/null || date +%s))) -gt 30 ]; then rmdir $running 2>/dev/null; fi      # its owner was stopped before it could sign
  sleep 2
done
echo $$ > $running/pid; trap 'rm -f $ticket $running/pid; rmdir $running 2>/dev/null' EXIT
[ "$(left)" -ge "$minutes" ] || { python $T show | grep -q "Now: opennv" && python $T give opennv >/dev/null; }
until python $T take opennv --minutes 20 --wait 8 >/dev/null; do :; done
rm -f $ticket
player_waits() { compgen -G "$L/000-*" >/dev/null; }
echo "lane: started $(date +%T)"; timeout --kill-after=20 ${minutes}m "$@" & run=$!
# The player never waits for a test: whoever starts the game for themself ends the run at once.
while kill -0 $run 2>/dev/null; do
  player_waits && { echo "lane: stopped for the player, run it again later"; kill $run 2>/dev/null; break; }
  sleep 1
done
wait $run; code=$?
next=$(first); need=$( [ -n "$next" ] && cut -d' ' -f2 $next )
[ -n "$need" ] && [ "$(left)" -ge "$need" ] || python $T give opennv >/dev/null
echo "lane: ended $(date +%T), code $code"; exit $code
