#!/bin/bash
# save.sh: makes the saved game that the headset runs begin from (saves/FCStart), plain New Vegas, flat. What it says is in save.log.
unset STAY PROBE MIN BARE TARGET PLACE; cd D:/code/OpenNV/local/game-wire || exit 1; export PYTHONIOENCODING=utf-8; rm -f session.log; : > save.log
bash session.sh new-vegas 15 D:/code/OpenNV/local/map-world/hall &
until grep -qE " start|^finished" session.log 2>/dev/null; do sleep 2; done
python -B -u save.py >> save.log 2>&1; touch wire/end; wait; echo "save done" >> save.log
