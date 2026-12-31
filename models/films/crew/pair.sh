#!/bin/bash
# pair.sh <1|2> <film>: puts the original and ours beside each other, second by second.
cd /d/code/OpenNV/local/films; o=original/$1-$2; u=ours/$1-$2; mkdir -p $u; mv ours/last/$2-[0-9]*.jpg $u/ 2>/dev/null
ffmpeg -loglevel error -y -start_number 2 -i $o/%03d.jpg -start_number 0 -i $u/$2-%03d.jpg -filter_complex "[0:v]scale=640:360:force_original_aspect_ratio=decrease,pad=640:360:(ow-iw)/2:(oh-ih)/2[a];[1:v]scale=640:360[b];[a][b]hstack=shortest=1,pad=1296:368:4:4,tile=2x5" $u/pair-%d.jpg; ls $u | wc -l
