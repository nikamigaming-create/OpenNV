#!/bin/sh
# claw.sh <modes> -- both, one after the other; log ends with FIN
cd /d/code/OpenNV/local/boss-models; : > out/w.log; for k in ${KINDS:-grown young}; do sh run.sh white_claw.py $k $1 $2 | grep -v -i "deprec\|use_nodes" >> out/w.log; done; echo FIN >> out/w.log
