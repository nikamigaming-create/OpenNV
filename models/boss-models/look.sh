#!/bin/sh
cd /d/code/OpenNV/local/boss-models; { sh run.sh robe.py bake; sh run.sh wear.py; sh sheet.sh w1 wear-front wear-face; echo ROBE; sh done.sh pilgrim h1,pilgrim-gape,pilgrim-gape3,pilgrim-eye p1,pilgrim-front,pilgrim-three,pilgrim-face p2,pilgrim-left,pilgrim-back,pilgrim-hand; echo FINISHED; } > out/look.log 2>&1
