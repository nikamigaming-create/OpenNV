cd /d/code/OpenNV/local/boss-models; n=$1; shift
(sh run.sh $n.py bake; for v in "$@"; do sh sheet.sh $(echo $v | tr , " "); done; bash /d/code/OpenNV/local/bench/blender.sh -b -t 4 --factory-startup -P D:/code/OpenNV/local/boss-models/check.py -- $n; ls -la ../../art/classic/creatures/$n.blend; echo FINISHED) > out/bake-$n.log 2>&1
