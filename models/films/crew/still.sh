#!/bin/bash
# still.sh <1|2> <film> <second,second,…>: goes straight to these seconds of our film and puts each beside the original: local/films/ours/stills/<film>-SSS.S.jpg
# (original left, ours right) and <film>-SSS.S-ours.jpg full size. Takes about half a minute once it is our turn; run it in the background.
cd /d/code/OpenNV; n=$1 film=$2 at=$3; q=local/bench/queue; j=14a-still-$film-$$; o=D:/code/OpenNV/local/films/ours/stills
cat > $q/$j.new <<F
# minutes 2
cd /d/code/OpenNV; export HAVE=1; g=D:/SteamLibrary/steamapps/common; i="\$g/Fallout"; [ $n = 2 ] && i="\$g/Fallout 2"; mkdir -p $o
GODOT_LIMIT=300 bash local/bench/godot1 --xr-mode off --audio-driver Dummy --path runtime --resolution 1920x1080 res://tools/ClassicFilmAudit/ClassicFilmAudit.tscn -- "\$i" fallout-$n $o $film "--stills=$at" "--stage=\$g/Fallout New Vegas/Data" > local/films/ours/log-still-$film.txt 2>&1
F
mv $q/$j.new $q/$j.sh; while [ -e $q/$j.sh ] || [ -e $q/$j.running ]; do sleep 2; done
for s in ${at//,/ }; do p=$(printf %05.1f $s); s=$(printf %03d $(( ${s%.*} + 1 )))
  mv -f $o/$film-$p.jpg $o/$film-$p-ours.jpg && [ -e local/films/original/$n-$film/$s.jpg ] && ffmpeg -loglevel error -y -i local/films/original/$n-$film/$s.jpg -i $o/$film-$p-ours.jpg -filter_complex "[0]scale=-1:720[a];[1]scale=-1:720[b];[a][b]hstack=2" $o/$film-$p.jpg; done
grep -aE "SHADER ERROR|Exception|FAIL" local/films/ours/log-still-$film.txt | cut -c1-260 | head
