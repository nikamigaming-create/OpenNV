#!/bin/bash
# show.sh <sheet> <model> "<extra arguments>" view view ...   builds the model, renders the views, lays them on one sheet; old pictures go first
cd "$(dirname "$0")"; sheet=$1; model=$2; extra=$3; shift 3
rm -f renders/$sheet; for v in "$@"; do rm -f renders/${model}_$v.jpg; done
./run.sh $model.py $extra renders $(IFS=,; echo "$*") | grep 'Err\|Trace\|line\|TRIANG\|FILES' | cut -c1-150
./sheet.sh $sheet 2 1000 $model "$@" > /dev/null; true
