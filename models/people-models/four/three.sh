#!/bin/bash
# three.sh <picture> <out>: the original portrait, the version the user chose, and the new one, all three in the same frame.
cd "$(dirname "$0")"; s="scale=1552:800,setsar=1,crop=1260:800:150:0,format=gbrp"; ffmpeg -v error -y -i /d/code/OpenNV/local/films/crew/hakunin/clear.jpg -i out/shot_closer.png -i out/$1.png -filter_complex "[0]$s[a];[1]$s[b];[2]$s[c];[a][b][c]hstack=3" $2
