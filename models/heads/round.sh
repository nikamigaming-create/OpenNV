#!/bin/bash
# round.sh <size> <step> <person>...: build, then look: at rest, close, speaking
cd "$(dirname "$0")"; Z=$1; S=$2; shift 2
for p in "$@"; do echo "== $p"; LINES_MAX=7 ./bl.sh build.py $p $Z $S; LINES_MAX=3 ./bl.sh view.py $p rest close talk; python beside.py model $p; echo "ready $p"; done
