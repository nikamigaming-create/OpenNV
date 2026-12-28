#!/bin/bash
# sheet.sh out cols width title names...
cd /d/code/OpenNV/local/sea-models/renders
o=$1; c=$2; w=$3; t=$4; shift 4; f=(); for n in "$@"; do f+=("D:/code/OpenNV/local/sea-models/renders/${t}_$n.jpg"); done
"/d/SteamLibrary/steamapps/common/Blender/blender.exe" -b --python ../sheet.py -- "D:/code/OpenNV/local/sea-models/renders/$o" $c $w "${f[@]}" 2>&1 | grep -i error
