#!/bin/bash
# up.sh [seconds]: wait until a game on the wire answers now, not one of before.
cd D:/code/OpenNV/local/game-wire
for i in $(seq ${1:-50}); do [ -f wire/state.txt ] && [ $(($(date +%s) - $(stat -c %Y wire/state.txt))) -lt 3 ] && exit 0; sleep 1; done; echo "not up"; exit 1
