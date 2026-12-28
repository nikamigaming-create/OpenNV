#!/bin/bash
# tile.sh <film>: lays every still of a film beside the original second, all in one picture: <film>.jpg
cd /d/code/OpenNV/local/films/ours/stills; rm -f t_$1_*.jpg; n=0
for f in $(ls $1-[0-9]*.jpg | grep -oE "$1-[0-9.]+[0-9]" | sort -u); do p=${f##*-}; ours=$f-ours.jpg; [ -e $ours ] || ours=$f.jpg
  s=$(printf %03d $(( 10#${p%.*} + 1 ))); ffmpeg -loglevel error -y -i ../../original/1-$1/$s.jpg -i $ours -filter_complex "[0]scale=-1:400[a];[1]scale=-1:400[b];[a][b]hstack=2,scale=1250:400:force_original_aspect_ratio=decrease,pad=1250:404" t_$1_$(printf %02d $n).jpg; n=$((n+1)); done
ffmpeg -loglevel error -y -framerate 1 -i t_$1_%02d.jpg -vf "tile=2x$(( (n+1)/2 ))" -frames:v 1 ../../../crew-models/vats/$1.jpg; rm -f t_$1_*.jpg; echo $n
