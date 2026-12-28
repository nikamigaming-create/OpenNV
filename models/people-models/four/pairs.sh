#!/bin/bash
# pairs.sh: our bust beside each of the four original pictures, in colour and as grey pictures sixty dots high, so that only the large shapes count.
cd "$(dirname "$0")"; O=/d/code/OpenNV/local/films/crew/hakunin
for t in ho5 ho9 ho12.5 ho15; do
  ffmpeg -v error -y -i $O/$t.jpg -i out/pair.png -filter_complex "[0]crop=1706:880:0:0,scale=1000:516,setsar=1,format=gbrp[a];[1]crop=1706:880:0:0,scale=1000:516,setsar=1,format=gbrp[b];[a][b]hstack,split[c][d];[d]format=gray,scale=232:60:flags=area,scale=2000:516:flags=bicubic,format=gbrp[g];[c][g]vstack" -q:v 2 renders/hakunin_pair_$t.jpg
done
