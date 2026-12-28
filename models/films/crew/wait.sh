#!/bin/bash
# wait.sh <film>: waits until a queued showing that contains this film has run, then says what it reported.
cd /d/code/OpenNV; while ls local/bench/queue 2>/dev/null | grep -q -- "film-.*$1"; do sleep 5; done
grep -alE "film=$1 " local/films/ours/log-[12]-*.txt | xargs -r ls -t | head -1 | xargs -r grep -aE "FILM_AUDIT|SHADER ERROR|Exception|FAIL" | cut -c1-260 | head -12
