#!/bin/bash
# in-turn.sh <what session.py takes>: runs when it is our turn. A build waits in map-world/next until no game holds the old one: this is the moment.
cd D:/code/OpenNV/local/game-wire || exit 1
[ -f ../map-world/next/OpenNV.esp ] && rm -rf ../map-world/hall && mv ../map-world/next ../map-world/hall
exec python -B -u session.py "$@"
