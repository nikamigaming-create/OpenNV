# land-turn.sh <guns,...>: within a turn. Brings new models into the engine, finds how each lies best in the hand, then the full robot test in both games.
W=D:/code/OpenNV/local/weapon-models; S=$W/work/g; G=$1; N=${2:-4}; mkdir -p $S; rm -f $S/s?.log $S/a?.log $S/b?.log; export DOTNET_ROOT=/d/code/gd/dotnet
timeout 300 /d/code/gd/Godot_v4.8-dev7_mono_win64/Godot_v4.8-dev7_mono_win64_console.exe --headless --path D:/code/OpenNV/runtime --import 2>&1 | grep -E "ERROR|error" | head -5
for i in $(seq 0 $((N-1))); do PICS=seat LIMIT=150 bash $W/robot/hands.sh fallout-2 $G $i/$N $S/s$i.log & done; wait
python $W/land-seats.py $S/s?.log; python $W/handling.py D:/code/OpenNV/runtime/
for c in "fallout-2 a" "fallout-1 b"; do set -- $c; for i in $(seq 0 $((N-1))); do LIMIT=400 bash $W/robot/hands.sh $1 $G $i/$N $S/$2$i.log & done; wait; done
for i in $(seq 0 $((N-1))); do for l in a b; do echo "== $l$i"; grep -aE "^own|beyond a person|FAILED|GUN_HANDS_|Exception" $S/$l$i.log | cut -c1-420; done; done
