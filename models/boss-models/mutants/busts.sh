#!/bin/sh
# busts.sh <step> <name>...: the unbaked sculptures, one after another; the log ends with DONE
cd /d/code/OpenNV/local/boss-models/mutants; step=$1; shift; : > out/a.log
for who in "$@"; do LINES_MAX=25 bash bl.sh bust.py $who $step whole >> out/a.log 2>&1; done
echo DONE >> out/a.log
