#!/bin/bash
# bl.sh <script> <args> , <script> <args>: one Blender after the other, four threads, through the three places all of us share.
cd "$(dirname "$0")"; a=()
run(){ [ ${#a[@]} = 0 ] || PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 bash /d/code/OpenNV/local/bench/blender.sh -b --factory-startup -t 4 --python-exit-code 3 --python "${a[0]}" -- "${a[@]:1}" 2>&1 | grep --line-buffered -v "^Fra:\|^Saved\|^ Time\|^$\|^Blender\|^Info\|INFO"; a=(); }
for x in "$@" ,; do if [ "$x" = , ]; then run; else a+=("$x"); fi; done
