#!/bin/bash
# Waits for the walkm stills that are queued already, pairs them, then takes the others one after the other.
cd /d/code/OpenNV; o=local/films/ours/stills; q=local/bench/queue/14a-still-walkm-6993
while [ -e $q.sh ] || [ -e $q.running ]; do sleep 3; done
for s in 1 2 3 4 8 24; do p=$(printf %05.1f $s); mv -f $o/walkm-$p.jpg $o/walkm-$p-ours.jpg
  ffmpeg -loglevel error -y -i local/films/original/1-walkm/$(printf %03d $((s + 1))).jpg -i $o/walkm-$p-ours.jpg -filter_complex "[0]scale=-1:720[a];[1]scale=-1:720[b];[a][b]hstack=2" $o/walkm-$p.jpg; done
grep -aE "SHADER ERROR|Exception|FAIL" local/films/ours/log-still-walkm.txt | cut -c1-260 | head -5; echo "walkm $(date +%T)"
