#!/bin/sh
cd /d/code/OpenNV/local/boss-models; B="bash /d/code/OpenNV/local/bench/blender.sh"
sh creat.sh burrower young wanamingo y bake clips; sh creat.sh burrower mother wanamingo_mother q bake clips; sh creat.sh floater x floater f bake clips
$B -b -t 4 --factory-startup -P D:/code/OpenNV/local/boss-models/check.py -- wanamingo wanamingo_mother floater > out/check.log 2>&1; echo ALLDONE >> out/check.log
