#!/bin/bash
# sheet.sh <film> <second,second…>: lays newest stills beside the originals, two pairs in a row -> out/<film>.jpg. Takes stills that still.sh has or has not yet paired.
cd /d/code/OpenNV/local/films; s=ours/stills; o=/d/code/OpenNV/local/crew-models/village/out; in=(); f=""; k=0
for t in ${2//,/ }; do p=$(printf %05.1f $t); n=$(printf %03d $((${t%.*}+1))); a=$s/$1-$p.jpg; b=$s/$1-$p-ours.jpg
  w=$(ffprobe -v error -show_entries stream=width -of csv=p=0 $a 2>/dev/null); { [ "$w" = 1920 ] && [ $a -nt $b ]; } && mv -f $a $b
  in+=(-i original/2-$1/$n.jpg -i $b); f+="[$((2*k))]scale=620:349:force_original_aspect_ratio=decrease,pad=620:349:-1:-1[a$k];[$((2*k+1))]scale=620:349[b$k];[a$k][b$k]hstack[p$k];"; k=$((k+1)); done
r=""; l=""; q=0; [ $((k%2)) = 1 ] && { f+="color=black:s=1240x349:d=1[p$k];"; k=$((k+1)); }
for ((i=0;i<k;i+=2)); do f+="[p$i][p$((i+1))]hstack=shortest=0[r$q];"; l+="[r$q]"; q=$((q+1)); done
[ $q = 1 ] && f+="[r0]null" || f+="${l}vstack=$q"
ffmpeg -loglevel error -y "${in[@]}" -filter_complex "$f" -frames:v 1 $o/$1.jpg
