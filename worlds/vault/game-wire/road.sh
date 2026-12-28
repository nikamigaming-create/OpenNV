#!/bin/bash
# road.sh: the night road in plain New Vegas, flat. Pictures shots/road-*, what it says in road.log.
unset STAY PROBE MIN BARE TARGET PLACE; cd D:/code/OpenNV/local/game-wire || exit 1; export PYTHONIOENCODING=utf-8; rm -f session.log shots/road-*; : > road.log
bash session.sh new-vegas 8 D:/code/OpenNV/local/map-world/hall &
until grep -qE " start|^finished" session.log 2>/dev/null; do sleep 2; done
python -B -u road.py >> road.log 2>&1; touch wire/end; wait; echo "road done" >> road.log
