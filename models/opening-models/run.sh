#!/bin/bash
# bash run.sh script.py [final] [renders [views]]
exec 3>&1
"D:/SteamLibrary/steamapps/common/Blender/blender.exe" -b -t 4 --python "$1" -- "${@:2}" 2>&1 | grep --line-buffered -v "^Fra\|^Info\|^Saved\|Time:\|^Blender\|^$\|INFO\|^SCULPT"
