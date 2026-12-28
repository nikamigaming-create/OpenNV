#!/bin/sh
# creat.sh script kind name tag modes...: pictures of one creature, put side by side
cd /d/code/OpenNV/local/boss-models; s=$1; k=$2; n=$3; t=$4; shift 4; { for m in "$@"; do sh run.sh $s.py $k $m; done
sh sheet.sh ${t}1 $n-three $n-left $n-front; sh sheet.sh ${t}2 $n-back $n-face $n-flank
case " $* " in *" move "*|*" clips "*) sh sheet.sh ${t}3 $(cd out; ls -tr $n-m-*.jpg | sed 's/.jpg//' | tr '\n' ' ');; esac; echo FINISHED; } > out/$t.log 2>&1
