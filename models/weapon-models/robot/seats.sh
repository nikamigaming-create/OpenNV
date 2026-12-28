# seats.sh <gun> <seat>...: one turn, side views of each way the gun can sit in the hand, one row each
S=D:/code/OpenNV/local/weapon-models/work; T="python -B D:/code/ttwvr-seated-controls/tools/turn.py"; export LIMIT=150 OPENNV_GUN_SIDES=1; g=$1; shift
for i in 1 2 3 4 5 6 7; do $T take weapons --minutes 10; got=$?; [ $got = 3 ] || break; done; [ $got = 0 ] || { $T give weapons; exit 1; }
trap '$T give weapons' EXIT; n=0; I=""; F=""
for s in "$@"; do export OPENNV_SEAT=$s OUTV=$S/v$n; bash D:/code/OpenNV/local/weapon-models/robot/look.sh fallout-2 $g; for w in ready ready-left ready-right; do I="$I -i $(ls -t $OUTV/*-$w.jpg | head -1)"; done; F="$F[$((n*3))]scale=800:600[a$n];[$((n*3+1))]scale=800:600[b$n];[$((n*3+2))]scale=800:600[c$n];[a$n][b$n][c$n]hstack=3[r$n];"; R="$R[r$n]"; n=$((n+1)); done
ffmpeg -nostdin -loglevel error -y $I -filter_complex "$F${R}vstack=$n" -q:v 3 $S/seats.jpg && ls -la $S/seats.jpg
