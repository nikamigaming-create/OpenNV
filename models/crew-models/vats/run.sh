#!/bin/bash
# run.sh <builder> [words…]: runs one of these builders in Blender and lays its pictures side by side.
cd /d/code/OpenNV/local/crew-models/vats; n=$1; shift; rm -f ${n}_[0-9]*.png
"/d/SteamLibrary/steamapps/common/Blender/blender.exe" -b -t 3 --python $n.py -- "$@" > $n.log 2>&1
grep -aE "^[A-Z]+ [0-9]|Error|error|line [0-9]+" $n.log | head -20
c=$(ls ${n}_[0-9]*.png | wc -l); ffmpeg -loglevel error -y -start_number 0 -i ${n}_%d.png -vf "tile=$(( c<3?c:3 ))x$(( (c+2)/3 ))" ${n}.jpg; rm -f ${n}_[0-9]*.png
