#!/bin/bash
# Keep a priority-zero bench ticket alive until the player exits. lane.sh ends
# a running test as soon as it sees that ticket. Here we wait until it is gone.
# A personal game has no time limit.
set -eu
lane=${LANE_DIR:-/d/code/OpenNV/local/bench/lane}
turn=${PC_TURN_TOOL:-D:/code/ttwvr-seated-controls/tools/turn.py}
mkdir -p "$lane"
ticket="$lane/000-$(date +%s)-$(printf '%06d' $$)"
printf '%d 1\n' $$ > "$ticket"
trap 'rm -f "$ticket"' EXIT
since=$SECONDS
waiting() {   # the first time, and then every ten seconds
  local waited=$((SECONDS - since))
  [ $waited -eq 0 ] || [ $waited -ge $((told + 10)) ] || return 0
  told=$waited
  printf '%s Waited %d:%02d so far.\n' "$1" $((waited / 60)) $((waited % 60))
}
closing='A test was running and is being closed for you. Your game opens by itself in a few seconds.'
game_open() { ${GAME_LIST:-tasklist.exe} 2>/dev/null | grep -qi '^FalloutNV.exe'; }
game_gone() {   # the game of a test that was just ended needs a moment to close
  local until=$((SECONDS + ${CLOSING_SECONDS:-30}))
  while game_open; do
    [ $SECONDS -lt $until ] || return 1
    waiting "$closing"
    sleep 1
  done
}
told=0
while ! mkdir "$lane.running" 2>/dev/null; do
  if read -r owner < "$lane.running/pid" 2>/dev/null && ! kill -0 "$owner" 2>/dev/null; then
    if ! game_gone; then
      echo 'A stopped test left its game open. Close that game first, then start yours again.' >&2
      exit 1
    fi
    rm -f "$lane.running/pid"
    rmdir "$lane.running" 2>/dev/null || true
    continue
  fi
  waiting "$closing"
  sleep 1
done
# Use the same atomic claim as lane.sh. A tester already between reading
# its queue and claiming the slot must still wait, as must a second player.
printf '%d\n' $$ > "$lane.running/pid"
release_player() {
  if read -r current < "$lane.running/pid" && [ "$current" = "$$" ]; then
    rm -f "$lane.running/pid"
    rmdir "$lane.running" 2>/dev/null || true
  fi
  rm -f "$ticket"
}
trap release_player EXIT
if [ -f "$turn" ]; then
  until python "$turn" take opennv --minutes 20 --wait 0.15 >/dev/null; do waiting 'Another project is using the PC. Your game opens by itself as soon as it ends, usually within 10 minutes.'; done
fi
if ! game_gone; then
  echo 'New Vegas is already open. Close it first, then start yours again.' >&2
  exit 1
fi
echo 'Opening your game.'
python -B -u launcher/playtest.py --play "$@"
