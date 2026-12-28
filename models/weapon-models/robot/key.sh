# key.sh <avi> <out> <t...>: chosen moments two by two at full size
S=D:/code/OpenNV/local/weapon-models/work; a=$1; o=$2; shift 2; n=0; I=""; for t in "$@"; do ffmpeg -nostdin -loglevel error -y -ss $t -i $a -frames:v 1 $S/key$n.png; I="$I -i $S/key$n.png"; n=$((n+1)); done
ffmpeg -nostdin -loglevel error -y $I -filter_complex "[0][1]hstack[a];[2][3]hstack[b];[a][b]vstack" -q:v 3 $o
