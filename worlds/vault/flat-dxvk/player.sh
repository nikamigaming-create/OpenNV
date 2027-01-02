#!/bin/bash
# Keep a priority-zero bench ticket alive until the player exits. Wait for
# any current test and do not impose a test timeout on a personal game.
set -eu
lane=${LANE_DIR:-/d/code/OpenNV/local/bench/lane}
turn=D:/code/ttwvr-seated-controls/tools/turn.py
mkdir -p "$lane"
ticket="$lane/000-$(date +%s)-$(printf '%06d' $$)"
printf '%d 1\n' $$ > "$ticket"
trap 'rm -f "$ticket"' EXIT
echo 'Waiting for the current test to finish. Your game will open next.'
while ! mkdir "$lane.running" 2>/dev/null; do
  if read -r owner < "$lane.running/pid" 2>/dev/null && ! kill -0 "$owner" 2>/dev/null; then
    echo 'Stale test lock. Check for a running game before starting.' >&2
    exit 1
  fi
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
  until python "$turn" take opennv --minutes 20 --wait 8 >/dev/null; do :; done
fi
python -B -u launcher/playtest.py --play "$@"
