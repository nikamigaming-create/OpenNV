#!/bin/bash
# run.sh model [final] [renders a,b]
cd "$(dirname "$0")"
bash /d/code/OpenNV/local/bench/blender.sh -b -t 4 --python go.py -- "$@" 2>&1 | grep -v '^Fra\|^Saved\|^ Time\|^$\|^Info\|^Read blend\|INFO\|^[0-9:. ]*| \|^Blender'
