#!/bin/bash
# robco.sh <samples>: builds RobCo's machines and photographs them, into obj/robco-*.png and shapes/robco-*.npz.
cd D:/code/OpenNV/local/ring/shapes || exit 1
for machine in Board BoardOn Speaker Terminal; do bash /d/code/OpenNV/local/bench/blender.sh -b -t 6 -P robco.py -- $machine ${1:-24} 2>&1 | grep -E "Error|error|line [0-9]|triangles|processor" & done
wait
