#!/bin/bash
# several.sh <step> <how> <size> <person>...: one after another
cd "$(dirname "$0")"; S=$1; H=$2; Z=$3; shift 3; for p in "$@"; do echo "== $p"; LINES_MAX=6 ./bl.sh preview.py $p $S $H $Z; done; echo done
