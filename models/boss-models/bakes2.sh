#!/bin/sh
cd /d/code/OpenNV/local/boss-models; until grep -q ALLDONE out/check.log 2>/dev/null; do sleep 4; done
B="bash /d/code/OpenNV/local/bench/blender.sh"; rm -f out/wanamingo*-m-*.jpg
sh creat.sh burrower young wanamingo y bake; sh creat.sh burrower mother wanamingo_mother q bake
sh sheet.sh y3 $(cd out; ls -tr wanamingo-m-*.jpg | sed 's/.jpg//'); sh sheet.sh q3 $(cd out; ls -tr wanamingo_mother-m-*.jpg | sed 's/.jpg//')
$B -b -t 4 --factory-startup -P D:/code/OpenNV/local/boss-models/check.py -- wanamingo wanamingo_mother floater > out/check2.log 2>&1; echo ALLDONE >> out/check2.log
