#!/bin/bash
# one of my Blender jobs, its log in out/log.txt
cd /d/code/OpenNV/local/crew-models/village
bash /d/code/OpenNV/local/bench/blender.sh -b -t 4 -P "$1" -- "${@:2}" 2>&1 | grep --line-buffered -vE "^Fra|Saved|Time|^$|INFO|^Blender" > out/log.txt; tail -25 out/log.txt
