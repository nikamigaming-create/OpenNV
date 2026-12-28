cd /d/code/OpenNV/local/boss-models; n=stoker; [ -n "$1" ] && n=stoker_torso
(sh run.sh stoker.py bake $1; sh sheet.sh s1 $n-front $n-three $n-face; sh sheet.sh s2 $n-left $n-back; bash /d/code/OpenNV/local/bench/blender.sh -b -t 4 --factory-startup -P D:/code/OpenNV/local/boss-models/check.py -- $n; echo FINISHED) > out/bake$1.log 2>&1
