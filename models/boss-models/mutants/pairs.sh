#!/bin/sh
# pairs.sh <step> <name>...: bust in full gear under the hard lamp, beside the original (local only)
cd /d/code/OpenNV/local/boss-models/mutants; st=$1; shift; : > out/p.log; P=/d/code/OpenNV/local/bench/pics/cast/pairs
for w in "$@"; do LINES_MAX=20 bash bl.sh bust.py $w $st portrait >> out/p.log 2>&1; o=$w; [ $w = marcus ] && o=hcmarcus
ffmpeg -v error -y -i $P/$o.jpg -i out/${w}_portrait.png -filter_complex "[0]crop=1164:600:0:0[a];color=0x52536A:s=1164x600[c];[1]scale=1164:600,format=rgba[f];[c][f]overlay=shortest=1[b];[a][b]hstack" -frames:v 1 -q:v 2 out/pair_$w.jpg; done; echo DONE >> out/p.log
