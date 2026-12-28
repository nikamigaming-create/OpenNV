#!/bin/bash
# one Blender at a time: bash run.sh script.py [args]
"D:/SteamLibrary/steamapps/common/Blender/blender.exe" -b -P "$1" -- "${@:2}" 2>&1 | grep --line-buffered -v "^Fra\|^Info\|^Saved\|Time:\|^Blender\|^$\|INFO"
