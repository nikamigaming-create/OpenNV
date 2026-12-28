# flight12.sh <1|2> "Town;Town": the whole land, down into the real towns and up again, as a film. Run from the queue.
cd /d/code/OpenNV; g=D:/SteamLibrary/steamapps/common; out=D:/code/OpenNV/local/bench/pics/flight; mkdir -p $out/$1; rm -f $out/$1/*.jpg
[ $1 = 1 ] && i="$g/Fallout" || i="$g/Fallout 2"
GODOT_LIMIT=${LIMIT:-560} bash local/bench/godot1 --xr-mode off --audio-driver Dummy --disable-vsync --fixed-fps 30 --write-movie $out/flight$1.avi --resolution 1920x1080 --path runtime res://tools/ClassicLandAudit/ClassicLandAudit.tscn -- "$i" fallout-$1 "$g/Fallout New Vegas/Data" $out/$1 "flight:$2" > local/bench/n/flight$1.txt 2>&1; echo exit $?
grep -aE "FLIGHT|ERROR|Exception" local/bench/n/flight$1.txt | cut -c1-240 | sort | uniq -c | head -30; ls -la $out/flight$1.avi
