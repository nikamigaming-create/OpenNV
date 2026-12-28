#!/bin/bash
# old.sh <1|2> <asked> [movie]: the wildlife tool over one of the two old lands. Only from a job of the queue.
cd /d/code/OpenNV; g=D:/SteamLibrary/steamapps/common; out=D:/code/OpenNV/local/wild/raw; mkdir -p $out
[ $1 = 1 ] && i="$g/Fallout" || i="$g/Fallout 2"; M=; [ -n "$3" ] && M="--fixed-fps 30 --write-movie $out/$3.avi"
GODOT_LIMIT=${LIMIT:-900} bash local/bench/godot1 --xr-mode off --audio-driver Dummy --disable-vsync $M --resolution 1920x1080 --path runtime res://tools/ClassicLandAudit/ClassicLandAudit.tscn -- "$i" fallout-$1 "$g/Fallout New Vegas/Data" $out "$2" > local/wild/log-${3:-beasts}.txt 2>&1; echo exit $?
grep -aE "WILDLIFE|BEAST|ERROR: [^BP]|Exception|   at " local/wild/log-${3:-beasts}.txt | cut -c1-300 | head -80
