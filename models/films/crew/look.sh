#!/bin/bash
# look.sh <1|2> <film> [film…]: queues a showing of our films. When it has run, local/films/ours/<1|2>-<film>/ holds one picture a second
# and pair-N.jpg, where the original stands left and ours right for the same second. Waits until that is done; needs up to 40 minutes when others are playing.
cd /d/code/OpenNV; n=$1; shift; films="$*"; j=14r-film-$n-${films// /-}-$$; q=local/bench/queue
cat > $q/$j.sh <<F
cd /d/code/OpenNV; export HAVE=1; g=D:/SteamLibrary/steamapps/common; i="\$g/Fallout"; [ $n = 2 ] && i="\$g/Fallout 2"
if [ -n "$IMPORT" ]; then GODOT_LIMIT=240 bash local/bench/godot1 --headless --path runtime --import > local/bench/n/import.txt 2>&1; fi
for f in $films; do rm -rf local/films/ours/$n-\$f; mkdir -p local/films/ours/$n-\$f; done
GODOT_LIMIT=600 bash local/bench/godot1 --xr-mode off --audio-driver Dummy --path runtime --resolution 1920x1080 res://tools/ClassicFilmAudit/ClassicFilmAudit.tscn -- "\$i" fallout-$n D:/code/OpenNV/local/films/ours/last $films "--stage=\$g/Fallout New Vegas/Data" > local/films/ours/log-$n-${films%% *}.txt 2>&1
for f in $films; do bash local/films/crew/pair.sh $n \$f; done
F
while [ -e $q/$j.sh ] || [ -e $q/$j.running ]; do sleep 5; done
grep -aE "FILM_AUDIT|SHADER ERROR|Exception|FAIL" local/films/ours/log-$n-${films%% *}.txt | cut -c1-260 | head -12
