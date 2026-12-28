#!/bin/bash
# queue.sh "final|" model:views ... : one after another, a sheet for each
cd "$(dirname "$0")"; f=$1; shift
for q in "$@"; do m=${q%%:*}; v=${q##*:}; python memory.py 2.5 90 || exit 1; rm -f renders/${m}_*.jpg; ./run.sh $m $f renders $v > work_$m.log 2>&1; python lay.py $m $v >> work_$m.log 2>&1; echo "== $m"; grep -v "render  \|PICTURE \|PICTURES" work_$m.log | tail -12; done
