#!/bin/bash
# beside.sh <picture> <out>: our picture beside the original at the same height
cd "$(dirname "$0")"; ffmpeg -v error -y -i /d/code/OpenNV/local/films/crew/hakunin/ho9.jpg -i "$1" -filter_complex "[0]scale=-1:900,crop=1300:900[a];[1]scale=-1:900,crop=1300:900[b];[a][b]hstack" "$2"
