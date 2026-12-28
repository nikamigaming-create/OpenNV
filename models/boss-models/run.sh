#!/bin/sh
bash /d/code/OpenNV/local/bench/blender.sh -b -t 4 --factory-startup --python-exit-code 1 -P "D:/code/OpenNV/local/boss-models/$1" -- "$2" "$3" "$4" 2>&1 | grep -v -E '^(Fra:|Saved:|Time:|Blender |[0-9:.]+ +render|$)' | tail -40
