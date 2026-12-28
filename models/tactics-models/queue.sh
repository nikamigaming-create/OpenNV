# queue.sh: lines "script name sprite sequence step directions mode" from out/todo, one after the other
cd /d/code/OpenNV/local/tactics-models
while [ -s out/todo ]; do l=$(head -n 1 out/todo); sed -i 1d out/todo; [ -z "$l" ] && continue; set -- $l; bash one.sh $l > out/$1.txt 2>&1; echo "$1 $7 $(date +%T)" >> out/done.txt; done
