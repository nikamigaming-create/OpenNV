#!/bin/sh
# trial.sh <step> <size> <name>...: builds and looks, one after another; the log ends with DONE
cd /d/code/OpenNV/local/boss-models/mutants; step=$1; size=$2; shift 2; : > out/b.log
until grep -q DONE out/a.log; do sleep 4; done
for who in "$@"; do LINES_MAX=60 bash bl.sh build.py $who $step $size >> out/b.log 2>&1 && LINES_MAX=40 bash bl.sh see.py $who idle act talk >> out/b.log 2>&1; done
echo DONE >> out/b.log
