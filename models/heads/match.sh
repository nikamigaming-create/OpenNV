#!/bin/bash
# match.sh <step> <person>...: ours beside the original in its own frame and light
cd "$(dirname "$0")"; S=$1; shift; for p in "$@"; do echo "== $p"; LINES_MAX=6 ./bl.sh match.py $p $S; python pair.py $p; done; echo done
