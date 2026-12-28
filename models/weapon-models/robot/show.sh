# show.sh: one turn: film the 10mm, then each pistol in the hand from both sides, cropped into one sheet
S=D:/code/OpenNV/local/weapon-models/work; T="python -B D:/code/ttwvr-seated-controls/tools/turn.py"; unset PICS OPENNV_GRASP OPENNV_SEAT
G="pistol_10mm desert_eagle magnum_44 mauser pistol_14mm pistol_223 zip_gun desert_eagle_ext"
for i in 1 2 3 4 5 6 7; do $T take weapons --minutes 14; got=$?; [ $got = 3 ] || break; done; [ $got = 0 ] || { $T give weapons; exit 1; }
trap '$T give weapons' EXIT; date +%T; mkdir -p $S/vp; find $S/vp -name "*.jpg" -delete
LIMIT=200 bash D:/code/OpenNV/local/weapon-models/robot/look.sh fallout-2 pistol_10mm --write-movie $S/k0/reload.avi; date +%T
OPENNV_GUN_SIDES=1 OUTV=$S/vp LIMIT=540 bash D:/code/OpenNV/local/weapon-models/robot/look.sh fallout-2 $(echo $G | tr ' ' ,); date +%T
$T give weapons; trap - EXIT
bash D:/code/OpenNV/local/weapon-models/robot/key.sh $S/k0/reload.avi $S/key.jpg 1.9 2.6 3.4 4.8; I=""; n=0
for g in $G; do for w in left right; do f=$(ls -t $S/vp/*-$g-ready-$w.jpg 2>/dev/null | head -1); [ -n "$f" ] && { I="$I -i $f"; F="$F[$n]crop=400:310:300:230,scale=600:-1[a$n];"; M="$M[a$n]"; n=$((n+1)); }; done; done
L=$(python -c "print('|'.join(f'{(i%4)*600}_{(i//4)*465}' for i in range($n)))"); ffmpeg -nostdin -loglevel error -y $I -filter_complex "$F${M}xstack=inputs=$n:layout=$L" -frames:v 1 -q:v 3 $S/pistols.jpg; ls -la $S/pistols.jpg $S/key.jpg
