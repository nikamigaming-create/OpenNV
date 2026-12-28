#!/bin/bash
# cut.sh view view ...   the outline in black, view by view
cd "$(dirname "$0")"; for v in "$@"; do rm -f renders/film_tanker_$v.jpg; done
./run.sh film_tanker.py cut $(IFS=,; echo "$*") | grep 'Err\|Trace\|line\|TRIANG' | cut -c1-170
